from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from app.schemas.users import UserRead


class RegisterRequest(BaseModel):
    email: EmailStr = Field(description="User email address. Used for login.", examples=["reader@example.com"])
    password: str = Field(description="Plain-text password to be hashed before storage.", examples=["StrongPass123!"])
    display_name: str = Field(description="Public display name shown in article and comment authorship.", examples=["Alex Reader"])
    bio: Optional[str] = Field(default=None, description="Optional short profile bio.", examples=["Backend engineer and docs contributor."])


class LoginRequest(BaseModel):
    username: str = Field(description="Email address used to authenticate.", examples=["reader@example.com"])
    password: str = Field(description="Plain-text password for the account.", examples=["StrongPass123!"])


class TokenResponse(BaseModel):
    access_token: str = Field(description="JWT access token for authenticated requests.", examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."])
    token_type: str = Field(default="bearer", description="Token type for the Authorization header.", examples=["bearer"])


class ProfileUpdateRequest(BaseModel):
    display_name: Optional[str] = Field(
        default=None,
        description="Updated public display name.",
        examples=["Alexandra Reader"],
    )
    bio: Optional[str] = Field(
        default=None,
        description="Updated short profile bio.",
        examples=["Writes and curates platform documentation."],
    )


class AuthUserResponse(UserRead):
    pass
