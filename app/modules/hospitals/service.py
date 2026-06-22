import logging
from uuid import UUID
from decimal import Decimal
from fastapi import HTTPException, status
from tortoise.exceptions import IntegrityError
from app.core.vault import VaultService
from app.modules.auth.models import User
from app.modules.hospitals.models import Hospital
from app.modules.hospitals.schemas import HospitalRegister, HospitalUpdate
from app.modules.payments.nomba import NombaAuthService
from app.modules.payments.service import PaymentService
from app.modules.payments.models import Transaction
from app.core.config import Settings

logger = logging.getLogger(__name__)

settings = Settings()
vault = VaultService()
nomba_auth = NombaAuthService()
payment_service = PaymentService()


class HospitalService:

    async def register(self, user: User, data: HospitalRegister) -> Hospital:
        if user.role != "hospital":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only hospital users can register a hospital profile")
        existing = await Hospital.filter(user=user).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already has a hospital profile")
        if await Hospital.filter(email=data.email).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already in use")
        hospital = await Hospital.create(
            user=user,
            name=data.name,
            email=data.email,
            phone=data.phone,
            address=data.address,
            rc_number=data.rc_number,
            nomba_account_id=data.nomba_account_id,
            nomba_onboarded=False,
        )
        vault.store_nomba_credentials(str(hospital.id), data.client_id, data.client_secret)
        hospital.nomba_onboarded = True
        await hospital.save(update_fields=["nomba_onboarded", "updated_at"])
        return hospital

    async def get_by_user(self, user: User) -> Hospital:
        hospital = await Hospital.get_or_none(user=user)
        if not hospital:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital profile not found")
        return hospital

    async def update(self, hospital: Hospital, data: HospitalUpdate) -> Hospital:
        update_data = data.model_dump(exclude_unset=True)
        if update_data:
            for field, value in update_data.items():
                setattr(hospital, field, value)
            await hospital.save(update_fields=list(update_data.keys()) + ["updated_at"])
        return hospital

    async def get_balance(self, hospital: Hospital) -> Decimal:
        return await payment_service.fetch_parent_balance(hospital)

    async def get_transactions(self, hospital: Hospital, page: int = 1, limit: int = 20) -> dict:
        offset = (page - 1) * limit
        items = await Transaction.filter(hospital=hospital).order_by("-created_at").offset(offset).limit(limit)
        total = await Transaction.filter(hospital=hospital).count()
        return {"items": items, "total": total, "page": page, "limit": limit}


hospital_service = HospitalService()
