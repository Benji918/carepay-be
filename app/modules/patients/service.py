import logging
from uuid import UUID
from fastapi import HTTPException, status
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.hospitals.models import Hospital
from app.modules.patients.models import AdmissionPatient, WalkInPatient
from app.modules.patients.schemas import AdmissionPatientCreate, AdmissionPatientUpdate
from app.modules.payments.service import PaymentService
from app.modules.payments.models import Invoice, Transaction

logger = logging.getLogger(__name__)

auth_service = AuthService()
payment_service = PaymentService()


class PatientService:

    async def create(self, hospital: Hospital, data: AdmissionPatientCreate) -> dict:
        password_hash = auth_service.hash_password(data.password)
        user = await User.create(
            email=data.email,
            password_hash=password_hash,
            role="patient",
        )
        patient = await AdmissionPatient.create(
            user=user,
            hospital=hospital,
            full_name=data.full_name,
            phone=data.phone,
            his_number=data.his_number,
            ward=data.ward,
            patient_type=data.patient_type,
        )
        try:
            await payment_service.create_virtual_account(hospital, patient, amount=data.amount)
        except Exception as e:
            logger.error("Virtual account creation failed for patient %s: %s", patient.id, e)
            patient.nomba_account_status = "failed"
            await patient.save(update_fields=["nomba_account_status"])

        count = await Invoice.filter(hospital=hospital).count()
        invoice_number = f"INV-{hospital.id.hex[:8].upper()}-{count + 1:05d}"
        invoice = await Invoice.create(
            hospital=hospital,
            patient=patient,
            invoice_number=invoice_number,
            description=f"{patient.patient_type.value} - {patient.full_name} - {patient.ward.value}",
            amount=data.amount,
        )

        return {
            "patient": patient,
            "invoice": {
                "id": invoice.id,
                "invoice_number": invoice.invoice_number,
                "amount": str(invoice.amount),
                "status": invoice.status.value if hasattr(invoice.status, "value") else invoice.status,
                "description": invoice.description,
                "due_date": invoice.due_date,
                "virtual_account_number": patient.nomba_bank_account_number,
                "virtual_account_name": patient.nomba_bank_account_name,
                "bank_name": patient.nomba_bank_name,
            },
        }

    async def list_patients(self, hospital: Hospital, page: int = 1, limit: int = 20) -> dict:
        offset = (page - 1) * limit
        items = await AdmissionPatient.filter(hospital=hospital).order_by("-created_at").offset(offset).limit(limit)
        total = await AdmissionPatient.filter(hospital=hospital).count()
        return {"items": items, "total": total, "page": page, "limit": limit}

    async def get_patient(self, hospital: Hospital, patient_id: UUID) -> AdmissionPatient:
        patient = await AdmissionPatient.get_or_none(id=patient_id, hospital=hospital)
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        return patient

    async def update_patient(self, patient: AdmissionPatient, data: AdmissionPatientUpdate) -> AdmissionPatient:
        update_data = data.model_dump(exclude_unset=True)
        if update_data:
            for field, value in update_data.items():
                setattr(patient, field, value)
            await patient.save(update_fields=list(update_data.keys()) + ["updated_at"])
        return patient

    async def delete_patient(self, hospital: Hospital, patient_id: UUID):
        patient = await AdmissionPatient.get_or_none(id=patient_id, hospital=hospital)
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        await patient.delete()

    async def suspend_patient(self, hospital: Hospital, patient: AdmissionPatient):
        try:
            await payment_service.suspend_virtual_account(hospital, patient)
        except Exception as e:
            logger.error("Failed to suspend virtual account for patient %s: %s", patient.id, e)
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to suspend virtual account on Nomba")
        return patient

    async def get_transactions(self, patient: AdmissionPatient, page: int = 1, limit: int = 20) -> dict:
        offset = (page - 1) * limit
        items = await Transaction.filter(patient=patient).order_by("-created_at").offset(offset).limit(limit)
        total = await Transaction.filter(patient=patient).count()
        return {"items": items, "total": total, "page": page, "limit": limit}

    async def get_invoices(self, patient: AdmissionPatient, page: int = 1, limit: int = 20) -> dict:
        offset = (page - 1) * limit
        items = await Invoice.filter(patient=patient).order_by("-created_at").offset(offset).limit(limit)
        total = await Invoice.filter(patient=patient).count()
        return {"items": items, "total": total, "page": page, "limit": limit}


class WalkInPatientService:

    async def create(self, hospital: Hospital, data) -> WalkInPatient:
        walk_in = await WalkInPatient.create(
            hospital=hospital,
            full_name=data.full_name,
            phone=data.phone,
            patient_location=data.patient_location,
            amount=data.amount,
            payer_name=data.payer_name,
        )
        try:
            await payment_service.create_walk_in_virtual_account(hospital, walk_in)
        except Exception as e:
            logger.error("Virtual account creation failed for walk-in %s: %s", walk_in.id, e)
            walk_in.nomba_account_status = "failed"
            await walk_in.save(update_fields=["nomba_account_status"])
        return walk_in

    async def list(self, hospital: Hospital, page: int = 1, limit: int = 20) -> dict:
        offset = (page - 1) * limit
        items = await WalkInPatient.filter(hospital=hospital).order_by("-created_at").offset(offset).limit(limit)
        total = await WalkInPatient.filter(hospital=hospital).count()
        return {"items": items, "total": total, "page": page, "limit": limit}

    async def get(self, hospital: Hospital, walk_in_id: UUID) -> WalkInPatient:
        walk_in = await WalkInPatient.get_or_none(id=walk_in_id, hospital=hospital)
        if not walk_in:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Walk-in patient not found")
        return walk_in

    async def delete(self, hospital: Hospital, walk_in_id: UUID):
        walk_in = await WalkInPatient.get_or_none(id=walk_in_id, hospital=hospital)
        if not walk_in:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Walk-in patient not found")
        await walk_in.delete()


__all__ = ['PatientService', 'WalkInPatientService']
