from app.modules.team_members.models import TeamMemberStatus
import logging
import secrets
import string
import randomname
from uuid import UUID
from decimal import Decimal
from fastapi import HTTPException, status
from tortoise.exceptions import IntegrityError
from tortoise.transactions import in_transaction
from app.core.vault import VaultService
from app.modules.auth.models import User
from app.modules.team_members.models import TeamRole, TeamMember
from app.modules.hospitals.models import Hospital, Doctor
from app.modules.hospitals.schemas import HospitalRegister, HospitalUpdate, NombaSetup
from app.modules.payments.nomba import NombaAuthService
from app.modules.payments.service import PaymentService
from app.modules.payments.models import Transaction
from app.core.config import Settings
from .tasks import send_welcome_email_task
from app.modules.auth.models import UserRole
logger = logging.getLogger(__name__)

settings = Settings()
vault = VaultService()
nomba_auth = NombaAuthService()
payment_service = PaymentService()


class HospitalService:

    async def register(self, data: HospitalRegister) -> Hospital:
        from app.modules.auth.service import AuthService

        if await Hospital.filter(name=data.hospital_name.lower()).exists():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Hospital name already registered")

        if await User.filter(email=data.email).exists():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

        password_hash = AuthService.hash_password(data.password)

        async with in_transaction() as conn:
            try:
                user = await User.create(
                    name=data.admin_name,
                    email=data.email,
                    password_hash=password_hash,
                    phone_number=data.phone,
                    role=UserRole.ADMIN,
                    using_db=conn,
                )
            except IntegrityError:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A user with this email or phone number already exists",
                )

            hospital = await Hospital.create(
                user=user,
                name=data.hospital_name,
                email=data.email,
                phone=data.phone,
                is_verified=True,
                address=data.address or "",
                hospital_type=data.hospital_type,
                state=data.state,
                record_management=data.record_management,
                nomba_onboarded=False,
                using_db=conn,
            )

            try:
                await TeamMember.create(
                    user=user,
                    hospital=hospital,
                    email=data.email,
                    role=TeamRole.ADMIN,
                    status=TeamMemberStatus.ACCEPTED,
                    password_set=True,
                    using_db=conn,
                )
            except IntegrityError:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This hospital already has an admin with this user",
                )

            suffix = randomname.get_name()
            await Doctor.create(
                hospital=hospital,
                name=f"Dr.{suffix}",
                email=f"doctor.{suffix}@carepay.ng",
                phone=f"+23480{secrets.randbelow(90000000) + 10000000}",
                is_verified=True,
                using_db=conn,
            )

        dashboard_url = f"{settings.FRONTEND_URL}/dashboard"
        send_welcome_email_task.delay(data.admin_name, data.hospital_name, data.email, dashboard_url, "Administrator")

        return hospital

    async def setup_nomba(self, hospital: Hospital, data: NombaSetup) -> Hospital:
        from app.modules.payments.nomba import NombaAuthService

        valid = await nomba_auth.verify_credentials(
            client_id=data.client_id,
            client_secret=data.client_secret,
            nomba_account_id=data.nomba_account_id,
            nomba_sub_account_id=data.nomba_sub_account_id
        )

        if not valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Nomba credentials could not be verified!",
            )

        vault.store_nomba_credentials(str(hospital.id), data.client_id, data.client_secret)
        hospital.nomba_account_id = data.nomba_account_id
        hospital.nomba_sub_account_id = data.nomba_sub_account_id
        hospital.nomba_onboarded = True
        hospital.is_verified = True
        await hospital.save(update_fields=["nomba_account_id", "nomba_sub_account_id", "nomba_onboarded", "updated_at"])
        return hospital

    async def get_by_user(self, user: User) -> Hospital:
        hospital = await Hospital.get_or_none(user=user)
        if not hospital:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital profile not found")
        return hospital

    async def get_with_details(self, user: User) -> dict:
        hospital = await Hospital.get_or_none(user=user)
        if not hospital:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital profile not found")
        try:
            bank_details = await self.get_bank_details(hospital)
        except Exception:
            bank_details = None
        return {"hospital": hospital, "bank_details": bank_details}

    async def update(self, hospital: Hospital, data: HospitalUpdate) -> Hospital:
        update_data = data.model_dump(exclude_unset=True)
        if update_data:
            for field, value in update_data.items():
                setattr(hospital, field, value)
            await hospital.save(update_fields=list(update_data.keys()) + ["updated_at"])
        return hospital

    async def get_balance(self, hospital: Hospital) -> Decimal:
        return await payment_service.fetch_sub_account_balance(hospital)

    async def get_transactions(self, hospital: Hospital, page: int = 1, limit: int = 20) -> dict:
        offset = (page - 1) * limit
        items = await Transaction.filter(hospital=hospital).order_by("-created_at").offset(offset).limit(limit).only(
            "id", "amount", "currency", "status", "narration", "sender_account_name", "sender_bank_name", "patient_name", "patient_phone", "patient_type", "created_at"
        )
        total = await Transaction.filter(hospital=hospital).count()
        return {"items": items, "total": total, "page": page, "limit": limit}

    async def get_doctors(self, hospital: Hospital) -> list[Doctor]:
        return await Doctor.filter(hospital=hospital).order_by("-created_at")

    async def get_bank_details(self, hospital: Hospital) -> dict:
        parent = await payment_service.fetch_parent_account_details(hospital)
        sub = await payment_service.fetch_sub_account_details(hospital)
        return {
            "parent": {
                "account_id": parent.get("accountId"),
                "account_name": parent.get("accountName"),
                "banks" : [
                    {
                        "bank_name": bank["bankName"],
                        "bank_account_number": bank["bankAccountNumber"],
                        "bank_account_name": bank["bankAccountName"],
                    }
                    for bank in parent["banks"]
                ],
            },
            "sub_account": {
                "account_id": sub.get("accountId"),
                "account_name": sub.get("accountName"),
                "banks" : [
                    {
                        "bank_name": bank["bankName"],
                        "bank_account_number": bank["bankAccountNumber"],
                        "bank_account_name": bank["bankAccountName"],
                    }
                    for bank in sub["banks"]
                ],
            },
        }


hospital_service = HospitalService()
