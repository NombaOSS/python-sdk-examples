import json
from dataclasses import asdict
from typing import Any

from payments_example.database import get_connection
from payments_example.direct_debits.schemas import (
    CreateMandateRequest,
    DebitMandateRequest,
    UpdateMandateStatusRequest,
)
from payments_example.nomba_client import client


def create_mandate(payload: CreateMandateRequest) -> Any:
    params = payload.model_dump(exclude_none=True)
    result = client.direct_debits.create_mandate(**params)

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO direct_debit_mandates (reference, mandate_id, amount, request_payload, response_payload)
            VALUES (:reference, :mandate_id, :amount, :request_payload, :response_payload)
            ON CONFLICT(reference) DO UPDATE SET
                mandate_id = excluded.mandate_id,
                response_payload = excluded.response_payload,
                updated_at = CURRENT_TIMESTAMP
            """,
            {
                "reference": payload.merchantReference,
                "mandate_id": result.mandateId,
                "amount": payload.amount,
                "request_payload": json.dumps(params),
                "response_payload": json.dumps(asdict(result)),
            },
        )

    return result


def get_mandate_status(mandate_id: str) -> Any:
    result = client.direct_debits.get_mandate_status(mandate_id)

    with get_connection() as conn:
        conn.execute(
            "UPDATE direct_debit_mandates SET response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE mandate_id = ?",
            (json.dumps(asdict(result)), mandate_id),
        )

    return result


# Only mandates that are both ACTIVE and ADVICE_SENT (check via get_mandate_status) can be debited.
def debit_mandate(payload: DebitMandateRequest) -> Any:
    result = client.direct_debits.debit_mandate(
        mandateId=payload.mandateId, amount=payload.amount
    )

    with get_connection() as conn:
        conn.execute(
            "INSERT INTO direct_debit_debits (mandate_id, amount, status, response_payload) VALUES (?, ?, ?, ?)",
            (
                payload.mandateId,
                payload.amount,
                result.status or "submitted",
                json.dumps(asdict(result)),
            ),
        )

    return result


def update_mandate_status(payload: UpdateMandateStatusRequest) -> Any:
    mandate_id, status = payload.mandateId, payload.status
    result = client.direct_debits.update_mandate_status(
        mandateId=mandate_id, status=status
    )

    with get_connection() as conn:
        conn.execute(
            "UPDATE direct_debit_mandates SET status = ?, response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE mandate_id = ?",
            (result.mandateStatus or status, json.dumps(asdict(result)), mandate_id),
        )

    return result


def list_mandates(
    page: int,
    page_size: int,
    date_from: str | None,
    date_to: str | None,
    status: str | None,
) -> Any:
    params: dict[str, Any] = {"page": page, "pageSize": page_size}
    if date_from:
        params["from"] = date_from
    if date_to:
        params["to"] = date_to
    if status:
        params["status"] = status
    return client.direct_debits.list_mandates(**params)
