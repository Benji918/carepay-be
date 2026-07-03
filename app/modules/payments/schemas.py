from decimal import Decimal
from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from typing import Optional
from app.modules.payments.models import Transaction


class TransactionResponse(BaseModel):
    """Schema for a single transaction returned to API consumers."""

    id: UUID
    hospital_id: UUID
    patient_id: Optional[UUID]
    patient_name: Optional[str] = None
    patient_phone: Optional[str] = None
    patient_type: Optional[str] = None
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
    """Paginated list of transactions."""

    items: list["TransactionResponse"]
    total: int
    page: int
    limit: int


def transaction_to_dict(txn: Transaction) -> dict:
    """Serialize a Transaction model instance to a plain dictionary."""
    return {
        "id": txn.id,
        "hospital_id": txn.hospital_id,
        "patient_id": txn.patient_id,
        "patient_name": txn.patient_name,
        "patient_phone": txn.patient_phone,
        "patient_type": txn.patient_type,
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


class WebhookResponse(BaseModel):
    """Response returned after processing a Nomba webhook."""

    status: str
    event_type: Optional[str] = None
    transaction_id: Optional[str] = None
    amount: Optional[Decimal] = None
    currency: Optional[str] = None
    narration: Optional[str] = None
    sender_account_name: Optional[str] = None
    sender_bank_name: Optional[str] = None
    patient_id: Optional[str] = None
    patient_name: Optional[str] = None
    patient_type: Optional[str] = None


__all__ = [
    'TransactionResponse',
    'TransactionListResponse',
    'transaction_to_dict',
    'WebhookResponse',
]
