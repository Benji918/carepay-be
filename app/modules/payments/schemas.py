from pydantic import BaseModel
from uuid import UUID
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from app.modules.payments.models import Invoice, Transaction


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
    items: list["InvoiceResponse"]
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
    items: list["TransactionResponse"]
    total: int
    page: int
    limit: int


def invoice_to_dict(inv: Invoice) -> dict:
    return {
        "id": inv.id,
        "hospital_id": inv.hospital_id,
        "patient_id": inv.patient_id,
        "invoice_number": inv.invoice_number,
        "description": inv.description,
        "amount": str(inv.amount),
        "amount_paid": str(inv.amount_paid),
        "status": inv.status.value if hasattr(inv.status, "value") else inv.status,
        "due_date": inv.due_date,
        "paid_at": inv.paid_at,
        "created_at": inv.created_at,
        "updated_at": inv.updated_at,
    }


def transaction_to_dict(txn: Transaction) -> dict:
    return {
        "id": txn.id,
        "hospital_id": txn.hospital_id,
        "patient_id": txn.patient_id,
        "invoice_id": txn.invoice_id,
        "nomba_transaction_id": txn.nomba_transaction_id,
        "amount": str(txn.amount),
        "currency": txn.currency,
        "status": txn.status.value if hasattr(txn.status, "value") else txn.status,
        "narration": txn.narration,
        "sender_account_name": txn.sender_account_name,
        "sender_bank_name": txn.sender_bank_name,
        "source": txn.source,
        "created_at": txn.created_at,
        "updated_at": txn.updated_at,
    }


__all__ = [
    'InvoiceCreate', 'InvoiceUpdate', 'InvoiceResponse', 'InvoiceListResponse',
    'TransactionResponse', 'TransactionListResponse',
    'invoice_to_dict', 'transaction_to_dict',
]
