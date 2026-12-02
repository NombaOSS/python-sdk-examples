from fastapi import APIRouter, Query

from global_example.payout import service
from global_example.payout.schemas import (
    AuthorizeExchangeRequest,
    AuthorizeTransferRequest,
    ConvertRequest,
)
from global_example.responses import success_response

router = APIRouter(prefix="/global-payout", tags=["global-payout"])


@router.get("/accounts")
def list_accounts() -> object:
    return success_response(service.list_accounts())


@router.get("/accounts/{account_id}")
def get_account(account_id: str) -> object:
    return success_response(service.get_account(account_id))


@router.get("/sandbox/accounts")
def list_sandbox_accounts() -> object:
    return success_response(service.list_sandbox_accounts())


@router.get("/sandbox/accounts/{account_id}")
def get_sandbox_account(account_id: str) -> object:
    return success_response(service.get_sandbox_account(account_id))


@router.get("/exchange-rates")
def exchange_rates(
    from_: str = Query(alias="from", min_length=3, max_length=3),
    to: str = Query(min_length=3, max_length=3),
    region: str | None = None,
) -> object:
    return success_response(service.exchange_rates(from_, to, region))


@router.post("/convert")
def convert(payload: ConvertRequest) -> object:
    return success_response(service.convert(payload))


@router.get("/institution-providers")
def institution_providers(
    isMobileMoney: bool | None = None, countryIsoCode: str | None = None
) -> object:
    return success_response(
        service.institution_providers(isMobileMoney, countryIsoCode)
    )


@router.get("/payment-methods")
def payment_methods(
    destinationCountryIsoCode: str | None = None,
    destinationCurrency: str | None = None,
    code: str | None = None,
    name: str | None = None,
) -> object:
    return success_response(
        service.payment_methods(
            destinationCountryIsoCode, destinationCurrency, code, name
        )
    )


@router.post("/transfer")
def authorize_transfer(payload: AuthorizeTransferRequest) -> object:
    return success_response(service.authorize_transfer(payload))


@router.post("/exchange")
def authorize_exchange(payload: AuthorizeExchangeRequest) -> object:
    return success_response(service.authorize_exchange(payload))


@router.get("/transactions/{transaction_id}")
def get_payout_transaction(transaction_id: str) -> object:
    return success_response(service.get_payout_transaction(transaction_id))
