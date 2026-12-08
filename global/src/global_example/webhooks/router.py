import json

from fastapi import APIRouter, HTTPException, Request
from nomba import verify_signature

from global_example.config import settings
from global_example.logger import get_logger
from global_example.responses import success_response
from global_example.webhooks import service

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
logger = get_logger("Webhook")


def _sanitize_for_log(value: str) -> str:
    return (
        value.replace("\r", "\\r")
        .replace("\n", "\\n")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


# POST /v1/webhooks/nomba -- where Nomba delivers payout_success/payout_refund events.
@router.post("/nomba")
async def handle_payout_webhook(request: Request) -> object:
    signature = request.headers.get("nomba-signature")
    timestamp = request.headers.get("nomba-timestamp", "")
    raw_body = await request.body()
    body_text = raw_body.decode("utf-8")

    # Logged before verification too, so a rejected delivery still leaves a record of what was sent.
    logger.info(f"payload: {_sanitize_for_log(body_text)}")

    is_valid = verify_signature(
        raw_body, signature, timestamp, settings.nomba_webhook_secret
    )
    event = json.loads(body_text) if is_valid else None
    delivery_id = service.log_delivery(event, body_text, is_valid)

    if not is_valid:
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        service.handle_webhook_event(event)  # type: ignore[arg-type]
        service.mark_delivery_processed(delivery_id)
    except Exception as err:
        service.mark_delivery_failed(delivery_id, err)
        raise

    return success_response({"received": True})


# POST /v1/webhooks/global-collections -- initiate_inflow's own callback_url, not the shared
# nomba-signature-verified webhook subscription. The SDK documents no signature scheme for it,
# so there's nothing to verify here; signature_valid is logged as False to keep that honest.
@router.post("/global-collections")
async def handle_collection_callback(request: Request) -> object:
    raw_body = await request.body()
    body_text = raw_body.decode("utf-8")

    logger.info(f"collection callback payload: {_sanitize_for_log(body_text)}")

    delivery_id = service.log_delivery(None, body_text, False)

    try:
        service.handle_collection_callback(body_text)
        service.mark_delivery_processed(delivery_id)
    except Exception as err:
        service.mark_delivery_failed(delivery_id, err)
        raise

    return success_response({"received": True})
