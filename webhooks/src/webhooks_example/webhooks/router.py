import json

from fastapi import APIRouter, HTTPException, Request
from nomba import verify_signature

from webhooks_example.config import settings
from webhooks_example.logger import get_logger
from webhooks_example.responses import success_response
from webhooks_example.webhooks import service
from webhooks_example.webhooks.schemas import RepushRequest

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
logger = get_logger("Webhook")


# POST /v1/webhooks/nomba -- where Nomba delivers webhook events.
@router.post("/nomba")
async def handle_webhook(request: Request) -> object:
    signature = request.headers.get("nomba-signature")
    timestamp = request.headers.get("nomba-timestamp", "")
    raw_body = await request.body()
    body_text = raw_body.decode("utf-8")
    safe_body_text = body_text.replace("\r", "\\r").replace("\n", "\\n")

    # Logged before verification too, so a rejected delivery still leaves a record of what was sent.
    logger.info(f"payload: {safe_body_text}")

    is_valid = verify_signature(
        raw_body, signature, timestamp, settings.nomba_webhook_secret
    )
    event = json.loads(body_text) if is_valid else None
    # Logged regardless of outcome -- the `webhook_deliveries` table is the durable audit trail
    # this log line alone can't provide (it's lost on restart).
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


# POST /v1/webhooks/repush -- ask Nomba to resend a previously-delivered event, e.g. after
# fixing a handler bug. hookRequestId comes from client.webhooks.event_logs().
@router.post("/repush")
def repush_webhook(payload: RepushRequest) -> object:
    service.repush_event(payload.hookRequestId)
    return success_response({"repushed": True})
