from nomba.http import Network
from pydantic import BaseModel, Field

# -- electricity --


class LookupMeterRequest(BaseModel):
    disco: str = Field(min_length=1)
    customerId: str = Field(min_length=1)


class PayElectricityRequest(BaseModel):
    disco: str = Field(min_length=1)
    customerId: str = Field(min_length=1)
    amount: float = Field(gt=0)
    payerName: str = Field(min_length=1)
    meterType: str = Field(min_length=1)
    merchantTxRef: str = Field(min_length=1)


# -- cable TV --


class LookupCableCustomerRequest(BaseModel):
    cableTvType: str = Field(min_length=1)
    customerId: str = Field(min_length=1)


class PayCableRequest(BaseModel):
    cableTvType: str = Field(min_length=1)
    customerId: str = Field(min_length=1)
    amount: float = Field(gt=0)
    payerName: str = Field(min_length=1)
    merchantTxRef: str = Field(min_length=1)


# -- betting --


class LookupBettingCustomerRequest(BaseModel):
    bettingProvider: str = Field(min_length=1)
    customerId: str = Field(min_length=1)


class PayBettingRequest(BaseModel):
    bettingProvider: str = Field(min_length=1)
    customerId: str = Field(min_length=1)
    phoneNumber: str = Field(min_length=1)
    amount: float = Field(gt=0)
    payerName: str = Field(min_length=1)
    merchantTxRef: str = Field(min_length=1)


# -- airtime --


class BuyAirtimeRequest(BaseModel):
    phoneNumber: str = Field(min_length=11, max_length=13)
    network: Network
    amount: float = Field(gt=0)
    merchantTxRef: str = Field(min_length=1)
    senderName: str | None = None


# -- data --


class BuyDataRequest(BaseModel):
    productId: str = Field(min_length=1)
    phoneNumber: str = Field(min_length=11, max_length=13)
    network: Network
    merchantTxRef: str = Field(min_length=1)
    senderName: str | None = None
