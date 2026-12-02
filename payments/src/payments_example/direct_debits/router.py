from fastapi import APIRouter, Query

from payments_example.direct_debits import service
from payments_example.direct_debits.schemas import (
    CreateMandateRequest,
    DebitMandateRequest,
    UpdateMandateStatusRequest,
)
from payments_example.responses import success_response

router = APIRouter(prefix="/direct-debits", tags=["direct-debits"])


@router.post("")
def create_mandate(payload: CreateMandateRequest) -> object:
    return success_response(service.create_mandate(payload))


@router.get("/{mandate_id}")
def get_mandate_status(mandate_id: str) -> object:
    return success_response(service.get_mandate_status(mandate_id))


@router.post("/debit")
def debit_mandate(payload: DebitMandateRequest) -> object:
    return success_response(service.debit_mandate(payload))


@router.put("/status")
def update_mandate_status(payload: UpdateMandateStatusRequest) -> object:
    return success_response(service.update_mandate_status(payload))


@router.get("")
def list_mandates(
    page: int = 0,
    pageSize: int = 20,
    from_: str | None = Query(default=None, alias="from"),
    to: str | None = None,
    status: str | None = None,
) -> object:
    return success_response(service.list_mandates(page, pageSize, from_, to, status))
