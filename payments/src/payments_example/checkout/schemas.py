from typing import Literal

from pydantic import BaseModel, Field, HttpUrl

PaymentMethod = Literal[
    "Card",
    "Transfer",
    "Nomba QR",
    "USSD",
    "Buy Now Pay Later",
    "MOMO",
    "Intl Card",
    "Apple Pay",
    "Intl Transfer",
]


class SplitListEntry(BaseModel):
    accountId: str | None = None
    value: float | None = None


class SplitRequest(BaseModel):
    splitType: Literal["PERCENTAGE", "AMOUNT"] | None = None
    splitList: list[SplitListEntry] | None = None


class OrderSchema(BaseModel):
    orderReference: str | None = None
    customerId: str | None = None
    callbackUrl: HttpUrl
    # Not validated as a strict email format, to avoid an extra dependency (email-validator)
    # for this example app.
    customerEmail: str
    amount: float = Field(gt=0)
    currency: Literal["NGN", "CDF", "USD", "EUR", "GBP"]
    accountId: str | None = None
    allowedPaymentMethods: list[PaymentMethod] | None = None
    splitRequest: SplitRequest | None = None
    orderMetaData: dict[str, str] | None = None


class CreateOrderRequest(BaseModel):
    order: OrderSchema
    tokenizeCard: bool | None = None


class CancelOrderRequest(BaseModel):
    orderReference: str = Field(min_length=1)


class RefundRequest(BaseModel):
    transactionId: str = Field(min_length=1)
    amount: float | None = Field(default=None, gt=0)
    accountNumber: str | None = Field(default=None, min_length=10, max_length=10)
    bankCode: str | None = None


class ChargeTokenizedCardRequest(BaseModel):
    tokenKey: str = Field(min_length=1)
    order: OrderSchema | None = None
