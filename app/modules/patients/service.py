import logging
from uuid import UUID
from fastapi import HTTPException, status
from tortoise.transactions import in_transaction
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.hospitals.models import Hospital
from app.modules.patients.models import AdmissionPatient, WalkInPatient
from app.modules.patients.schemas import AdmissionPatientCreate, AdmissionPatientUpdate
from app.modules.payments.service import PaymentService
from app.modules.payments.models import Transaction

logger = logging.getLogger(__name__)

auth_service = AuthService()
payment_service = PaymentService()


class PatientService:
    """Business logic for managing admission patients."""

    async def create(self, user: User, data: AdmissionPatientCreate) -> dict:
        """Create an admission patient and provision a Nomba virtual account.

        If the patient already has a ``nomba_account_ref`` the existing virtual
        account is fetched from Nomba instead of creating a duplicate.

        Returns the patient profile together with the virtual account details
        the patient can use to make payment.
        """
        hospital = await user.hospital

        # -- Check whether a patient with these details already exists --------
        existing = await AdmissionPatient.get_or_none(
            hospital=hospital,
            full_name=data.full_name,
            phone=data.phone,
            his_number=data.his_number,
        )

        if existing:
            if existing.nomba_account_ref:
                # Patient already has a virtual account — fetch from Nomba
                # to get the latest details and prevent duplicate creation.
                try:
                    identifier = existing.nomba_account_ref
                    account = await payment_service.lookup_virtual_account(hospital, identifier)

                    existing.nomba_bank_account_number = account.get("bankAccountNumber")
                    existing.nomba_bank_account_name = account.get("bankAccountName")
                    existing.nomba_bank_name = account.get("bankName")
                    existing.nomba_account_holder_id = account.get("accountHolderId")
                    existing.nomba_account_status = "active"
                    # await existing.save(update_fields=[
                    #     "nomba_bank_account_number", "nomba_bank_account_name",
                    #     "nomba_bank_name", "nomba_account_holder_id",
                    #     "nomba_account_status", "updated_at",
                    # ])
                except Exception as e:
                    logger.error(
                        "Failed to fetch existing virtual account for patient %s: %s",
                        existing.id, e,
                    )
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"Failed to fetch existing virtual account: {e}",
                    )
            else:
                # Patient exists but the previous virtual account creation
                # must have failed — try again.
                try:
                    await payment_service.create_virtual_account(hospital, existing, amount=data.amount)
                except Exception as e:
                    logger.error(
                        "Virtual account creation failed for patient %s: %s",
                        existing.id, e,
                    )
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
                    "amount": data.amount,
                    "expires_at": None,
                },
            }

        # -- New patient — create both the patient record and the Nomba
        #    virtual account inside a single database transaction.
        async with in_transaction() as conn:
            patient = await AdmissionPatient.create(
                user=user,
                hospital=hospital,
                full_name=data.full_name,
                phone=data.phone,
                his_number=data.his_number,
                ward=data.ward,
                patient_type=data.patient_type,
                using_db=conn,
            )

            try:
                await payment_service.create_virtual_account(hospital, patient, amount=data.amount)
            except Exception as e:
                logger.error(
                    "Virtual account creation failed for patient %s: %s", patient.id, e,
                )
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Failed to create virtual account: {e}",
                )

        return {
            "patient": patient,
            "virtual_account": {
                "account_number": patient.nomba_bank_account_number,
                "account_name": patient.nomba_bank_account_name,
                "bank_name": patient.nomba_bank_name,
                "amount": data.amount,
                "expires_at": None,
            },
        }

    async def list_patients(self, hospital: Hospital, page: int = 1, limit: int = 20) -> dict:
        """List admission patients with pagination."""
        offset = (page - 1) * limit
        items = await AdmissionPatient.filter(hospital=hospital).order_by("-created_at").offset(offset).limit(limit)
        total = await AdmissionPatient.filter(hospital=hospital).count()
        return {"items": items, "total": total, "page": page, "limit": limit}

    async def get_patient(self, hospital: Hospital, patient_id: UUID) -> AdmissionPatient:
        """Get a single admission patient by ID, raising 404 if not found."""
        patient = await AdmissionPatient.get_or_none(id=patient_id, hospital=hospital)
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
        patient = await AdmissionPatient.get_or_none(id=patient_id, hospital=hospital)
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found")
        await patient.delete()

    async def suspend_patient(self, hospital: Hospital, patient: AdmissionPatient):
        """Suspend the patient's Nomba virtual account."""
        try:
            await payment_service.suspend_virtual_account(hospital, patient)
        except Exception as e:
            logger.error("Failed to suspend virtual account for patient %s: %s", patient.id, e)
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to suspend virtual account on Nomba")
        return patient

    async def get_transactions(self, patient: AdmissionPatient, page: int = 1, limit: int = 20) -> dict:
        """List transactions for a patient with pagination."""
        offset = (page - 1) * limit
        items = await Transaction.filter(patient=patient).order_by("-created_at").offset(offset).limit(limit)
        total = await Transaction.filter(patient=patient).count()
        return {"items": items, "total": total, "page": page, "limit": limit}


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
                full_name=data.full_name,
                phone=data.phone,
                patient_location=data.patient_location,
                amount=data.amount,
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

    async def delete(self, hospital: Hospital, walk_in_id: UUID):
        """Delete a walk-in patient record."""
        walk_in = await WalkInPatient.get_or_none(id=walk_in_id, hospital=hospital)
        if not walk_in:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Walk-in patient not found")
        await walk_in.delete()


__all__ = ['PatientService', 'WalkInPatientService']
