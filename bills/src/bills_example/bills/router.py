from fastapi import APIRouter

from bills_example.bills import service
from bills_example.bills.schemas import (
    BuyAirtimeRequest,
    BuyDataRequest,
    LookupBettingCustomerRequest,
    LookupCableCustomerRequest,
    LookupMeterRequest,
    PayBettingRequest,
    PayCableRequest,
    PayElectricityRequest,
)
from bills_example.responses import success_response

router = APIRouter(prefix="/bills", tags=["bills"])

# -- electricity --


@router.get("/electricity/providers")
def list_electricity_providers() -> object:
    return success_response(service.list_electricity_providers())


@router.post("/electricity/lookup-meter")
def lookup_meter(payload: LookupMeterRequest) -> object:
    return success_response(service.lookup_meter(payload.disco, payload.customerId))


@router.post("/electricity")
def pay_electricity_bill(payload: PayElectricityRequest) -> object:
    return success_response(service.pay_electricity_bill(payload))


@router.get("/electricity/{bill_id}")
def get_electricity_bill_details(bill_id: str) -> object:
    return success_response(service.get_bill_details(bill_id))


# -- cable TV --


@router.get("/cable/plans")
def list_cable_plans(cableTvType: str) -> object:
    return success_response(service.list_cable_plans(cableTvType))


@router.post("/cable/lookup-customer")
def lookup_cable_customer(payload: LookupCableCustomerRequest) -> object:
    return success_response(
        service.lookup_cable_customer(payload.cableTvType, payload.customerId)
    )


@router.post("/cable")
def pay_cable_bill(payload: PayCableRequest) -> object:
    return success_response(service.pay_cable_bill(payload))


# -- betting --


@router.get("/betting/providers")
def list_betting_providers() -> object:
    return success_response(service.list_betting_providers())


@router.post("/betting/lookup-customer")
def lookup_betting_customer(payload: LookupBettingCustomerRequest) -> object:
    return success_response(
        service.lookup_betting_customer(payload.bettingProvider, payload.customerId)
    )


@router.post("/betting")
def pay_betting_bill(payload: PayBettingRequest) -> object:
    return success_response(service.pay_betting_bill(payload))


# -- airtime --


@router.post("/airtime")
def buy_airtime(payload: BuyAirtimeRequest) -> object:
    return success_response(service.buy_airtime(payload))


# -- data --


@router.get("/data/plans/{network}")
def list_data_plans(network: str) -> object:
    return success_response(service.list_data_plans(network))


@router.post("/data")
def buy_data(payload: BuyDataRequest) -> object:
    return success_response(service.buy_data(payload))


# -- shared across billers --


@router.get("/customers/{customer_id}/subscriptions")
def get_customer_subscription_history(customer_id: str) -> object:
    return success_response(service.get_customer_subscription_history(customer_id))
