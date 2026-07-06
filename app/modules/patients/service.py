from __future__ import annotations
import json
from decimal import Decimal
import logging
from uuid import UUID
from fastapi import HTTPException, status
from tortoise.transactions import in_transaction
from tortoise.functions import Sum
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.hospitals.models import Hospital, Doctor
from app.modules.patients.models import AdmissionPatient, WalkInPatient
from app.modules.patients.schemas import AdmissionPatientCreate, AdmissionPatientUpdate
from app.modules.payments.service import PaymentService
from app.modules.payments.models import Transaction
from app.core.redis import get_redis

logger = logging.getLogger(__name__)

CACHE_TTL = 300  # 5 minutes


def _serialize_txn(t):
    return {
        "id": t.id,
        "amount": t.amount,
        "currency": t.currency,
        "status": t.status.value if hasattr(t.status, "value") else t.status,
        "narration": t.narration,
        "sender_bank_name": t.sender_bank_name,
        "created_at": t.created_at.isoformat(),
    }


def _cache_key(prefix: str, patient_id: UUID, page: int, limit: int) -> str:
    return f"txn_history:{prefix}:{patient_id}:{page}:{limit}"


auth_service = AuthService()
payment_service = PaymentService()


class PatientService:
    """Business logic for managing admission patients."""

    async def create(self, user: User, hospital: Hospital, data: AdmissionPatientCreate) -> dict:
        """Create an admission patient and provision a Nomba virtual account."""
        existing = await AdmissionPatient.get_or_none(
            hospital=hospital,
            full_name=data.full_name,
            phone=data.phone,
            his_number=data.his_number,
        ).select_related("doctor")

        if existing:
            if existing.nomba_account_ref:
                try:
                    account = await payment_service.lookup_virtual_account(hospital, existing.nomba_account_ref)
                    existing.nomba_bank_account_number = account.get("bankAccountNumber")
                    existing.nomba_bank_account_name = account.get("bankAccountName")
                    existing.nomba_bank_name = account.get("bankName")
                    existing.nomba_account_holder_id = account.get("accountHolderId")
                    existing.nomba_account_status = "active"
                    existing.amount = account.get("amount")
                except Exception as e:
                    logger.error("Failed to fetch existing virtual account for patient %s: %s", existing.id, e)
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"Failed to fetch existing virtual account: {e}",
                    )
            else:
                try:
                    await payment_service.create_virtual_account(hospital, existing, amount=data.amount)
                except Exception as e:
                    logger.error("Virtual account creation failed for patient %s: %s", existing.id, e)
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"Failed to create virtual account: {e}",
                    )

            return {
                "patient": existing,
                "virtual_account": {
                    "account_number": existing.nomba_bank_account_number,
                    "account_name": existing.nomba_bank_account_name,
                    "bank_name": existing.nomba_bank_name,
                    "amount": existing.amount,
                    "expires_at": None,
                    "virtual_account_type": existing.nomba_virtual_account_type,
                },
            }

        doctor = None
        if data.doctor_id:
            doctor = await Doctor.get_or_none(id=data.doctor_id, hospital=hospital)

        async with in_transaction() as conn:
            patient = await AdmissionPatient.create(
                user=user,
                hospital=hospital,
                doctor=doctor,
                full_name=data.full_name,
                phone=data.phone,
                his_number=data.his_number,
                ward=data.ward,
                patient_type=data.patient_type,
                using_db=conn,
            )

            try:
                account = await payment_service.create_virtual_account(hospital, patient, amount=data.amount)
            except Exception as e:
                logger.error("Virtual account creation failed for patient %s: %s", patient.id, e)
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Failed to create virtual account: {e}",
                )

        return {
            "patient": patient,
            "virtual_account": {
                "account_number": account.get("bankAccountNumber"),
                "account_name": account.get("bankAccountName"),
                "bank_name": account.get("bankName"),
                "amount": patient.amount,
                "expires_at": None,
                "virtual_account_type": patient.nomba_virtual_account_type,
            },
        }

    async def list_patients(self, hospital: Hospital, page: int = 1, limit: int = 20) -> dict:
        """List admission patients with pagination."""
        offset = (page - 1) * limit
        items = await AdmissionPatient.filter(hospital=hospital).order_by("-created_at").offset(offset).limit(limit).select_related("doctor")
        total = await AdmissionPatient.filter(hospital=hospital).count()
        return {"items": items, "total": total, "page": page, "limit": limit}

    async def get_patient(self, hospital: Hospital, patient_id: UUID) -> AdmissionPatient:
        """Get a single admission patient by ID, raising 404 if not found."""
        patient = await AdmissionPatient.get_or_none(id=patient_id, hospital=hospital).select_related("doctor")
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        return patient

    async def update_patient(self, patient: AdmissionPatient, data: AdmissionPatientUpdate) -> AdmissionPatient:
        """Update a patient's mutable fields."""
        update_data = data.model_dump(exclude_unset=True)
        if update_data:
            for field, value in update_data.items():
                setattr(patient, field, value)
            await patient.save(update_fields=list(update_data.keys()) + ["updated_at"])
        return patient

    async def delete_patient(self, hospital: Hospital, patient_id: UUID):
        """Delete an admission patient record."""
        patient = await AdmissionPatient.get_or_none(id=patient_id, hospital=hospital).only("id")
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        await patient.delete()

    async def suspend_patient(self, hospital: Hospital, patient: AdmissionPatient):
        """Suspend the patient's Nomba virtual account."""
        if patient.nomba_account_status != "active":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Virtual account is already suspended")
        try:
            await payment_service.suspend_virtual_account(hospital, patient)
        except Exception as e:
            logger.error("Failed to suspend virtual account for patient %s: %s", patient.id, e)
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to suspend virtual account on Nomba")
        return patient

    async def get_transactions(self, patient: AdmissionPatient, page: int = 1, limit: int = 20) -> dict:
        """List transactions for a patient with pagination and financial summary."""
        # redis = await get_redis()
        # key = _cache_key("admission", patient.id, page, limit)
        # cached = await redis.get(key)
        # if cached:
        #     data = json.loads(cached)
        #     data["patient"] = patient
        #     return data

        offset = (page - 1) * limit
        items = await Transaction.filter(patient=patient).order_by("-created_at").offset(offset).limit(limit)
        total = await Transaction.filter(patient=patient).count()

        total_paid = await Transaction.filter(patient=patient, status="success").annotate(total=Sum("amount")).values('total')
        total_paid = total_paid[0]["total"].quantize(Decimal("0.01")) if total_paid and total_paid[0]["total"] is not None else Decimal("0.00")
        pending_count = await Transaction.filter(patient=patient, status="pending").count()
        payments_made = await Transaction.filter(patient=patient, status="success").count()
        amount_owing = (patient.amount or 0) - total_paid

        result = {
            "patient": patient,
            "summary": {
                "total_paid": f"{total_paid:.2f}",
                "balance_owing": f"{max(amount_owing, 0):.2f}",
                "pending_transactions": pending_count,
                "payments_made": payments_made,
            },
            "transactions": [_serialize_txn(t) for t in items],
            "total": total,
            "page": page,
            "limit": limit,
        }

        # cache_data = {k: v for k, v in result.items() if k != "patient"}
        # await redis.setex(key, CACHE_TTL, json.dumps(cache_data, default=str))
        return result

    async def get_admission_export(self, patient: AdmissionPatient) -> list[dict]:
        """Return all transactions for an admission patient as a flat list of dicts (for Excel export)."""
        transactions = await Transaction.filter(patient=patient).order_by("-created_at")
        return [
            {
                "date": t.created_at,
                "amount": str(t.amount),
                "currency": t.currency,
                "sender_bank": t.sender_bank_name or "",
                "narration": t.narration or "",
                "status": t.status.value if hasattr(t.status, "value") else t.status,
            }
            for t in transactions
        ]


