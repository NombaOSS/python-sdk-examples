import json
from typing import Any

from payments_example.database import get_connection
from payments_example.logger import get_logger

logger = get_logger("WebhookService")


# Logs every delivery -- valid or not -- as its own durable record, independent of whether it
# matched a known checkout order. A future processor could read status = 'received' rows from
# here instead of (or alongside) the inline handle_webhook_event call below.
def log_delivery(
    event: dict[str, Any] | None, raw_body: str, signature_valid: bool
) -> int:
    transaction = (event or {}).get("data", {}).get("transaction") or {}
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO webhook_deliveries (event_type, transaction_id, signature_valid, payload, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                (event or {}).get("event_type"),
                transaction.get("transactionId"),
                signature_valid,
                raw_body,
                "received" if signature_valid else "rejected",
            ),
        )
        return int(cursor.lastrowid)  # type: ignore[arg-type]


def mark_delivery_processed(delivery_id: int) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE webhook_deliveries SET status = 'processed' WHERE id = ?",
            (delivery_id,),
        )


def mark_delivery_failed(delivery_id: int, error: Exception) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE webhook_deliveries SET status = 'failed', error = ? WHERE id = ?",
            (str(error), delivery_id),
        )


# Updates the matching local checkout_orders row (by transaction_id) if create_order/
# charge_tokenized_card already inserted one; otherwise inserts one, so nothing delivered is
# ever dropped.
def _upsert_from_webhook(event: dict[str, Any], status: str) -> None:
    transaction_id = event.get("data", {}).get("transaction", {}).get("transactionId")
    if not transaction_id:
        return

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM checkout_orders WHERE transaction_id = ?", (transaction_id,)
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE checkout_orders SET status = ?, response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE transaction_id = ?",
                (status, json.dumps(event), transaction_id),
            )
        else:
            conn.execute(
                "INSERT INTO checkout_orders (reference, transaction_id, status, response_payload) VALUES (?, ?, ?, ?)",
                (transaction_id, transaction_id, status, json.dumps(event)),
            )


# TODO: replace the logging below with more of your own business logic (notify a user, etc).
# Nomba can repush/replay events, so this stays idempotent by keying off data.transaction.transactionId.
def handle_webhook_event(event: dict[str, Any]) -> None:
    event_type = event.get("event_type")
    transaction_id = event.get("data", {}).get("transaction", {}).get("transactionId")
    if event_type == "payment_success":
        logger.info(f"{event_type} - {transaction_id}")
        _upsert_from_webhook(event, "success")
    elif event_type == "payment_failed":
        logger.warning(f"{event_type} - {transaction_id}")
        _upsert_from_webhook(event, "failed")
    else:
        logger.info(f"unhandled event_type: {event_type}")
