from pydantic import BaseModel, Field, HttpUrl


class InitiateInflowRequest(BaseModel):
    phoneNumber: str = Field(min_length=1)
    callbackUrl: HttpUrl
    amount: float = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)
    topupVendor: str = Field(min_length=1)
    idempotencyKey: str = Field(min_length=1)
