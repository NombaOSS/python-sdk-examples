import json
from dataclasses import asdict
from typing import Any, cast

from nomba.v1.virtual_accounts.types import FilterVirtualAccountsParams

from payments_example.database import get_connection
from payments_example.nomba_client import client
from payments_example.virtual_accounts.schemas import (
    CreateVirtualAccountRequest,
    FilterVirtualAccountsRequest,
    UpdateVirtualAccountRequest,
)


def create_virtual_account(payload: CreateVirtualAccountRequest) -> Any:
    params = payload.model_dump(exclude_none=True)
    result = client.virtual_accounts.create(**params)

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO virtual_accounts (reference, request_payload, response_payload)
            VALUES (:reference, :request_payload, :response_payload)
            ON CONFLICT(reference) DO UPDATE SET
                response_payload = excluded.response_payload,
                updated_at = CURRENT_TIMESTAMP
            """,
            {
                "reference": payload.accountRef,
                "request_payload": json.dumps(params),
                "response_payload": json.dumps(asdict(result)),
            },
        )

    return result


def get_virtual_account(identifier: str) -> Any:
    result = client.virtual_accounts.get(identifier)

    # Refresh our local copy with whatever Nomba says now, if we have a row for it.
    with get_connection() as conn:
        conn.execute(
            "UPDATE virtual_accounts SET response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE reference = ?",
            (json.dumps(asdict(result)), identifier),
        )

    return result


def update_virtual_account(
    identifier: str, payload: UpdateVirtualAccountRequest
) -> Any:
    params = payload.model_dump(exclude_none=True)
    result = client.virtual_accounts.update(identifier, **params)

    # new_account_ref renames the account going forward, so follow it in our local copy too.
    with get_connection() as conn:
        conn.execute(
            "UPDATE virtual_accounts SET reference = ?, response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE reference = ?",
            (payload.newAccountRef or identifier, json.dumps(result), identifier),
        )

    return result


def expire_virtual_account(identifier: str) -> Any:
    result = client.virtual_accounts.expire(identifier)

    with get_connection() as conn:
        conn.execute(
            "UPDATE virtual_accounts SET status = 'expired', response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE reference = ?",
            (json.dumps(result), identifier),
        )

    return result


def list_virtual_accounts(
    filter_payload: FilterVirtualAccountsRequest, cursor: str | None, limit: int | None
) -> Any:
    filter_dict = filter_payload.model_dump(exclude_none=True) or None
    accounts, next_cursor = client.virtual_accounts.list(
        cast("FilterVirtualAccountsParams | None", filter_dict),
        cursor=cursor,
        limit=limit,
    )
    return {"accounts": [asdict(a) for a in accounts], "cursor": next_cursor}
