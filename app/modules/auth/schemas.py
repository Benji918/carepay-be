from pydantic import field_validator
from pydantic import BaseModel, EmailStr
from uuid import UUID
from datetime import datetime
from pydantic_extra_types.phone_numbers import PhoneNumber
from enum import StrEnum
from app.core.validators import verify_email_domain


class UserRole(StrEnum):
    ADMIN = "admin"
    CLERK = "clerk"

class UserRegister(BaseModel):
    email: EmailStr
    password: str
    phone_no: PhoneNumber
    role: UserRole = UserRole.ADMIN 

    @field_validator('phone_no')
    @classmethod
    def phone_no_must_be_nigerian(cls, value: PhoneNumber) -> str:
        if value.country_code != "NG":
            raise ValueError("Phone number must be Nigerian")
        return value.as_international

    @field_validator('password')
    @classmethod
    def password_must_be_at_least_8_characters(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters")
        return value

    @field_validator('email')
    @classmethod
    def email_must_be_valid(cls, value: str) -> str:
        domain, is_valid = verify_email_domain(value)
        if not is_valid:
            raise ValueError("Email domain is not valid")
        return value

    @field_validator('role')
    @classmethod
    def role_must_be_admin_or_clerk(cls, value: str) -> str:
        if value not in [UserRole.ADMIN, UserRole.CLERK]:
            raise ValueError("Role must be admin or clerk")
        return value


class UserLogin(BaseModel):
    email: EmailStr
    password: str
    
    @field_validator('email')
    @classmethod
    def email_must_be_valid(cls, value: str) -> str:
        domain, is_valid = verify_email_domain(value)
        if not is_valid:
            raise ValueError("Email domain is not valid")
        return value

    @field_validator('password')
    @classmethod
    def password_must_be_at_least_8_characters(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters")
        return value


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: UserRole
    requires_password_set: bool = False
    nomba_onboarded: bool = False
    team_invite_accepted: bool = False


class LogoutRequest(BaseModel):
    access_token: str
    refresh_token: str


class RefreshRequest(BaseModel):
    refresh_token: str


class PasswordResetRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str

    @field_validator('new_password')
    @classmethod
    def password_must_be_at_least_8_characters(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters")
        return value

    @field_validator('confirm_password')
    @classmethod
    def passwords_must_match(cls, value: str, info) -> str:
        if 'new_password' in info.data and value != info.data['new_password']:
            raise ValueError("Passwords do not match")
        return value


class PasswordResetResponse(BaseModel):
    message: str


class UserUpdate(BaseModel):
    name: str | None = None
    phone_number: str | None = None


class UserResponse(BaseModel):
    id: UUID
    name: str | None = None
    email: str
    phone_number: str | None = None
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
