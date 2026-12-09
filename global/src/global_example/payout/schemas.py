from typing import Literal

from pydantic import BaseModel, Field

PaymentMethod = Literal[
    "BANK", "MobileMoney", "INTERAC", "FASTER_PAYMENTS", "SEPA", "ACH", "WIRE"
]


class ConvertRequest(BaseModel):
    amount: float = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    destinationCurrency: str = Field(min_length=3, max_length=3)
    transactionType: str = Field(min_length=1)


class BeneficiarySchema(BaseModel):
    beneficiaryEmail: str | None = None
    securityQuestion: str | None = None
    securityQuestionAnswer: str | None = None
    transitNumber: str | None = None
    beneficiaryAddress: str | None = None
    beneficiaryCity: str | None = None
    beneficiaryState: str | None = None
    beneficiaryPostCode: str | None = None


class AuthorizeTransferRequest(BaseModel):
    idempotencyKey: str = Field(min_length=1)
    amount: float = Field(gt=0)
    sourceCurrency: str = Field(min_length=3, max_length=3)
    destinationCurrency: str = Field(min_length=3, max_length=3)
    receiverName: str = Field(min_length=1)
    sourceCountryIsoCode: str = Field(min_length=2, max_length=2)
    destinationCountryIsoCode: str = Field(min_length=2, max_length=2)
    paymentMethod: PaymentMethod
    accountType: Literal["INDIVIDUAL", "CORPORATE"]
    accountNumber: str | None = None
    institutionCode: str | None = None
    institutionName: str | None = None
    bankAccountType: Literal["CHECKING", "SAVINGS"] | None = None
    purposeOfPayment: str | None = None
    narration: str | None = None
    lockedExchangeRateId: str | None = None
    bankAddress: str | None = None
    bankCity: str | None = None
    bankState: str | None = None
    bankZipCode: str | None = None
    beneficiary: BeneficiarySchema | None = None


class AuthorizeExchangeRequest(BaseModel):
    idempotencyKey: str = Field(min_length=1)
    amount: float = Field(gt=0)
    sourceCurrency: str = Field(min_length=3, max_length=3)
    destinationCurrency: str = Field(min_length=3, max_length=3)
    senderName: str = Field(min_length=1)
    receiverName: str = Field(min_length=1)
    sourceCountryIsoCode: str = Field(min_length=2, max_length=2)
    destinationCountryIsoCode: str = Field(min_length=2, max_length=2)
    narration: str | None = None
    lockedExchangeRateId: str | None = None
