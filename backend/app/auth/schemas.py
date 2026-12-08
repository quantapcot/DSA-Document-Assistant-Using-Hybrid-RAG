from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, SecretStr, StringConstraints

from .models import AccountStatus, Role


def normalize_email(value: str) -> str:
    try:
        address = validate_email(value.strip(), check_deliverability=False, allow_smtputf8=False)
    except EmailNotValidError:
        raise ValueError("Enter a valid email address") from None
    return address.ascii_email.lower()


Email = Annotated[str, StringConstraints(min_length=3, max_length=320), AfterValidator(normalize_email)]
Password = Annotated[SecretStr, Field(min_length=1, max_length=128)]
NewPassword = Annotated[SecretStr, Field(min_length=15, max_length=128)]
OpaqueToken = Annotated[str, StringConstraints(min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]{43}$")]


class AuthInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class EmailInput(AuthInput):
    email: Email = Field(examples=["student@example.com"])


class RegisterInput(EmailInput):
    password: NewPassword


class LoginInput(EmailInput):
    password: Password


class VerifyEmailInput(AuthInput):
    token: OpaqueToken
    password: Password


class ResetPasswordInput(AuthInput):
    token: OpaqueToken
    new_password: NewPassword


class ChangePasswordInput(AuthInput):
    current_password: Password
    new_password: NewPassword


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    role: Role
    status: AccountStatus
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int
    user: UserResponse


class AcceptedResponse(BaseModel):
    message: str


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    detail: ErrorDetail
