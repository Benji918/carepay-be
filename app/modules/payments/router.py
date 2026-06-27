from fastapi import APIRouter, Depends, Query, HTTPException, status
from uuid import UUID
from app.modules.auth.service import AuthService, rbac
from app.modules.hospitals.models import Hospital
from app.modules.patients.models import AdmissionPatient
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
    invoice_to_dict,
    transaction_to_dict,
)

router = APIRouter(prefix="", tags=["payments"])
payment_service = PaymentService()
patient_service = PatientService()
auth_service = AuthService()

# @router.post("/invoices", response_model=InvoiceResponse, status_code=201)
# async def create_invoice(
#     data: InvoiceCreate,
#     hospital: Hospital = Depends(rbac.require_hospital_access),
# ):
#     patient = await patient_service.get_patient(hospital, data.patient_id)
#     count = await Invoice.filter(hospital=hospital).count()
#     invoice_number = f"INV-{hospital.id.hex[:8].upper()}-{count + 1:05d}"
#     invoice = await Invoice.create(
#         hospital=hospital,
#         patient=patient,
#         invoice_number=invoice_number,
#         description=data.description,
#         amount=data.amount,
#         due_date=data.due_date,
#     )
#     return invoice_to_dict(invoice)


@router.get("/invoices", response_model=InvoiceListResponse)
async def list_invoices(
    patient_id: UUID | None = Query(None),
    status: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    filters = {"hospital": hospital}
    if patient_id:
        filters["patient_id"] = patient_id
    if status:
        filters["status"] = status
    offset = (page - 1) * limit
    items = await Invoice.filter(**filters).order_by("-created_at").offset(offset).limit(limit)
    total = await Invoice.filter(**filters).count()
    return {"items": [invoice_to_dict(i) for i in items], "total": total, "page": page, "limit": limit}


@router.get("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    invoice_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    invoice = await Invoice.get_or_none(id=invoice_id, hospital=hospital)
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    return invoice_to_dict(invoice)


@router.patch("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def update_invoice(
    invoice_id: UUID,
    data: InvoiceUpdate,
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    invoice = await Invoice.get_or_none(id=invoice_id, hospital=hospital)
    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")
    update_data = data.model_dump(exclude_unset=True)
    if update_data:
        for field, value in update_data.items():
            setattr(invoice, field, value)
        await invoice.save(update_fields=list(update_data.keys()) + ["updated_at"])
    return invoice_to_dict(invoice)


@router.delete("/invoices/{invoice_id}", status_code=204)
async def cancel_invoice(
    invoice_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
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
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    filters = {"hospital": hospital}
    if status:
        filters["status"] = status
    offset = (page - 1) * limit
    items = await Transaction.filter(**filters).order_by("-created_at").offset(offset).limit(limit)
    total = await Transaction.filter(**filters).count()
    return {"items": [transaction_to_dict(t) for t in items], "total": total, "page": page, "limit": limit}


@router.get("/transactions/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    txn = await Transaction.get_or_none(id=transaction_id, hospital=hospital)
    if not txn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return transaction_to_dict(txn)


@router.post("/transactions/{transaction_id}/requery")
async def requery_transaction(
    transaction_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    txn = await Transaction.get_or_none(id=transaction_id, hospital=hospital)
    if not txn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    if not txn.nomba_session_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Transaction has no session ID to requery")
    data = await payment_service.requery_transaction(hospital, txn.nomba_session_id)
    return {"status": data.get("status"), "data": data}
