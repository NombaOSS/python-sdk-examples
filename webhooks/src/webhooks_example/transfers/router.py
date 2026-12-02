from fastapi import APIRouter

from webhooks_example.responses import success_response
from webhooks_example.transfers import service
from webhooks_example.transfers.schemas import (
    BankAccountLookupRequest,
    InitiateTransferRequest,
)

router = APIRouter(prefix="/transfers", tags=["transfers"])


@router.get("/banks")
def list_banks() -> object:
    return success_response(service.list_available_banks())


# We will always lookup the bank account before initiating a transfer so we confirm that the
# bank account exists and is valid.
@router.post("/lookup-bank-account")
def lookup_bank_account(payload: BankAccountLookupRequest) -> object:
    return success_response(
        service.lookup_bank_account(payload.accountNumber, payload.bankCode)
    )


@router.post("")
def initiate_transfer(payload: InitiateTransferRequest) -> object:
    return success_response(service.initiate_transfer(payload))


@router.get("/{transfer_id}")
def get_transfer_details(transfer_id: str) -> object:
    return success_response(service.get_transfer_details(transfer_id))
