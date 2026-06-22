from pydantic import BaseModel
from uuid import UUID
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from app.modules.patients.models import WardType, PatientType


class PatientCreate(BaseModel):
    email: str
    password: str
    first_name: str
    last_name: str
    phone: str
    date_of_birth: Optional[date] = None
    address: Optional[str] = None
    ward: WardType
    patient_type: PatientType
    amount: Decimal


class PatientUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    date_of_birth: Optional[date] = None
    address: Optional[str] = None
    ward: Optional[WardType] = None
    patient_type: Optional[PatientType] = None


class PatientResponse(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    phone: str
    date_of_birth: Optional[date]
    address: Optional[str]
    ward: str
    patient_type: str
    nomba_account_ref: Optional[str]
    nomba_bank_account_number: Optional[str]
    nomba_bank_account_name: Optional[str]
    nomba_bank_name: Optional[str]
    nomba_account_status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CreatedInvoice(BaseModel):
    id: UUID
    invoice_number: str
    amount: str
    status: str
    description: str
    due_date: Optional[date]
    virtual_account_number: Optional[str]
    virtual_account_name: Optional[str]
    bank_name: Optional[str]


class PatientCreateResponse(BaseModel):
    patient: PatientResponse
    invoice: CreatedInvoice


class PatientListResponse(BaseModel):
    items: list[PatientResponse]
    total: int
    page: int
    limit: int


class InvoiceItem(BaseModel):
    id: UUID
    invoice_number: str
    amount: str
    status: str
    due_date: Optional[date]
    created_at: datetime

    class Config:
        from_attributes = True


class InvoiceListResponse(BaseModel):
    items: list[InvoiceItem]
    total: int
    page: int
    limit: int


class TransactionHistoryItem(BaseModel):
    id: UUID
    amount: str
    currency: str
    status: str
    narration: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class TransactionHistoryResponse(BaseModel):
    items: list[TransactionHistoryItem]
    total: int
    page: int
    limit: int


__all__ = [
    'PatientCreate', 'PatientUpdate', 'PatientResponse', 'PatientCreateResponse',
    'PatientListResponse', 'CreatedInvoice', 
    'InvoiceItem', 'InvoiceListResponse', 'TransactionHistoryItem', 'TransactionHistoryResponse',
]
