from pydantic import BaseModel
from uuid import UUID
from datetime import date, datetime
from decimal import Decimal
from typing import Optional


class InvoiceCreate(BaseModel):
    patient_id: UUID
    description: str
    amount: Decimal
    due_date: Optional[date] = None


class InvoiceUpdate(BaseModel):
    description: Optional[str] = None
    amount: Optional[Decimal] = None
    due_date: Optional[date] = None
    status: Optional[str] = None


class InvoiceResponse(BaseModel):
    id: UUID
    hospital_id: UUID
    patient_id: UUID
    invoice_number: str
    description: str
    amount: str
    amount_paid: str
    status: str
    due_date: Optional[date]
    paid_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class InvoiceListResponse(BaseModel):
    items: list[InvoiceResponse]
    total: int
    page: int
    limit: int


class TransactionResponse(BaseModel):
    id: UUID
    hospital_id: UUID
    patient_id: Optional[UUID]
    invoice_id: Optional[UUID]
    nomba_transaction_id: Optional[str]
    amount: str
    currency: str
    status: str
    narration: Optional[str]
    sender_account_name: Optional[str]
    sender_bank_name: Optional[str]
    source: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TransactionListResponse(BaseModel):
    items: list[TransactionResponse]
    total: int
    page: int
    limit: int


__all__ = ['InvoiceCreate', 'InvoiceUpdate', 'InvoiceResponse', 'InvoiceListResponse', 'TransactionResponse', 'TransactionListResponse']
