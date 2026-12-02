import json
from dataclasses import asdict
from typing import Any

from payments_example.database import get_connection
from payments_example.nomba_client import client


# Upserts every card Nomba returns into our local cache, keyed on token_key.
def list_tokenized_cards(
    customer_email: str | None,
    start_date: str | None,
    end_date: str | None,
    page: int | None,
) -> Any:
    params: dict[str, Any] = {}
    if customer_email:
        params["customerEmail"] = customer_email
    if start_date:
        params["startDate"] = start_date
    if end_date:
        params["endDate"] = end_date
    if page is not None:
        params["page"] = page
    cards, cursor = client.checkout.list_tokenized_cards(**params)

    with get_connection() as conn:
        for card in cards:
            if not card.tokenKey:
                continue
            conn.execute(
                """
                INSERT INTO payment_methods (token_key, customer_email, response_payload)
                VALUES (:token_key, :customer_email, :response_payload)
                ON CONFLICT(token_key) DO UPDATE SET
                    customer_email = excluded.customer_email,
                    response_payload = excluded.response_payload,
                    updated_at = CURRENT_TIMESTAMP
                """,
                {
                    "token_key": card.tokenKey,
                    "customer_email": card.customerEmail,
                    "response_payload": json.dumps(asdict(card)),
                },
            )

    return {"cards": [asdict(c) for c in cards], "cursor": cursor}


def update_tokenized_card(
    token_key: str, current_email_address: str, new_email_address: str
) -> Any:
    result = client.checkout.update_tokenized_card(
        token_key, current_email_address, new_email_address
    )

    with get_connection() as conn:
        conn.execute(
            "UPDATE payment_methods SET customer_email = ?, updated_at = CURRENT_TIMESTAMP WHERE token_key = ?",
            (new_email_address, token_key),
        )

    return result


def delete_tokenized_card(token_key: str) -> Any:
    result = client.checkout.delete_tokenized_card(token_key)

    with get_connection() as conn:
        conn.execute("DELETE FROM payment_methods WHERE token_key = ?", (token_key,))

    return result
