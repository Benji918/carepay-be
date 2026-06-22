import logging
from uuid import UUID
from fastapi import HTTPException, status
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.hospitals.models import Hospital
from app.modules.patients.models import Patient
from app.modules.patients.schemas import PatientCreate, PatientUpdate
from app.modules.payments.service import PaymentService
from app.modules.payments.models import Invoice, Transaction

logger = logging.getLogger(__name__)

auth_service = AuthService()
payment_service = PaymentService()


class PatientService:

    async def create(self, hospital: Hospital, data: PatientCreate) -> dict:
        password_hash = auth_service.hash_password(data.password)
        user = await User.create(
            email=data.email,
            password_hash=password_hash,
            role="patient",
        )
        patient = await Patient.create(
            user=user,
            hospital=hospital,
            first_name=data.first_name,
            last_name=data.last_name,
            phone=data.phone,
            date_of_birth=data.date_of_birth,
            address=data.address,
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
            description=f"{patient.patient_type.value} - {patient.first_name} {patient.last_name} - {patient.ward.value}",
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
        items = await Patient.filter(hospital=hospital).order_by("-created_at").offset(offset).limit(limit)
        total = await Patient.filter(hospital=hospital).count()
        return {"items": items, "total": total, "page": page, "limit": limit}

    async def get_patient(self, hospital: Hospital, patient_id: UUID) -> Patient:
        patient = await Patient.get_or_none(id=patient_id, hospital=hospital)
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        return patient

    async def update_patient(self, patient: Patient, data: PatientUpdate) -> Patient:
        update_data = data.model_dump(exclude_unset=True)
        if update_data:
            for field, value in update_data.items():
                setattr(patient, field, value)
            await patient.save(update_fields=list(update_data.keys()) + ["updated_at"])
        return patient

    async def delete_patient(self, hospital: Hospital, patient_id: UUID):
        patient = await Patient.get_or_none(id=patient_id, hospital=hospital)
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        await patient.delete()

    async def suspend_patient(self, hospital: Hospital, patient: Patient):
        try:
            await payment_service.suspend_virtual_account(hospital, patient)
        except Exception as e:
            logger.error("Failed to suspend virtual account for patient %s: %s", patient.id, e)
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to suspend virtual account on Nomba")
        return patient

    async def get_transactions(self, patient: Patient, page: int = 1, limit: int = 20) -> dict:
        offset = (page - 1) * limit
        items = await Transaction.filter(patient=patient).order_by("-created_at").offset(offset).limit(limit)
        total = await Transaction.filter(patient=patient).count()
        return {"items": items, "total": total, "page": page, "limit": limit}

    async def get_invoices(self, patient: Patient, page: int = 1, limit: int = 20) -> dict:
        offset = (page - 1) * limit
        items = await Invoice.filter(patient=patient).order_by("-created_at").offset(offset).limit(limit)
        total = await Invoice.filter(patient=patient).count()
        return {"items": items, "total": total, "page": page, "limit": limit}


__all__ = ['PatientService']
