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
        if not EmailStr.validate(value):
            raise ValueError("Email must be valid")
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
        if not EmailStr.validate(value):
            raise ValueError("Email must be valid")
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
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: UUID
    email: str
    role: str
    is_active: bool
    is_verified: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
