from pydantic import BaseModel, Field


class CreateVirtualAccountRequest(BaseModel):
    accountRef: str = Field(min_length=16, max_length=64)
    accountName: str = Field(min_length=8, max_length=64)
    bvn: str | None = None
    nin: str | None = Field(default=None, pattern=r"^\d{11}$")
    expiryDate: str | None = None
    expectedAmount: float | None = Field(default=None, gt=0)
    callbackUrl: str | None = None
    restrictInflowToAccountName: bool | None = None


class UpdateVirtualAccountRequest(BaseModel):
    newAccountRef: str | None = Field(default=None, min_length=8, max_length=64)
    accountName: str | None = Field(default=None, min_length=8, max_length=64)
    expectedAmount: str | None = None


class FilterVirtualAccountsRequest(BaseModel):
    accountName: str | None = None
    accountRef: str | None = None
    bvn: str | None = None
    bankAccountNumber: str | None = None
    dateCreatedFrom: str | None = None
    dateCreatedTo: str | None = None
    expired: bool | None = None
    resourceAcquired: bool | None = None
