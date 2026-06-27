import httpx
import logging
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from app.core.retry import async_retry_with_backoff
from app.modules.payments.nomba import NombaAuthService
from app.modules.hospitals.models import Hospital
from app.modules.patients.models import AdmissionPatient, PatientType, WalkInPatient
from app.modules.payments.models import Invoice, Transaction, TransactionStatus
from app.core.config import Settings

logger = logging.getLogger(__name__)

settings = Settings()
nomba_auth = NombaAuthService()
NOMBA_BASE_URL = settings.NOMBA_BASE_URL

WALK_IN_ACCOUNT_DAYS = 1


class PaymentService:

    @async_retry_with_backoff(max_attempts=4, base_delay=1.0, exceptions=(httpx.HTTPError, httpx.TimeoutException))
    async def create_virtual_account(self, hospital: Hospital, patient: AdmissionPatient, amount: int | None = None) -> dict:
        access_token = await nomba_auth.get_access_token(hospital)
        account_ref = f"admission_{hospital.id}_{patient.id}"
        account_name = f"{patient.first_name} {patient.last_name}"
        subAccountId = hospital.nomba_sub_account_id

        body = {
            "accountRef": account_ref,
            "accountName": account_name,
            "currency": "NGN",
            "expectedAmount": amount
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{NOMBA_BASE_URL}/v1/accounts/virtual/{subAccountId}",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "accountId": hospital.nomba_account_id,
                    "Content-Type": "application/json",
                },
                json=body,
            )
            response.raise_for_status()
            data = response.json()["data"]

        patient.nomba_account_ref = data["accountRef"]
        patient.nomba_bank_account_number = data["bankAccountNumber"]
        patient.nomba_bank_account_name = data["bankAccountName"]
        patient.nomba_bank_name = data["bankName"]
        patient.nomba_account_holder_id = data["accountHolderId"]
        patient.nomba_account_status = "active"
        await patient.save()

        return data

    @async_retry_with_backoff(max_attempts=4, base_delay=1.0, exceptions=(httpx.HTTPError, httpx.TimeoutException))
    async def create_walk_in_virtual_account(self, hospital: Hospital, walk_in: WalkInPatient) -> dict:
        access_token = await nomba_auth.get_access_token(hospital)
        account_ref = f"walkin_{hospital.id}_{walk_in.id}"
        expiry = datetime.now(timezone.utc) + timedelta(days=WALK_IN_ACCOUNT_DAYS)
        subAccountId = hospital.nomba_sub_account_id

        body = {
            "accountRef": account_ref,
            "accountName": walk_in.full_name,
            "currency": "NGN",
            "expectedAmount": float(walk_in.amount),
            "expiryDate": expiry.strftime("%Y-%m-%d")
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{NOMBA_BASE_URL}/v1/accounts/virtual/{subAccountId}",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "accountId": hospital.nomba_account_id,
                    "Content-Type": "application/json",
                },
                json=body,
            )
            response.raise_for_status()
            data = response.json()["data"]

        walk_in.nomba_account_ref = data["accountRef"]
        walk_in.nomba_bank_account_number = data["bankAccountNumber"]
        walk_in.nomba_bank_account_name = data["bankAccountName"]
        walk_in.nomba_bank_name = data["bankName"]
        walk_in.nomba_account_holder_id = data["accountHolderId"]
        walk_in.nomba_account_status = "active"
        await walk_in.save()

        return data

    @async_retry_with_backoff(max_attempts=3, base_delay=1.0, exceptions=(httpx.HTTPError,))
    async def suspend_virtual_account(self, hospital: Hospital, patient: AdmissionPatient):
        access_token = await nomba_auth.get_access_token(hospital)
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.put(
                f"{NOMBA_BASE_URL}/v1/accounts/suspend/{patient.nomba_account_holder_id}",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "accountId": hospital.nomba_account_id,
                },
            )
            response.raise_for_status()

        patient.nomba_account_status = "suspended"
        await patient.save(update_fields=["nomba_account_status", "updated_at"])

    @async_retry_with_backoff(max_attempts=3, base_delay=1.0, exceptions=(httpx.HTTPError,))
    async def lookup_virtual_account(self, hospital: Hospital, virtual_acct_number: str) -> dict:
        access_token = await nomba_auth.get_access_token(hospital)
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{NOMBA_BASE_URL}/v1/accounts/virtual/{virtual_acct_number}",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "accountId": hospital.nomba_account_id,
                },
            )
            response.raise_for_status()
            return response.json()["data"]

    @async_retry_with_backoff(max_attempts=3, base_delay=1.0, exceptions=(httpx.HTTPError,))
    async def requery_transaction(self, hospital: Hospital, session_id: str) -> dict:
        access_token = await nomba_auth.get_access_token(hospital)
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{NOMBA_BASE_URL}/v1/requery/{session_id}",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "accountId": hospital.nomba_account_id,
                },
            )
            response.raise_for_status()
            return response.json()["data"]

    @async_retry_with_backoff(max_attempts=3, base_delay=2.0, exceptions=(httpx.HTTPError,))
    async def fetch_parent_balance(self, hospital: Hospital) -> Decimal:
        access_token = await nomba_auth.get_access_token(hospital)
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{NOMBA_BASE_URL}/v1/accounts/balance",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "accountId": hospital.nomba_account_id,
                },
            )
            response.raise_for_status()
            return Decimal(str(response.json()["data"]["amount"]))


__all__ = ['PaymentService']
