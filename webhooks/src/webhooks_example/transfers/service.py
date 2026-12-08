import json
from dataclasses import asdict, is_dataclass
from typing import Any

from nomba.lib.outcome import FailedInfo, PendingInfo

from webhooks_example.database import get_connection
from webhooks_example.logger import get_logger
from webhooks_example.nomba_client import client
from webhooks_example.transfers.schemas import InitiateTransferRequest

logger = get_logger("TransferService")


def list_available_banks() -> list[Any]:
    return client.transfers.list_banks()


def lookup_bank_account(account_number: str, bank_code: str) -> Any:
    return client.transfers.lookup_bank_account(
        accountNumber=account_number, bankCode=bank_code
    )


def _to_json(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(
        asdict(value) if is_dataclass(value) and not isinstance(value, type) else value
    )


# Persists the transfer locally (the `transfers` table) so this app has its own record of what
# it asked Nomba to do, independent of Nomba's own transaction history.
def _upsert_transfer(
    reference: str,
    amount: float,
    request_payload: dict[str, Any],
    *,
    transaction_id: str | None = None,
    session_id: str | None = None,
    status: str,
    response_payload: Any = None,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO transfers (reference, transaction_id, session_id, status, amount, request_payload, response_payload)
            VALUES (:reference, :transaction_id, :session_id, :status, :amount, :request_payload, :response_payload)
            ON CONFLICT(reference) DO UPDATE SET
                transaction_id = excluded.transaction_id,
                session_id = excluded.session_id,
                status = excluded.status,
                response_payload = excluded.response_payload,
                updated_at = CURRENT_TIMESTAMP
            """,
            {
                "reference": reference,
                "transaction_id": transaction_id,
                "session_id": session_id,
                "status": status,
                "amount": amount,
                "request_payload": json.dumps(request_payload),
                "response_payload": _to_json(response_payload),
            },
        )


def initiate_transfer(payload: InitiateTransferRequest) -> Any:
    request_payload = payload.model_dump(exclude_none=True)

    def on_success(data: Any) -> Any:
        logger.info(f"success {data.get('transactionId')} {data.get('status')}")
        _upsert_transfer(
            payload.merchantTxRef,
            payload.amount,
            request_payload,
            transaction_id=data.get("transactionId"),
            session_id=(data.get("meta") or {}).get("sessionId"),
            status="success",
            response_payload=data,
        )
        return data

    def on_pending(info: PendingInfo[Any]) -> Any:
        logger.info(
            f"pending, requery later - ref: {info.idempotency_key} status: {info.status}"
        )
        # info.data's id/sessionId are usually absent here (Nomba only returns `status` for a
        # pending response) -- captured anyway in case a future response does include them, so
        # later lookups/webhooks can match by it too.
        data = info.data or {}
        _upsert_transfer(
            payload.merchantTxRef,
            payload.amount,
            request_payload,
            transaction_id=data.get("transactionId"),
            session_id=(data.get("meta") or {}).get("sessionId"),
            status="pending",
            response_payload=data,
        )
        return data

    def on_failed(info: FailedInfo) -> Any:
        logger.warning(f"failed {info.code} - {info.error}")
        _upsert_transfer(
            payload.merchantTxRef,
            payload.amount,
            request_payload,
            status="failed",
            response_payload={"code": info.code, "message": str(info.error)},
        )
        return None

    return client.transfers.bank_transfer(
        payload.merchantTxRef,
        amount=payload.amount,
        accountNumber=payload.accountNumber,
        accountName=payload.accountName,
        bankCode=payload.bankCode,
        **({"senderName": payload.senderName} if payload.senderName else {}),
        **({"narration": payload.narration} if payload.narration else {}),
        on_success=on_success,
        on_pending=on_pending,
        on_failed=on_failed,
    )


# No list/requery-by-merchant_tx_ref shortcut exists on client.transfers, so this goes through
# the requery service, keyed on the session_id returned with the transfer response.
def get_transfer_details(session_id: str) -> Any:
    result = client.requery.requery_by_session(session_id)

    # Refresh our local copy with whatever Nomba says now, if we have a row for it.
    with get_connection() as conn:
        conn.execute(
            "UPDATE transfers SET response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE session_id = ?",
            (_to_json(result), session_id),
        )

    return result
