"""Pydantic schemas for authentication and user accounts."""

import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserBase(BaseModel):
    """Base user attributes."""

    email: EmailStr = Field(..., description="User unique email address")
    display_name: Optional[str] = Field(None, max_length=100, description="User friendly display name")


class UserCreate(UserBase):
    """Registration payload for creating a new user account."""

    password: str = Field(..., min_length=8, max_length=128, description="User password (min 8 characters)")


class UserLogin(BaseModel):
    """Credentials payload for authenticating a user."""

    email: EmailStr = Field(..., description="User registered email address")
    password: str = Field(..., description="User password")


class UserResponse(UserBase):
    """User account response representation."""

    id: uuid.UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    """JWT authorization tokens response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: Optional[UserResponse] = None


class TokenRefreshRequest(BaseModel):
    """Payload to refresh an access token using a refresh token."""

    refresh_token: str = Field(..., description="Valid refresh token")
