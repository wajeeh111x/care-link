from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.models import UserRole
from app.schemas.registration import RegistrationBase


class LoginRequest(RegistrationBase):
    """Same email normalization and secret handling as registration."""


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = 900


class CurrentUserResponse(BaseModel):
    id: UUID
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime
