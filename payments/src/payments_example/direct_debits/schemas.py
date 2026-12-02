from typing import Literal

from pydantic import BaseModel, Field

Frequency = Literal[
    "VARIABLE",
    "WEEKLY",
    "EVERY_TWO_WEEKS",
    "MONTHLY",
    "EVERY_TWO_MONTHS",
    "EVERY_THREE_MONTHS",
    "EVERY_FOUR_MONTHS",
    "EVERY_FIVE_MONTHS",
    "EVERY_SIX_MONTHS",
    "EVERY_SEVEN_MONTHS",
    "EVERY_EIGHT_MONTHS",
    "EVERY_NINE_MONTHS",
    "EVERY_TEN_MONTHS",
    "EVERY_ELEVEN_MONTHS",
    "EVERY_TWELVE_MONTHS",
]


class CreateMandateRequest(BaseModel):
    customerAccountNumber: str = Field(min_length=1)
    bankCode: str = Field(min_length=1)
    customerName: str = Field(min_length=1)
    customerAddress: str | None = None
    customerAccountName: str = Field(min_length=1)
    amount: float = Field(gt=0)
    frequency: Frequency
    narration: str | None = None
    customerPhoneNumber: str | None = None
    merchantReference: str = Field(pattern=r"^\d+$")
    startDate: str = Field(min_length=1)
    endDate: str = Field(min_length=1)
    customerEmail: str
    startImmediately: bool | None = None


class DebitMandateRequest(BaseModel):
    mandateId: str = Field(min_length=1)
    amount: str = Field(min_length=1)


class UpdateMandateStatusRequest(BaseModel):
    mandateId: str = Field(min_length=1)
    status: Literal["SUSPEND", "ACTIVE", "DELETE"]
