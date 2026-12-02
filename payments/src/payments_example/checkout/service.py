import json
from dataclasses import asdict
from typing import Any, cast

from nomba.v1.checkout.types import (
    CheckoutOrder,
    FetchCheckoutTransactionParams,
    RefundCheckoutTransactionParams,
)

from payments_example.checkout.hooks import (
    on_failed_hook,
    on_pending_hook,
    on_success_hook,
)
from payments_example.checkout.schemas import (
    ChargeTokenizedCardRequest,
    CreateOrderRequest,
    RefundRequest,
)
from payments_example.database import get_connection
from payments_example.nomba_client import client


def create_order(payload: CreateOrderRequest) -> Any:
    order = payload.order.model_dump(mode="json", exclude_none=True)
    params = (
        {"tokenizeCard": payload.tokenizeCard}
        if payload.tokenizeCard is not None
        else {}
    )
    result = client.checkout.create_order(cast(CheckoutOrder, order), **params)

    # `result.orderReference` is Nomba's own generated id -- fall back to it if the caller
    # didn't pass their own `order.orderReference`, so there's always a key to persist under.
    reference = order.get("orderReference") or result.orderReference

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO checkout_orders (reference, amount, request_payload, response_payload)
            VALUES (:reference, :amount, :request_payload, :response_payload)
            ON CONFLICT(reference) DO UPDATE SET
                response_payload = excluded.response_payload,
                updated_at = CURRENT_TIMESTAMP
            """,
            {
                "reference": reference,
                "amount": order.get("amount"),
                "request_payload": json.dumps({"order": order, **params}),
                "response_payload": json.dumps(asdict(result)),
            },
        )

    return result


def fetch_transaction(id_type: str | None, id_: str | None) -> Any:
    params: dict[str, str] = {}
    if id_type:
        params["idType"] = id_type
    if id_:
        params["id"] = id_
    result = client.checkout.fetch_transaction(
        **cast(FetchCheckoutTransactionParams, params)
    )
    reference = (result.order or {}).get("orderReference") or id_

    if reference:
        with get_connection() as conn:
            conn.execute(
                "UPDATE checkout_orders SET response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE reference = ?",
                (json.dumps(asdict(result)), reference),
            )

    return result


def cancel_order(order_reference: str) -> Any:
    result = client.checkout.cancel_order(order_reference)

    with get_connection() as conn:
        conn.execute(
            "UPDATE checkout_orders SET status = 'cancelled', response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE reference = ?",
            (json.dumps(asdict(result)), order_reference),
        )

    return result


def refund(payload: RefundRequest) -> Any:
    extra = {
        k: v
        for k, v in {
            "amount": payload.amount,
            "accountNumber": payload.accountNumber,
            "bankCode": payload.bankCode,
        }.items()
        if v is not None
    }
    return client.checkout.refund(
        payload.transactionId,
        **cast(RefundCheckoutTransactionParams, extra),
        on_success=on_success_hook(payload.transactionId),
        on_pending=on_pending_hook(payload.transactionId),
        on_failed=on_failed_hook(payload.transactionId),
    )


# Check `status`/`otp_required` on the result: a code of "00" does not mean the charge
# succeeded. If otp_required is true, the charge is pending -- submitting the OTP is out of
# scope for this example (that's client.charge.submit_card_otp, which belongs to the manual
# card-entry flow, not tokenized cards).
def charge_tokenized_card(payload: ChargeTokenizedCardRequest) -> Any:
    order = (
        payload.order.model_dump(mode="json", exclude_none=True)
        if payload.order
        else None
    )
    result = client.checkout.charge_tokenized_card(
        payload.tokenKey, order=cast("CheckoutOrder | None", order)
    )
    reference = (
        (order or {}).get("orderReference")
        or result.orderReference
        or result.transactionId
    )

    if reference:
        status = "otp_required" if result.otpRequired else "charged"
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO checkout_orders (reference, transaction_id, status, amount, request_payload, response_payload)
                VALUES (:reference, :transaction_id, :status, :amount, :request_payload, :response_payload)
                ON CONFLICT(reference) DO UPDATE SET
                    transaction_id = excluded.transaction_id,
                    status = excluded.status,
                    response_payload = excluded.response_payload,
                    updated_at = CURRENT_TIMESTAMP
                """,
                {
                    "reference": reference,
                    "transaction_id": result.transactionId,
                    "status": status,
                    "amount": (order or {}).get("amount"),
                    "request_payload": json.dumps(
                        {"tokenKey": payload.tokenKey, "order": order}
                    ),
                    "response_payload": json.dumps(asdict(result)),
                },
            )

    return result
