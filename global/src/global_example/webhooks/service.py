import json
from typing import Any

from global_example.collections.service import get_inflow_transaction
from global_example.database import get_connection
from global_example.logger import get_logger

logger = get_logger("WebhookService")


def _sanitize_for_log(value: Any) -> str:
    if value is None:
        return "None"
    return str(value).replace("\r", "\\r").replace("\n", "\\n")


# Logs every delivery -- valid or not -- as its own durable record, independent of whether it
# matched a known payout. A future processor could read status = 'received' rows from here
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


# Updates the matching local payouts row (by transaction_id) if authorize_transfer/
# authorize_exchange already inserted one. A payout webhook carries no merchant-chosen
# reference, so unlike bank transfers/bills, there's nothing to fall back to and insert by if
# no row exists yet.
def _upsert_from_payout_webhook(event: dict[str, Any], status: str) -> None:
    transaction_id = event.get("data", {}).get("transaction", {}).get("transactionId")
    if not transaction_id:
        return

    with get_connection() as conn:
        conn.execute(
            "UPDATE payouts SET status = ?, response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE transaction_id = ?",
            (status, json.dumps(event), transaction_id),
        )


# TODO: replace the logging below with more of your own business logic (notify a user, etc).
# Nomba can repush/replay events, so this stays idempotent by keying off data.transaction.transactionId.
def handle_webhook_event(event: dict[str, Any]) -> None:
    event_type = event.get("event_type")
    transaction_id = event.get("data", {}).get("transaction", {}).get("transactionId")
    safe_event_type = _sanitize_for_log(event_type)
    safe_transaction_id = _sanitize_for_log(transaction_id)
    if event_type == "payout_success":
        logger.info(f"{safe_event_type} - {safe_transaction_id}")
        _upsert_from_payout_webhook(event, "COMPLETED")
    elif event_type == "payout_refund":
        logger.info(f"{safe_event_type} - {safe_transaction_id}")
        _upsert_from_payout_webhook(event, "REFUNDED")
    else:
        logger.info(f"unhandled event_type: {safe_event_type}")


# The SDK documents no signature scheme for initiate_inflow's per-call callback_url (unlike the
# nomba-signature/nomba-timestamp headers on the shared webhook subscription), so this body is
# untrusted -- anyone who can reach this route and knows/guesses a transaction_reference could
# otherwise flip that inflow's status with one POST. The callback is therefore used only as a
# trigger: the reference is pulled out of it, but the status/payload actually stored comes from
# requerying Nomba directly (get_inflow_transaction, an authenticated call), never from this body.
def handle_collection_callback(raw_body: str) -> None:
    try:
        payload = json.loads(raw_body)
    except ValueError as err:
        logger.warning(f"could not parse collection callback body: {err}")
        return

    reference = payload.get("transactionReference") or payload.get("transactionId")
    if not reference:
        safe_raw_body = _sanitize_for_log(raw_body)
        logger.info(
            f"collection callback had no transactionReference/transactionId: {safe_raw_body}"
        )
        return

    get_inflow_transaction(reference)
