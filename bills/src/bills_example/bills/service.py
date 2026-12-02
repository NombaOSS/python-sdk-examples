import json
from dataclasses import asdict
from typing import Any

from bills_example.bills.hooks import on_failed_hook, on_pending_hook, on_success_hook
from bills_example.bills.schemas import (
    BuyAirtimeRequest,
    BuyDataRequest,
    PayBettingRequest,
    PayCableRequest,
    PayElectricityRequest,
)
from bills_example.database import get_connection
from bills_example.nomba_client import client

# -- electricity --


def list_electricity_providers() -> list[Any]:
    return client.bill_electricity.get_electricity_providers()


def lookup_meter(disco: str, customer_id: str) -> Any:
    return client.electricity.lookup_meter(disco=disco, customerId=customer_id)


def pay_electricity_bill(payload: PayElectricityRequest) -> Any:
    request_payload = payload.model_dump(exclude_none=True)
    return client.electricity.pay_electricity(
        payload.merchantTxRef,
        disco=payload.disco,
        customerId=payload.customerId,
        amount=payload.amount,
        payerName=payload.payerName,
        meterType=payload.meterType,
        on_success=on_success_hook(
            "electricity", payload.merchantTxRef, payload.amount, request_payload
        ),
        on_pending=on_pending_hook(
            "electricity", payload.merchantTxRef, payload.amount, request_payload
        ),
        on_failed=on_failed_hook(
            "electricity", payload.merchantTxRef, payload.amount, request_payload
        ),
    )


# -- cable TV --


def list_cable_plans(cable_tv_type: str) -> Any:
    return client.bill_cable.get_cable_plans(cableTvType=cable_tv_type)


def lookup_cable_customer(cable_tv_type: str, customer_id: str) -> Any:
    return client.bill_cable.lookup_customer(
        cableTvType=cable_tv_type, customerId=customer_id
    )


def pay_cable_bill(payload: PayCableRequest) -> Any:
    request_payload = payload.model_dump(exclude_none=True)
    return client.cable.subscribe_cable_tv(
        payload.merchantTxRef,
        cableTvType=payload.cableTvType,
        customerId=payload.customerId,
        amount=payload.amount,
        payerName=payload.payerName,
        on_success=on_success_hook(
            "cable", payload.merchantTxRef, payload.amount, request_payload
        ),
        on_pending=on_pending_hook(
            "cable", payload.merchantTxRef, payload.amount, request_payload
        ),
        on_failed=on_failed_hook(
            "cable", payload.merchantTxRef, payload.amount, request_payload
        ),
    )


# -- betting --


def list_betting_providers() -> list[Any]:
    return client.bill_betting.get_betting_providers()


def lookup_betting_customer(betting_provider: str, customer_id: str) -> Any:
    return client.bill_betting.lookup_customer(
        bettingProvider=betting_provider, customerId=customer_id
    )


def pay_betting_bill(payload: PayBettingRequest) -> Any:
    request_payload = payload.model_dump(exclude_none=True)
    return client.betting.pay_betting(
        payload.merchantTxRef,
        bettingProvider=payload.bettingProvider,
        customerId=payload.customerId,
        phoneNumber=payload.phoneNumber,
        amount=payload.amount,
        payerName=payload.payerName,
        on_success=on_success_hook(
            "betting", payload.merchantTxRef, payload.amount, request_payload
        ),
        on_pending=on_pending_hook(
            "betting", payload.merchantTxRef, payload.amount, request_payload
        ),
        on_failed=on_failed_hook(
            "betting", payload.merchantTxRef, payload.amount, request_payload
        ),
    )


# -- airtime --
# No lookup/validate step here: airtime tops up a phone number directly, there's nothing
# to confirm beforehand the way a meter or smartcard number is confirmed.


def buy_airtime(payload: BuyAirtimeRequest) -> Any:
    request_payload = payload.model_dump(exclude_none=True)
    return client.airtime.buy_airtime(
        payload.merchantTxRef,
        amount=payload.amount,
        phoneNumber=payload.phoneNumber,
        network=payload.network,
        **({"senderName": payload.senderName} if payload.senderName else {}),
        on_success=on_success_hook(
            "airtime", payload.merchantTxRef, payload.amount, request_payload
        ),
        on_pending=on_pending_hook(
            "airtime", payload.merchantTxRef, payload.amount, request_payload
        ),
        on_failed=on_failed_hook(
            "airtime", payload.merchantTxRef, payload.amount, request_payload
        ),
    )


# -- data --


def list_data_plans(network: str) -> list[Any]:
    return client.bill_data.get_data_plans(network)


def buy_data(payload: BuyDataRequest) -> Any:
    request_payload = payload.model_dump(exclude_none=True)
    return client.data.buy_data(
        payload.merchantTxRef,
        productId=payload.productId,
        phoneNumber=payload.phoneNumber,
        network=payload.network,
        **({"senderName": payload.senderName} if payload.senderName else {}),
        on_success=on_success_hook(
            "data", payload.merchantTxRef, None, request_payload
        ),
        on_pending=on_pending_hook(
            "data", payload.merchantTxRef, None, request_payload
        ),
        on_failed=on_failed_hook("data", payload.merchantTxRef, None, request_payload),
    )


# -- shared: requery by merchant_tx_ref --
# No dedicated "get one bill payment" endpoint on any biller service, so this goes through
# the requery service, keyed on the merchant_tx_ref the caller chose.


def get_bill_details(bill_id: str) -> Any:
    result = client.requery.fetch_parent_transaction(merchantTxRef=bill_id)

    # Refresh our local copy with whatever Nomba says now, if we have a row for it.
    with get_connection() as conn:
        conn.execute(
            "UPDATE bill_payments SET response_payload = ?, updated_at = CURRENT_TIMESTAMP WHERE reference = ?",
            (json.dumps(asdict(result)), bill_id),
        )

    return result


# -- customer subscription history --
# There's no server-side "list this customer's past bills" endpoint either, so we scan recent
# parent-account transactions and match on customer_biller_id (the meter, smartcard, betting
# account or phone number the payment went to).
# ponytail: client-side scan capped at SCAN_LIMIT transactions, not indexed by customer. Swap
# for a real lookup (e.g. your own DB of past payments) if this needs to be fast or complete.
SCAN_LIMIT = 500


def get_customer_subscription_history(
    customer_id: str, max_results: int = 5
) -> list[Any]:
    matches: list[Any] = []

    for scanned, txn in enumerate(
        client.transactions.iterate_parent_transactions(), start=1
    ):
        if txn.customerBillerId == customer_id:
            matches.append(txn)
            if len(matches) >= max_results:
                break
        if scanned >= SCAN_LIMIT:
            break

    return matches
