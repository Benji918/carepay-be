from app.modules.auth.models import User
from fastapi.responses import FileResponse
from fastapi.responses import StreamingResponse
from fastapi import APIRouter, Depends, Query, HTTPException, status
from uuid import UUID
from app.modules.auth.service import AuthService, rbac
from app.modules.hospitals.models import Hospital
from app.modules.payments.models import Transaction
from app.modules.payments.service import PaymentService
from app.modules.payments.schemas import (
    TransactionResponse,
    TransactionListResponse,
    transaction_to_dict,
)
import io

router = APIRouter(prefix="", tags=["payments"])
payment_service = PaymentService()
auth_service = AuthService()


@router.get("/transactions", response_model=TransactionListResponse)
async def list_transactions(
    status_filter: str | None = Query(None, alias="status", description="Filter by transaction status"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(20, ge=1, le=100, description="Number of items per page"),
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    """List transactions for the current hospital, optionally filtered by status."""
    filters = {"hospital": hospital}
    if status_filter:
        filters["status"] = status_filter
    offset = (page - 1) * limit
    items = await Transaction.filter(**filters).order_by("-created_at").offset(offset).limit(limit)
    total = await Transaction.filter(**filters).count()
    return {"items": [transaction_to_dict(t) for t in items], "total": total, "page": page, "limit": limit}


@router.get("/transactions/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    """Get a single transaction by ID."""
    txn = await Transaction.get_or_none(id=transaction_id, hospital=hospital)
    if not txn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return transaction_to_dict(txn)


@router.post("/transactions/{transaction_id}/requery")
async def requery_transaction(
    transaction_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_access),
):
    """Re-query Nomba for the latest status of a transaction."""
    txn = await Transaction.get_or_none(id=transaction_id, hospital=hospital)
    if not txn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    if not txn.nomba_session_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Transaction has no session ID to requery")
    data = await payment_service.requery_transaction(hospital, txn.nomba_session_id)
    return {"status": data.get("status"), "data": data}

@router.get("/transactions/{transaction_id}/receipt", 
            response_class=FileResponse,
            responses={200: {"content": {"application/pdf": {}}}},
)
async def export_transaction_receipt(transaction_id: UUID, current_user: User = Depends(auth_service.get_current_user)):
    """
    Returns the payment receipt for a transaction as a downloadable PDF,
    styled like the CarePay receipt design.
    """
    transaction = await Transaction.filter(id=transaction_id).select_related("hospital", "patient").first()
    if transaction is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
 
    pdf_bytes = await payment_service.render_transaction_receipt_pdf(transaction)
 
    filename = f"receipt-{transaction.id}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
 
