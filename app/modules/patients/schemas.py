from __future__ import annotations
from pydantic import field_validator, field_serializer
from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from decimal import Decimal
from typing import Optional
from app.modules.patients.models import WardType, PatientType, VA_TYPE
from app.modules.hospitals.schemas import DoctorResponse
import re


class AdmissionPatientCreate(BaseModel):
    """Request schema for creating an admission patient."""
    full_name: str
    phone: str
    ward: WardType
    patient_type: PatientType
    his_number: Optional[str] = None
    amount: Decimal
    doctor_id: Optional[UUID] = None
    
    @field_validator("full_name")
    @classmethod
    def name_must_be_letters_only(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z]+(?:\s[A-Za-z]+)*", value):
            raise ValueError("Must contain only letters and spaces (no numbers or special characters)!")
        return value
    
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
    
    @field_validator('amount')
    @classmethod
    def amount_must_be_positive(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("Amount must be greater than 0")
        return value


class AdmissionPatientUpdate(BaseModel):
    """Request schema for updating an admission patient."""

    full_name: Optional[str] = None
    phone: Optional[str] = None
    ward: Optional[WardType] = None
    patient_type: Optional[PatientType] = None


class AdmissionPatientResponse(BaseModel):
    """Response schema for a single admission patient."""

    id: UUID
    full_name: str
    phone: str
    ward: str
    his_number: Optional[str]
    patient_type: str
    doctor: Optional[DoctorResponse] = None
    nomba_account_ref: Optional[str]
    nomba_bank_account_number: Optional[str]
    nomba_bank_account_name: Optional[str]
    nomba_bank_name: Optional[str]
    nomba_account_status: str
    nomba_virtual_account_type: VA_TYPE = VA_TYPE.STATIC_VA
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class VirtualAccountInfo(BaseModel):
    """Virtual account details returned after patient creation."""

    account_number: Optional[str]
    account_name: Optional[str]
    bank_name: Optional[str]
    amount: Optional[Decimal]
    expires_at: Optional[datetime] = None
    virtual_account_type: Optional[VA_TYPE] = None

    @field_serializer("amount")
    def serialize_amount(self, v: Decimal | None) -> str | None:
        if v is None:
            return None
        return f"{v:.2f}"
    


class AdmissionPatientCreateResponse(BaseModel):
    """Response schema returned when creating a new admission patient."""

    patient: AdmissionPatientResponse
    virtual_account: VirtualAccountInfo


class AdmissionPatientListResponse(BaseModel):
    """Paginated list of admission patients."""

    items: list[AdmissionPatientResponse]
    total: int
    page: int
    limit: int


class TransactionDetailItem(BaseModel):
    """A single transaction with full details for patient history views."""

    id: UUID
    amount: Decimal
    currency: str
    status: str
    narration: Optional[str]
    sender_bank_name: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class PatientTransactionSummary(BaseModel):
    """Financial summary for a patient's transaction history."""

    total_paid: Decimal
    balance_owing: Decimal
    pending_transactions: int
    payments_made: int

    @field_serializer("total_paid", "balance_owing")
    def serialize_amount(self, v: Decimal | None) -> str | None:
        if v is None:
            return None
        return f"{v:.2f}"


class AdmissionPatientTransactionHistoryResponse(BaseModel):
    """Full transaction history response for an admission patient."""

    patient: AdmissionPatientResponse
    summary: PatientTransactionSummary
    transactions: list[TransactionDetailItem]
    total: int
    page: int
    limit: int


class WalkInPatientTransactionHistoryResponse(BaseModel):
    """Full transaction history response for a walk-in patient."""

    patient: WalkInPatientResponse
    summary: PatientTransactionSummary
    transactions: list[TransactionDetailItem]
    total: int
    page: int
    limit: int


class WalkInPatientCreate(BaseModel):
    """Request schema for creating a walk-in patient."""

    patient_name: str
    patient_location: str
    amount: Decimal
    payer_name: str
    his_number: str
    
    @field_validator('amount')
    @classmethod
    def amount_must_be_positive(cls, value: Decimal) -> Decimal:
        if value <= 0:
            raise ValueError("Amount must be greater than 0")
        return value
    
    @field_validator("patient_name", "payer_name")
    @classmethod
    def name_must_be_letters_only(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z]+(?:\s[A-Za-z]+)*", value):
            raise ValueError("Must contain only letters and spaces (no numbers or special characters)!")
        return value


class WalkInPatientResponse(BaseModel):
    """Response schema for a single walk-in patient."""

    id: UUID
    patient_location: str
    amount: Decimal
    payer_name: str
    patient_name: str
    nomba_bank_account_number: Optional[str]
    nomba_bank_account_name: Optional[str]
    nomba_bank_name: Optional[str]
    nomba_account_status: str
    nomba_virtual_account_type: str = VA_TYPE.DYNAMIC_VA
    nomba_account_expires_at: Optional[datetime]
    paid: bool
    created_at: datetime
    updated_at: datetime

    @field_serializer("amount")
    def serialize_amount(self, v: Decimal) -> str:
        return f"{v:.2f}"

    class Config:
        from_attributes = True


class WalkInPatientCreateResponse(BaseModel):
    """Response schema returned when creating a new walk-in patient."""
    patient: WalkInPatientResponse
    virtual_account: VirtualAccountInfo


class WalkInPatientListResponse(BaseModel):
    """Paginated list of walk-in patients."""

    items: list[WalkInPatientResponse]
    total: int
    page: int
    limit: int


__all__ = [
    'AdmissionPatientCreate', 'AdmissionPatientUpdate',
    'AdmissionPatientResponse', 'AdmissionPatientCreateResponse',
    'AdmissionPatientListResponse', 'VirtualAccountInfo',
    'TransactionDetailItem', 'PatientTransactionSummary',
    'AdmissionPatientTransactionHistoryResponse', 'WalkInPatientTransactionHistoryResponse',
    'WalkInPatientCreate', 'WalkInPatientCreateResponse', 'WalkInPatientResponse', 'WalkInPatientListResponse',
]
