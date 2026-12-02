"""Every biller's payment/purchase result shares the same settle() outcome shape
(electricity, cable, betting, airtime, data), so one set of hooks covers all of them."""

import json
from collections.abc import Callable
from typing import Any

from nomba.lib.outcome import FailedInfo, PendingInfo

from bills_example.database import get_connection
from bills_example.logger import get_logger

logger = get_logger("BillHooks")


def _upsert_bill_payment(
    biller_type: str,
    reference: str,
    amount: float | None,
    request_payload: dict[str, Any],
    *,
    transaction_id: str | None = None,
    status: str,
    response_payload: Any = None,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO bill_payments (biller_type, reference, transaction_id, status, amount, request_payload, response_payload)
            VALUES (:biller_type, :reference, :transaction_id, :status, :amount, :request_payload, :response_payload)
            ON CONFLICT(reference) DO UPDATE SET
                transaction_id = excluded.transaction_id,
                status = excluded.status,
                response_payload = excluded.response_payload,
                updated_at = CURRENT_TIMESTAMP
            """,
            {
                "biller_type": biller_type,
                "reference": reference,
                "transaction_id": transaction_id,
                "status": status,
                "amount": amount,
                "request_payload": json.dumps(request_payload),
                "response_payload": json.dumps(response_payload)
                if response_payload is not None
                else None,
            },
        )


# Persists the payment locally (the `bill_payments` table), discriminated by `biller_type`
# (electricity/cable/betting/airtime/data -- whatever the service passes in).
def on_success_hook(
    biller_type: str,
    reference: str,
    amount: float | None,
    request_payload: dict[str, Any],
) -> Callable[[Any], Any]:
    def on_success(data: Any) -> Any:
        logger.info(f"success {data.get('id')} {data.get('status')}")
        _upsert_bill_payment(
            biller_type,
            reference,
            amount,
            request_payload,
            transaction_id=data.get("id"),
            status="success",
            response_payload=data,
        )
        return data

    return on_success


def on_pending_hook(
    biller_type: str,
    reference: str,
    amount: float | None,
    request_payload: dict[str, Any],
) -> Callable[[PendingInfo[Any]], Any]:
    def on_pending(info: PendingInfo[Any]) -> Any:
        logger.info(
            f"pending, requery later - ref: {info.idempotency_key} status: {info.status}"
        )
        # Unlike a bank transfer, every biller's result always includes `id`, even when the
        # status is PENDING_BILLING -- so capture it now. Skipping this would leave the row
        # with a null transaction_id, which the later webhook (matched only by transaction_id)
        # couldn't find, inserting a duplicate row instead of updating this one.
        data = info.data or {}
        _upsert_bill_payment(
            biller_type,
            reference,
            amount,
            request_payload,
            transaction_id=data.get("id"),
            status="pending",
            response_payload=data,
        )
        return data

    return on_pending


def on_failed_hook(
    biller_type: str,
    reference: str,
    amount: float | None,
    request_payload: dict[str, Any],
) -> Callable[[FailedInfo], Any]:
    def on_failed(info: FailedInfo) -> Any:
        logger.warning(f"failed {info.code} - {info.error}")
        _upsert_bill_payment(
            biller_type,
            reference,
            amount,
            request_payload,
            status="failed",
            response_payload={"code": info.code, "message": str(info.error)},
        )
        return None

    return on_failed
