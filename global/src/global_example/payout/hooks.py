"""Persists the payout locally (the `payouts` table) so this app has its own record of what it
asked Nomba to do, independent of Nomba's own transaction history."""

import json
from collections.abc import Callable
from typing import Any, Literal

from nomba.lib.outcome import FailedInfo, PendingInfo

from global_example.database import get_connection
from global_example.logger import get_logger

logger = get_logger("PayoutHooks")

PayoutType = Literal["transfer", "exchange"]


def _upsert_payout(
    payout_type: PayoutType,
    reference: str,
    amount: float,
    source_currency: str,
    destination_currency: str,
    request_payload: dict[str, Any],
    *,
    transaction_id: str | None = None,
    status: str,
    response_payload: Any = None,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO payouts (reference, transaction_id, type, status, amount, source_currency, destination_currency, request_payload, response_payload)
            VALUES (:reference, :transaction_id, :type, :status, :amount, :source_currency, :destination_currency, :request_payload, :response_payload)
            ON CONFLICT(reference) DO UPDATE SET
                transaction_id = excluded.transaction_id,
                status = excluded.status,
                response_payload = excluded.response_payload,
                updated_at = CURRENT_TIMESTAMP
            """,
            {
                "reference": reference,
                "transaction_id": transaction_id,
                "type": payout_type,
                "status": status,
                "amount": amount,
                "source_currency": source_currency,
                "destination_currency": destination_currency,
                "request_payload": json.dumps(request_payload),
                "response_payload": json.dumps(response_payload)
                if response_payload is not None
                else None,
            },
        )


def on_success_hook(
    payout_type: PayoutType,
    reference: str,
    amount: float,
    source_currency: str,
    destination_currency: str,
    request_payload: dict[str, Any],
) -> Callable[[Any], Any]:
    def on_success(data: Any) -> Any:
        logger.info(f"success {data.get('wtTransactionId')} {data.get('status')}")
        _upsert_payout(
            payout_type,
            reference,
            amount,
            source_currency,
            destination_currency,
            request_payload,
            transaction_id=data.get("wtTransactionId"),
            status=data.get("status"),
            response_payload=data,
        )
        return data

    return on_success


def on_pending_hook(
    payout_type: PayoutType,
    reference: str,
    amount: float,
    source_currency: str,
    destination_currency: str,
    request_payload: dict[str, Any],
) -> Callable[[PendingInfo[Any]], Any]:
    def on_pending(info: PendingInfo[Any]) -> Any:
        logger.info(
            f"pending, requery later - ref: {info.idempotency_key} status: {info.status}"
        )
        # info.data's wt_transaction_id may be absent here -- captured anyway in case it's
        # present, so a later lookup can match by it too. Uppercase to match the SDK's own
        # PayoutStatus values (status in on_success_hook/get_payout_transaction) -- a
        # consistent status vocabulary across every write path.
        data = info.data or {}
        _upsert_payout(
            payout_type,
            reference,
            amount,
            source_currency,
            destination_currency,
            request_payload,
            transaction_id=data.get("wtTransactionId"),
            status="PENDING",
            response_payload=data,
        )
        return data

    return on_pending


def on_failed_hook(
    payout_type: PayoutType,
    reference: str,
    amount: float,
    source_currency: str,
    destination_currency: str,
    request_payload: dict[str, Any],
) -> Callable[[FailedInfo], Any]:
    def on_failed(info: FailedInfo) -> Any:
        logger.warning(f"failed {info.code} - {info.error}")
        _upsert_payout(
            payout_type,
            reference,
            amount,
            source_currency,
            destination_currency,
            request_payload,
            status="FAILED",
            response_payload={"code": info.code, "message": str(info.error)},
        )
        return None

    return on_failed
