from fastapi import APIRouter

from payments_example.responses import success_response
from payments_example.virtual_accounts import service
from payments_example.virtual_accounts.schemas import (
    CreateVirtualAccountRequest,
    FilterVirtualAccountsRequest,
    UpdateVirtualAccountRequest,
)

router = APIRouter(prefix="/virtual-accounts", tags=["virtual-accounts"])


@router.post("")
def create_virtual_account(payload: CreateVirtualAccountRequest) -> object:
    return success_response(service.create_virtual_account(payload))


@router.get("/{identifier}")
def get_virtual_account(identifier: str) -> object:
    return success_response(service.get_virtual_account(identifier))


@router.put("/{identifier}")
def update_virtual_account(
    identifier: str, payload: UpdateVirtualAccountRequest
) -> object:
    return success_response(service.update_virtual_account(identifier, payload))


@router.delete("/{identifier}")
def expire_virtual_account(identifier: str) -> object:
    return success_response(service.expire_virtual_account(identifier))


@router.post("/list")
def list_virtual_accounts(
    payload: FilterVirtualAccountsRequest,
    cursor: str | None = None,
    limit: int | None = None,
) -> object:
    return success_response(service.list_virtual_accounts(payload, cursor, limit))
