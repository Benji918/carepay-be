import uuid
from pydantic import BaseModel, field_validator, EmailStr
from uuid import UUID
from datetime import datetime
from decimal import Decimal
from typing import Optional
from app.modules.hospitals.models import HospitalType, HospitalState


class NombaSetup(BaseModel):
    hospital_id : uuid.UUID
    nomba_account_id: str
    client_id: str
    client_secret: str


class HospitalRegister(BaseModel):
    hospital_name: str
    email: EmailStr
    phone: str
    address: Optional[str] = None
    password: str
    admin_name: str
    hospital_type: HospitalType
    state: HospitalState

    @field_validator("phone")
    @classmethod
    def phone_must_be_nigerian(cls, value: str) -> str:
        if not value.startswith("+"):
            raise ValueError("Phone number must include a country code (e.g., +234...)")
        if not value.startswith("+234"):
            raise ValueError("Phone number must be Nigerian (+234)")
        stripped = value.lstrip("+")
        if not stripped.isdigit():
            raise ValueError("Phone number must contain only digits after +")
        if len(stripped) < 10 or len(stripped) > 15:
            raise ValueError("Phone number must be 10-15 digits")
        return value

    @field_validator("password")
    @classmethod
    def password_min_length(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters")
        return value


class HospitalUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    


class HospitalResponse(BaseModel):
    id: UUID
    name: str
    email: str
    phone: str
    address: Optional[str]
    hospital_type: HospitalType
    state: HospitalState
    is_verified: bool
    nomba_account_id: Optional[str]
    nomba_onboarded: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BalanceResponse(BaseModel):
    available_balance: Decimal


class TransactionItem(BaseModel):
    id: UUID
    amount: Decimal
    currency: str
    status: str
    narration: Optional[str]
    sender_account_name: Optional[str]
    sender_bank_name: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class TransactionListResponse(BaseModel):
    items: list[TransactionItem]
    total: int
    page: int
    limit: int


__all__ = ['NombaSetup', 'HospitalRegister', 'HospitalUpdate', 'HospitalResponse', 'BalanceResponse', 'TransactionItem', 'TransactionListResponse']
