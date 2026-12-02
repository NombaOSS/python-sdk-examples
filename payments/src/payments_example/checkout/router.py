from typing import Literal

from fastapi import APIRouter

from payments_example.checkout import service
from payments_example.checkout.schemas import (
    CancelOrderRequest,
    ChargeTokenizedCardRequest,
    CreateOrderRequest,
    RefundRequest,
)
from payments_example.responses import success_response

router = APIRouter(prefix="/checkout", tags=["checkout"])


@router.post("/orders")
def create_order(payload: CreateOrderRequest) -> object:
    return success_response(service.create_order(payload))


@router.get("/transaction")
def fetch_transaction(
    idType: Literal["ORDER_ID", "ORDER_REFERENCE"] | None = None, id: str | None = None
) -> object:
    return success_response(service.fetch_transaction(idType, id))


@router.post("/orders/cancel")
def cancel_order(payload: CancelOrderRequest) -> object:
    return success_response(service.cancel_order(payload.orderReference))


@router.post("/refund")
def refund(payload: RefundRequest) -> object:
    return success_response(service.refund(payload))


@router.post("/charge-tokenized-card")
def charge_tokenized_card(payload: ChargeTokenizedCardRequest) -> object:
    return success_response(service.charge_tokenized_card(payload))
