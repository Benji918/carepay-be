from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from decimal import Decimal
from typing import Optional


class NombaCredentials(BaseModel):
    client_id: str
    client_secret: str


class HospitalRegister(BaseModel):
    name: str
    email: str
    phone: str
    address: str
    rc_number: Optional[str] = None
    client_id: str
    client_secret: str
    nomba_account_id: str


class HospitalUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    rc_number: Optional[str] = None


class HospitalResponse(BaseModel):
    id: UUID
    name: str
    email: str
    phone: str
    address: str
    rc_number: Optional[str]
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


__all__ = ['NombaCredentials', 'HospitalRegister', 'HospitalUpdate', 'HospitalResponse', 'BalanceResponse', 'TransactionItem', 'TransactionListResponse']
