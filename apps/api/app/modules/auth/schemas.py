import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

from app.models.user import UserRole, UserStatus

_COMPLEXITY_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,}$")


def _validate_password_complexity(password: str) -> str:
    if not _COMPLEXITY_RE.match(password):
        raise ValueError(
            "Password must be at least 8 characters and contain both a letter and a digit."
        )
    return password


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str
    role: UserRole
    display_name: str

    @field_validator("password")
    @classmethod
    def _password_complexity(cls, value: str) -> str:
        return _validate_password_complexity(value)

    @field_validator("role")
    @classmethod
    def _role_not_admin(cls, value: UserRole) -> UserRole:
        if value == UserRole.ADMIN:
            raise ValueError("Cannot self-register as ADMIN.")
        return value


class UserRead(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    id: uuid.UUID
    email: str
    role: UserRole
    status: UserStatus
    email_verified_at: datetime | None


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str


class AccessTokenResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access_token: str
    token_type: str = "bearer"
    user: UserRead


class VerifyEmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _password_complexity(cls, value: str) -> str:
        return _validate_password_complexity(value)


class MessageResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str
