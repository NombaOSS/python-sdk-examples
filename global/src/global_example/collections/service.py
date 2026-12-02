import json
from dataclasses import asdict
from typing import Any, cast

from nomba.v1.globals.collections.types import InitiateInflowParams

from global_example.collections.schemas import InitiateInflowRequest
from global_example.database import get_connection
from global_example.nomba_client import client


def list_providers() -> Any:
    return client.collections.inflow_providers()


def initiate_inflow(payload: InitiateInflowRequest) -> Any:
    params = payload.model_dump(mode="json", exclude_none=True)
    result = client.collections.initiate_inflow(**cast(InitiateInflowParams, params))

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO inflows (reference, status, amount, currency, phone_number, topup_vendor, request_payload, response_payload)
            VALUES (:reference, :status, :amount, :currency, :phone_number, :topup_vendor, :request_payload, :response_payload)
            """,
            {
                "reference": result.transactionReference,
                "status": result.status,
                "amount": payload.amount,
                "currency": payload.currency,
                "phone_number": payload.phoneNumber,
                "topup_vendor": payload.topupVendor,
                "request_payload": json.dumps(params),
                "response_payload": json.dumps(asdict(result)),
            },
        )

    return result


def get_inflow_transaction(transaction_id: str) -> Any:
    result = client.collections.get_transaction(transaction_id)

    # Refresh our local copy with whatever Nomba says now, if we have a row for it.
    with get_connection() as conn:
        conn.execute(
            "UPDATE inflows SET status = ?, response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE reference = ?",
            (result.status, json.dumps(asdict(result)), transaction_id),
        )

    return result
