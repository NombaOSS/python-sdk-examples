from pydantic import BaseModel, Field


class BankAccountLookupRequest(BaseModel):
    accountNumber: str = Field(min_length=10, max_length=10)
    bankCode: str = Field(min_length=3, max_length=6)


class InitiateTransferRequest(BaseModel):
    amount: float = Field(gt=0)
    accountNumber: str = Field(min_length=10, max_length=10)
    accountName: str = Field(min_length=1)
    bankCode: str = Field(min_length=3, max_length=6)
    merchantTxRef: str = Field(min_length=1)
    senderName: str | None = None
    narration: str | None = None
