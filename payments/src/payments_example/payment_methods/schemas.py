from pydantic import BaseModel, Field


class UpdateTokenizedCardRequest(BaseModel):
    tokenKey: str = Field(min_length=1)
    currentEmailAddress: str
    newEmailAddress: str


class DeleteTokenizedCardRequest(BaseModel):
    tokenKey: str = Field(min_length=1)
