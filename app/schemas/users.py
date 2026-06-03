from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from app.models.knowledge import UserRole
from app.schemas.common import ORMModel


class UserRead(ORMModel):
    id: int = Field(description="User identifier.", examples=[7])
    email: str = Field(description="User email address.", examples=["reader@example.com"])
    display_name: str = Field(description="Public display name.", examples=["Alex Reader"])
    role: UserRole = Field(description="Current application role.")
    bio: Optional[str] = Field(default=None, description="Optional user biography.")
    created_at: datetime = Field(description="Creation timestamp in UTC.")
    updated_at: datetime = Field(description="Last update timestamp in UTC.")


class UserCreate(BaseModel):
    email: EmailStr = Field(description="User email address.", examples=["reader@example.com"])
    password: str = Field(description="Plain-text password to hash before storage.", examples=["StrongPass123!"])
    display_name: str = Field(description="Public display name.", examples=["Alex Reader"])
    bio: Optional[str] = Field(default=None, description="Optional short profile bio.")
