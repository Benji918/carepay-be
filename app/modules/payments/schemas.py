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
    'TransactionResponse',
    'TransactionListResponse',
    'transaction_to_dict',
]
