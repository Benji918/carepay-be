import uuid
import re
from pydantic import BaseModel, field_validator, EmailStr
from uuid import UUID
from datetime import datetime
from decimal import Decimal
from typing import Optional
from app.modules.hospitals.models import HospitalType, HospitalState, RecordManagement
from app.core.validators import verify_email_domain

class NombaSetup(BaseModel):
    hospital_id : uuid.UUID
    nomba_account_id: str
    nomba_sub_account_id: str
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
    record_management: RecordManagement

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
    
    @field_validator("hospital_name", "admin_name")
    @classmethod
    def name_must_be_letters_only(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z]+(?:\s[A-Za-z]+)*", value):
            raise ValueError("Must contain only letters and spaces (no numbers or special characters)")
        return value

    @field_validator("email")
    @classmethod
    def email_must_be_valid(cls, value: str) -> str:
        domain, is_valid = verify_email_domain(value)
        if not is_valid:
            raise ValueError("Email domain is not valid")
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
    record_management: Optional[RecordManagement]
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
    patient_name: Optional[str] = None
    patient_phone: Optional[str] = None
    patient_type: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class HospitalTransactionRequest(BaseModel):
    id: UUID
    
    
    
class TransactionListResponse(BaseModel):
    items: list[TransactionItem]
    total: int
    page: int
    limit: int


class DoctorResponse(BaseModel):
    id: UUID
    name: str
    email: str
    phone: str
    is_verified: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BankInfo(BaseModel):
    bank_name: Optional[str] = None
    bank_account_number: Optional[str] = None
    bank_account_name: Optional[str] = None
    bank_code: Optional[str] = None


class ParentAccountDetails(BaseModel):
    account_id: Optional[str] = None
    account_name: Optional[str] = None
    banks: list[BankInfo] = []


class SubAccountDetails(BaseModel):
    account_id: Optional[str] = None
    account_name: Optional[str] = None
    banks: list[BankInfo] = []


class BankAccountDetailsResponse(BaseModel):
    parent: Optional[ParentAccountDetails] = None
    sub_account: Optional[SubAccountDetails] = None


class HospitalDetailResponse(HospitalResponse):
    bank_details: Optional[BankAccountDetailsResponse] = None


__all__ = ['NombaSetup', 'HospitalRegister', 'HospitalUpdate', 'HospitalResponse', 
           'BalanceResponse', 'TransactionItem', 'TransactionListResponse', 
           'HospitalTransactionRequest', 'DoctorResponse',
           'BankAccountDetailsResponse', 'ParentAccountDetails', 'SubAccountDetails',
           'BankInfo', 'HospitalDetailResponse']
