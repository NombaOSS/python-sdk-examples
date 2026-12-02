from pydantic import BaseModel, Field


class RepushRequest(BaseModel):
    hookRequestId: str = Field(min_length=1)
