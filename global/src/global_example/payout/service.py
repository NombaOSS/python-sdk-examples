import json
from dataclasses import asdict
from typing import Any, cast

from nomba.v1.globals.payouts.types import (
    AuthorizeExchangeParams,
    AuthorizeTransferParams,
    ConvertMoneyParams,
    ExchangeRatesParams,
    InstitutionProvidersParams,
    PaymentMethodsParams,
)

from global_example.database import get_connection
from global_example.nomba_client import client
from global_example.payout.hooks import on_failed_hook, on_pending_hook, on_success_hook
from global_example.payout.schemas import (
    AuthorizeExchangeRequest,
    AuthorizeTransferRequest,
    ConvertRequest,
)


def list_accounts() -> Any:
    return client.payouts.list_accounts()


def get_account(account_id: str) -> Any:
    return client.payouts.get_account(account_id)


def list_sandbox_accounts() -> Any:
    return client.payouts.list_sandbox_accounts()


def get_sandbox_account(account_id: str) -> Any:
    return client.payouts.get_sandbox_account(account_id)


def exchange_rates(from_currency: str, to_currency: str, region: str | None) -> Any:
    params: dict[str, str] = {"from": from_currency, "to": to_currency}
    if region:
        params["region"] = region
    return client.payouts.exchange_rates(**cast(ExchangeRatesParams, params))


def convert(payload: ConvertRequest) -> Any:
    return client.payouts.convert(
        **cast(ConvertMoneyParams, payload.model_dump(exclude_none=True))
    )


def institution_providers(
    is_mobile_money: bool | None, country_iso_code: str | None
) -> Any:
    params: dict[str, Any] = {}
    if is_mobile_money is not None:
        params["isMobileMoney"] = is_mobile_money
    if country_iso_code:
        params["countryIsoCode"] = country_iso_code
    return client.payouts.institution_providers(
        **cast(InstitutionProvidersParams, params)
    )


def payment_methods(
    destination_country_iso_code: str | None,
    destination_currency: str | None,
    code: str | None,
    name: str | None,
) -> Any:
    params = {
        k: v
        for k, v in {
            "destinationCountryIsoCode": destination_country_iso_code,
            "destinationCurrency": destination_currency,
            "code": code,
            "name": name,
        }.items()
        if v is not None
    }
    return client.payouts.payment_methods(**cast(PaymentMethodsParams, params))


def authorize_transfer(payload: AuthorizeTransferRequest) -> Any:
    params = payload.model_dump(exclude_none=True, exclude={"idempotencyKey"})
    return client.payouts.authorize_transfer(
        payload.idempotencyKey,
        **cast(AuthorizeTransferParams, params),
        on_success=on_success_hook(
            "transfer",
            payload.idempotencyKey,
            payload.amount,
            payload.sourceCurrency,
            payload.destinationCurrency,
            params,
        ),
        on_pending=on_pending_hook(
            "transfer",
            payload.idempotencyKey,
            payload.amount,
            payload.sourceCurrency,
            payload.destinationCurrency,
            params,
        ),
        on_failed=on_failed_hook(
            "transfer",
            payload.idempotencyKey,
            payload.amount,
            payload.sourceCurrency,
            payload.destinationCurrency,
            params,
        ),
    )


def authorize_exchange(payload: AuthorizeExchangeRequest) -> Any:
    params = payload.model_dump(exclude_none=True, exclude={"idempotencyKey"})
    return client.payouts.authorize_exchange(
        payload.idempotencyKey,
        **cast(AuthorizeExchangeParams, params),
        on_success=on_success_hook(
            "exchange",
            payload.idempotencyKey,
            payload.amount,
            payload.sourceCurrency,
            payload.destinationCurrency,
            params,
        ),
        on_pending=on_pending_hook(
            "exchange",
            payload.idempotencyKey,
            payload.amount,
            payload.sourceCurrency,
            payload.destinationCurrency,
            params,
        ),
        on_failed=on_failed_hook(
            "exchange",
            payload.idempotencyKey,
            payload.amount,
            payload.sourceCurrency,
            payload.destinationCurrency,
            params,
        ),
    )


# A row created by on_pending_hook may still have no transaction_id (PayoutResult's
# wt_transaction_id can be absent while pending) -- match on the idempotency_key this query
# result carries instead, when present, so that row gets found and backfilled with
# transaction_id here. Falls back to matching on transaction_id itself otherwise.
def get_payout_transaction(transaction_id: str) -> Any:
    result = client.payouts.get_transaction(transaction_id)

    with get_connection() as conn:
        if result.idempotencyKey:
            conn.execute(
                "UPDATE payouts SET transaction_id = ?, status = ?, response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE reference = ?",
                (
                    transaction_id,
                    result.status,
                    json.dumps(asdict(result)),
                    result.idempotencyKey,
                ),
            )
        else:
            conn.execute(
                "UPDATE payouts SET transaction_id = ?, status = ?, response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE transaction_id = ?",
                (
                    transaction_id,
                    result.status,
                    json.dumps(asdict(result)),
                    transaction_id,
                ),
            )

    return result
