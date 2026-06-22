from fastapi import APIRouter, Depends, Query, HTTPException, status
from uuid import UUID
from decimal import Decimal
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.hospitals.models import Hospital
from app.modules.hospitals.service import HospitalService
from app.modules.patients.models import Patient
from app.modules.patients.service import PatientService
from app.modules.payments.models import Invoice, Transaction
from app.modules.payments.service import PaymentService
from app.modules.payments.schemas import (
    InvoiceCreate,
    InvoiceUpdate,
    InvoiceResponse,
    InvoiceListResponse,
    TransactionResponse,
    TransactionListResponse,
)

router = APIRouter(prefix="", tags=["payments"])
payment_service = PaymentService()
auth_service=AuthService()
hospital_service=HospitalService()
patient_service=PatientService()
payment_service=PaymentService()

async def get_current_hospital(current_user: User = Depends(auth_service.get_current_user)) -> Hospital:
    return await hospital_service.get_by_user(current_user)


def invoice_to_response(inv: Invoice) -> dict:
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


def transaction_to_response(txn: Transaction) -> dict:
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


@router.post("/invoices", response_model=InvoiceResponse, status_code=201)
async def create_invoice(
    data: InvoiceCreate,
    hospital: Hospital = Depends(get_current_hospital),
):
    patient = await patient_service.get_patient(hospital, data.patient_id)
    count = await Invoice.filter(hospital=hospital).count()
    invoice_number = f"INV-{hospital.id.hex[:8].upper()}-{count + 1:05d}"
    invoice = await Invoice.create(
        hospital=hospital,
        patient=patient,
        invoice_number=invoice_number,
        description=data.description,
        amount=data.amount,
        due_date=data.due_date,
    )
    return invoice_to_response(invoice)


@router.get("/invoices", response_model=InvoiceListResponse)
async def list_invoices(
    patient_id: UUID | None = Query(None),
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(get_current_hospital),
):
    filters = {"hospital": hospital}
    if patient_id:
        filters["patient_id"] = patient_id
    if status:
        filters["status"] = status
    offset = (page - 1) * limit
    items = await Invoice.filter(**filters).order_by("-created_at").offset(offset).limit(limit)
    total = await Invoice.filter(**filters).count()
    return {"items": [invoice_to_response(i) for i in items], "total": total, "page": page, "limit": limit}


@router.get("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    invoice_id: UUID,
    hospital: Hospital = Depends(get_current_hospital),
):
    invoice = await Invoice.get_or_none(id=invoice_id, hospital=hospital)
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    return invoice_to_response(invoice)


@router.patch("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def update_invoice(
    invoice_id: UUID,
    data: InvoiceUpdate,
    hospital: Hospital = Depends(get_current_hospital),
):
    invoice = await Invoice.get_or_none(id=invoice_id, hospital=hospital)
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    update_data = data.model_dump(exclude_unset=True)
    if update_data:
        for field, value in update_data.items():
            setattr(invoice, field, value)
        await invoice.save(update_fields=list(update_data.keys()) + ["updated_at"])
    return invoice_to_response(invoice)


@router.delete("/invoices/{invoice_id}", status_code=204)
async def cancel_invoice(
    invoice_id: UUID,
    hospital: Hospital = Depends(get_current_hospital),
):
    invoice = await Invoice.get_or_none(id=invoice_id, hospital=hospital)
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    invoice.status = "cancelled"
    await invoice.save(update_fields=["status", "updated_at"])


@router.get("/transactions", response_model=TransactionListResponse)
async def list_transactions(
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(get_current_hospital),
):
    filters = {"hospital": hospital}
    if status:
        filters["status"] = status
    offset = (page - 1) * limit
    items = await Transaction.filter(**filters).order_by("-created_at").offset(offset).limit(limit)
    total = await Transaction.filter(**filters).count()
    return {"items": [transaction_to_response(t) for t in items], "total": total, "page": page, "limit": limit}


@router.get("/transactions/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: UUID,
    hospital: Hospital = Depends(get_current_hospital),
):
    txn = await Transaction.get_or_none(id=transaction_id, hospital=hospital)
    if not txn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return transaction_to_response(txn)


@router.post("/transactions/{transaction_id}/requery")
async def requery_transaction(
    transaction_id: UUID,
    hospital: Hospital = Depends(get_current_hospital),
):
    txn = await Transaction.get_or_none(id=transaction_id, hospital=hospital)
    if not txn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    if not txn.nomba_session_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Transaction has no session ID to requery")
    data = await payment_service.requery_transaction(hospital, txn.nomba_session_id)
    return {"status": data.get("status"), "data": data}
