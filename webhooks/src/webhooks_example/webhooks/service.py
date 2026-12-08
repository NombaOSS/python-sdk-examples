import json
from typing import Any

from webhooks_example.database import get_connection
from webhooks_example.logger import get_logger
from webhooks_example.nomba_client import client

logger = get_logger("WebhookService")


def _sanitize_for_log(value: Any) -> str:
    if value is None:
        return ""
    return str(value).replace("\r", " ").replace("\n", " ")


# hook_request_id comes from client.webhooks.event_logs() -- each log entry carries the id to repush.
def repush_event(hook_request_id: str) -> None:
    client.webhooks.repush(hook_request_id)


# Logs every delivery -- valid or not -- as its own durable record, independent of whether it
# matched a known transfer. A future processor could read status = 'received' rows from here
# instead of (or alongside) the inline handle_webhook_event call below.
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


# Updates the matching local transfer row if initiate_transfer already inserted one, otherwise
# inserts one (e.g. a payout event with no prior local row).
#
# A bank transfer that comes back PENDING from initiate_transfer has no `transaction_id` yet
# (Nomba only returns `status` for that case), so the pending row is inserted with
# `transaction_id: null`. Matching only on `transaction_id` here would then miss that row and
# insert a duplicate once the real transaction_id shows up. payout_success/payout_refund events
# carry the original `merchantTxRef` in `data.transaction`, so match on that first -- it's
# always known, since it's the row's `reference` -- and fall back to `transaction_id` for
# events that don't carry it (payment_success/payment_failed don't).
def _upsert_from_webhook(event: dict[str, Any], status: str) -> None:
    transaction = event.get("data", {}).get("transaction") or {}
    transaction_id = transaction.get("transactionId")
    merchant_tx_ref = transaction.get("merchantTxRef")

    with get_connection() as conn:
        if merchant_tx_ref:
            existing = conn.execute(
                "SELECT id, transaction_id FROM transfers WHERE reference = ?",
                (merchant_tx_ref,),
            ).fetchone()
        elif transaction_id:
            existing = conn.execute(
                "SELECT id, transaction_id FROM transfers WHERE transaction_id = ?",
                (transaction_id,),
            ).fetchone()
        else:
            return

        if existing:
            conn.execute(
                """
                UPDATE transfers SET status = ?, transaction_id = ?, response_payload = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    status,
                    transaction_id or existing["transaction_id"],
                    json.dumps(event),
                    existing["id"],
                ),
            )
        elif transaction_id:
            conn.execute(
                """
                INSERT INTO transfers (reference, transaction_id, status, response_payload)
                VALUES (?, ?, ?, ?)
                """,
                (
                    merchant_tx_ref or transaction_id,
                    transaction_id,
                    status,
                    json.dumps(event),
                ),
            )


# TODO: replace the logging below with more of your own business logic (notify a user, etc).
# Nomba can repush/replay events, so this stays idempotent by keying off data.transaction.transactionId.
def handle_webhook_event(event: dict[str, Any]) -> None:
    event_type = event.get("event_type")
    transaction_id = event.get("data", {}).get("transaction", {}).get("transactionId")
    safe_event_type = _sanitize_for_log(event_type)
    safe_transaction_id = _sanitize_for_log(transaction_id)
    if event_type in ("payment_success", "payout_success"):
        logger.info(f"{safe_event_type} - {safe_transaction_id}")
        _upsert_from_webhook(event, "success")
    elif event_type in ("payment_failed", "payout_refund"):
        logger.warning(f"{safe_event_type} - {safe_transaction_id}")
        _upsert_from_webhook(event, "failed")
    else:
        logger.info(f"unhandled event_type: {safe_event_type}")
