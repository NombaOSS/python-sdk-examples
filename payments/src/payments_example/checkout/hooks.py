"""Only checkout.refund takes outcome callbacks (the other checkout/virtual-account/direct-debit
calls raise NombaError/UnconfirmedOutcomeError directly instead of accepting
on_success/on_pending/on_failed)."""

import json
from collections.abc import Callable
from typing import Any

from nomba.lib.outcome import FailedInfo, PendingInfo

from payments_example.database import get_connection
from payments_example.logger import get_logger

logger = get_logger("CheckoutHooks")


# Refunds are keyed by transaction_id, not order_reference, so this updates/inserts the
# matching checkout_orders row by transaction_id -- same pattern webhooks/service.py uses.
def _upsert_by_transaction_id(
    transaction_id: str, status: str, response_payload: Any
) -> None:
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM checkout_orders WHERE transaction_id = ?", (transaction_id,)
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE checkout_orders SET status = ?, response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE transaction_id = ?",
                (status, json.dumps(response_payload), transaction_id),
            )
        else:
            conn.execute(
                "INSERT INTO checkout_orders (reference, transaction_id, status, response_payload) VALUES (?, ?, ?, ?)",
                (transaction_id, transaction_id, status, json.dumps(response_payload)),
            )


def on_success_hook(transaction_id: str) -> Callable[[Any], Any]:
    def on_success(data: Any) -> Any:
        logger.info(f"success {data.get('message')}")
        _upsert_by_transaction_id(transaction_id, "refunded", data)
        return data

    return on_success


def on_pending_hook(transaction_id: str) -> Callable[[PendingInfo[Any]], Any]:
    def on_pending(info: PendingInfo[Any]) -> Any:
        logger.info(
            f"pending, requery later - ref: {info.idempotency_key} status: {info.status}"
        )
        _upsert_by_transaction_id(transaction_id, "refund_pending", info.data)
        return info.data

    return on_pending


def on_failed_hook(transaction_id: str) -> Callable[[FailedInfo], Any]:
    def on_failed(info: FailedInfo) -> Any:
        logger.warning(f"failed {info.code} - {info.error}")
        _upsert_by_transaction_id(
            transaction_id,
            "refund_failed",
            {"code": info.code, "message": str(info.error)},
        )
        return None

    return on_failed
