from fastapi import APIRouter

from payments_example.payment_methods import service
from payments_example.payment_methods.schemas import (
    DeleteTokenizedCardRequest,
    UpdateTokenizedCardRequest,
)
from payments_example.responses import success_response

router = APIRouter(prefix="/payment-methods", tags=["payment-methods"])


@router.get("")
def list_tokenized_cards(
    customerEmail: str | None = None,
    startDate: str | None = None,
    endDate: str | None = None,
    page: int | None = None,
) -> object:
    return success_response(
        service.list_tokenized_cards(customerEmail, startDate, endDate, page)
    )


@router.put("")
def update_tokenized_card(payload: UpdateTokenizedCardRequest) -> object:
    return success_response(
        service.update_tokenized_card(
            payload.tokenKey, payload.currentEmailAddress, payload.newEmailAddress
        )
    )


@router.delete("")
def delete_tokenized_card(payload: DeleteTokenizedCardRequest) -> object:
    return success_response(service.delete_tokenized_card(payload.tokenKey))