class WalkInPatientService:
    """Business logic for managing walk-in patients."""

    async def create(self, user: User, hospital: Hospital, data) -> dict:
        """Create a walk-in patient and provision a Nomba virtual account.

        Returns the patient profile together with the virtual account details
        the patient can use to make payment.
        """
        async with in_transaction() as conn:
            walk_in = await WalkInPatient.create(
                user=user,
                hospital=hospital,
                patient_name=data.patient_name,
                patient_location=data.patient_location,
                amount=data.amount,
                his_number=data.his_number,
                payer_name=data.payer_name,
                using_db=conn,
            )

            try:
                await payment_service.create_walk_in_virtual_account(hospital, walk_in)
            except Exception as e:
                logger.error(
                    "Virtual account creation failed for walk-in %s: %s", walk_in.id, e,
                )
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Failed to create virtual account: {e}",
                )

        return {
            "patient": walk_in,
            "virtual_account": {
                "account_number": walk_in.nomba_bank_account_number,
                "account_name": walk_in.nomba_bank_account_name,
                "bank_name": walk_in.nomba_bank_name,
                "amount": walk_in.amount,
                "expires_at": walk_in.nomba_account_expires_at,
                "virtual_account_type": walk_in.nomba_virtual_account_type,
            },
        }

    async def list(self, hospital: Hospital, page: int = 1, limit: int = 20) -> dict:
        """List walk-in patients with pagination."""
        offset = (page - 1) * limit
        items = await WalkInPatient.filter(hospital=hospital).order_by("-created_at").offset(offset).limit(limit)
        total = await WalkInPatient.filter(hospital=hospital).count()
        return {"items": items, "total": total, "page": page, "limit": limit}

    async def get(self, hospital: Hospital, walk_in_id: UUID) -> WalkInPatient:
        """Get a single walk-in patient by ID, raising 404 if not found."""
        walk_in = await WalkInPatient.get_or_none(id=walk_in_id, hospital=hospital)
        if not walk_in:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Walk-in patient not found")
        return walk_in
    
    async def suspend_walkin(self, hospital: Hospital, walk_in: WalkInPatient):
        """Suspend the walk-in patient's Nomba virtual account."""
        if walk_in.nomba_account_status != "active":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Virtual account is already suspended")
        try:
            await payment_service.suspend_virtual_account(hospital, walk_in)
        except Exception as e:
            logger.error("Failed to suspend virtual account for walk-in %s: %s", walk_in.id, e)
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to suspend virtual account on Nomba")
        return walk_in

    async def delete(self, hospital: Hospital, walk_in_id: UUID):
        """Delete a walk-in patient record."""
        walk_in = await WalkInPatient.get_or_none(id=walk_in_id, hospital=hospital).only("id")
        if not walk_in:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Walk-in patient not found")
        await walk_in.delete()

    async def get_transactions(self, walk_in: WalkInPatient, page: int = 1, limit: int = 20) -> dict:
        """List transactions for a walk-in patient with pagination and financial summary.

        Walk-in transactions are linked via ``nomba_account_ref`` rather than a FK.
        """
        # redis = await get_redis()
        # key = _cache_key("walkin", walk_in.id, page, limit)
        # cached = await redis.get(key)
        # if cached:
        #     data = json.loads(cached)
        #     data["patient"] = walk_in
        #     return data

        offset = (page - 1) * limit
        qs = Transaction.filter(
            nomba_account_ref=walk_in.nomba_account_ref,
            patient_type="walk_in",
        )
        items = await qs.order_by("-created_at").offset(offset).limit(limit)
        total = await qs.count()

        total_paid = await qs.filter(status="success").annotate(total=Sum("amount")).values("total")
        total_paid = total_paid[0]["total"].quantize(Decimal("0.01")) if total_paid and total_paid[0]["total"] is not None else Decimal("0.00")
        pending_count = await qs.filter(status="pending").count()
        payments_made = await qs.filter(status="success").count()
        amount_owing = (walk_in.amount or 0) - total_paid

        result = {
            "patient": walk_in,
            "summary": {
                "total_paid": f"{total_paid:.2f}",
                "balance_owing": f"{max(amount_owing, 0):.2f}",
                "pending_transactions": pending_count,
                "payments_made": payments_made,
            },
            "transactions": [_serialize_txn(t) for t in items],
            "total": total,
            "page": page,
            "limit": limit,
        }

        # cache_data = {k: v for k, v in result.items() if k != "patient"}
        # await redis.setex(key, CACHE_TTL, json.dumps(cache_data, default=str))
        return result

    async def get_transactions_export(self, walk_in: WalkInPatient) -> list[dict]:
        """Return all transactions for a walk-in patient as a flat list of dicts (for Excel export)."""
        transactions = await Transaction.filter(
            nomba_account_ref=walk_in.nomba_account_ref,
            patient_type="walk_in",
        ).order_by("-created_at")
        return [
            {
                "date": t.created_at,
                "amount": str(t.amount),
                "currency": t.currency,
                "sender_bank": t.sender_bank_name or "",
                "narration": t.narration or "",
                "status": t.status.value if hasattr(t.status, "value") else t.status,
            }
            for t in transactions
        ]


__all__ = ['PatientService', 'WalkInPatientService']
