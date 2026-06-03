from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    message: str = Field(description="Human-readable result message.", examples=["Article archived"])


class TimestampedSchema(ORMModel):
    created_at: datetime
    updated_at: datetime
