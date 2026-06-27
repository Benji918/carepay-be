from pydantic import BaseModel
from uuid import UUID
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from app.modules.patients.models import WardType, PatientType


class AdmissionPatientCreate(BaseModel):
    email: str
    password: str
    full_name: str
    phone: str
    ward: WardType
    patient_type: PatientType
    his_number: Optional[str] = None
    amount: Decimal


class AdmissionPatientUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    ward: Optional[WardType] = None
    patient_type: Optional[PatientType] = None


class AdmissionPatientResponse(BaseModel):
    id: UUID
    full_name: str
    phone: str
    ward: str
    his_number: Optional[str]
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


class AdmissionPatientCreateResponse(BaseModel):
    patient: AdmissionPatientResponse
    invoice: CreatedInvoice


class AdmissionPatientListResponse(BaseModel):
    items: list[AdmissionPatientResponse]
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


class WalkInPatientCreate(BaseModel):
    full_name: str
    phone: str
    patient_location: str
    amount: Decimal
    payer_name: str


class WalkInPatientResponse(BaseModel):
    id: UUID
    full_name: str
    phone: str
    patient_location: str
    amount: str
    payer_name: str
    nomba_bank_account_number: Optional[str]
    nomba_bank_account_name: Optional[str]
    nomba_bank_name: Optional[str]
    nomba_account_status: str
    paid: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WalkInPatientListResponse(BaseModel):
    items: list[WalkInPatientResponse]
    total: int
    page: int
    limit: int


__all__ = [
    'AdmissionPatientCreate', 'AdmissionPatientUpdate', 'AdmissionPatientResponse', 'AdmissionPatientCreateResponse',
    'AdmissionPatientListResponse', 'CreatedInvoice',
    'InvoiceItem', 'InvoiceListResponse', 'TransactionHistoryItem', 'TransactionHistoryResponse',
    'WalkInPatientCreate', 'WalkInPatientResponse', 'WalkInPatientListResponse',
]
