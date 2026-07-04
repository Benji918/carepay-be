from typing import Union
import httpx
import logging
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import Optional
from app.core.retry import async_retry_with_backoff
from app.modules.payments.nomba import NombaAuthService
from app.modules.hospitals.models import Hospital
from app.modules.patients.models import AdmissionPatient, PatientType, WalkInPatient, VA_TYPE
from app.modules.payments.models import Transaction, TransactionStatus
from app.core.config import Settings

logger = logging.getLogger(__name__)

settings = Settings()
nomba_auth = NombaAuthService()
NOMBA_BASE_URL = settings.NOMBA_BASE_URL

WALK_IN_ACCOUNT_DAYS = 1


class PaymentService:
    """Client for interacting with Nomba payment APIs.

    Handles virtual account lifecycle (create, suspend, lookup) as well as
    transaction reconciliation actions (requery, fetch sub-account txns).
    """

    @async_retry_with_backoff(max_attempts=4, base_delay=1.0, exceptions=(httpx.HTTPError, httpx.TimeoutException))
    async def create_virtual_account(self, hospital: Hospital, patient: AdmissionPatient, amount: int | None = None) -> dict:
        """Create a Nomba virtual account linked to an admission patient."""
        access_token = await nomba_auth.get_access_token(hospital)
        account_ref = f"admission_{hospital.id}_{patient.id}"
        account_name = patient.full_name
        subAccountId = hospital.nomba_sub_account_id

        body = {
            "accountRef": account_ref,
            "accountName": account_name,
            "currency": "NGN",
            "expectedAmount": float(amount)
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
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
        patient.nomba_virtual_account_type = VA_TYPE.STATIC_VA
        patient.amount = float(amount)
        await patient.save()

        return data

    @async_retry_with_backoff(max_attempts=4, base_delay=1.0, exceptions=(httpx.HTTPError, httpx.TimeoutException))
    async def create_walk_in_virtual_account(self, hospital: Hospital, walk_in: WalkInPatient) -> dict:
        """Create a Nomba virtual account for a walk-in patient with 1-day expiry."""
        access_token = await nomba_auth.get_access_token(hospital)
        account_ref = f"walkin_{hospital.id}_{walk_in.id}"
        expiry = datetime.now(timezone.utc) + timedelta(days=WALK_IN_ACCOUNT_DAYS)
        subAccountId = hospital.nomba_sub_account_id

        body = {
            "accountRef": account_ref,
            "accountName": walk_in.patient_name,
            "currency": "NGN",
            "expectedAmount": float(walk_in.amount),
            "expiryDate": expiry.strftime("%Y-%m-%d")
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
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
        walk_in.nomba_virtual_account_type = VA_TYPE.DYNAMIC_VA
        walk_in.nomba_account_expires_at = expiry
        await walk_in.save()

        return data

    @async_retry_with_backoff(max_attempts=3, base_delay=1.0, exceptions=(httpx.HTTPError,))
    async def suspend_virtual_account(self, hospital: Hospital, patient: Union[AdmissionPatient, WalkInPatient]):
        """Suspend a patient's virtual account on Nomba."""
        access_token = await nomba_auth.get_access_token(hospital)
        async with httpx.AsyncClient(timeout=10.0) as client:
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
        """Look up a Nomba virtual account by its account number."""
        access_token = await nomba_auth.get_access_token(hospital)
        async with httpx.AsyncClient(timeout=10.0) as client:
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
        """Re-query a Nomba transaction by its session ID to confirm its status."""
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
    async def fetch_sub_account_balance(self, hospital: Hospital) -> Decimal:
        """Fetch the hospital's Nomba sub-account balance."""
        access_token = await nomba_auth.get_access_token(hospital)
        sub_account_id = hospital.nomba_sub_account_id
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{NOMBA_BASE_URL}/v1/accounts/{sub_account_id}/balance",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "accountId": hospital.nomba_account_id,
                },
            )
            response.raise_for_status()
            return Decimal(str(response.json()["data"]["amount"]))

    @async_retry_with_backoff(max_attempts=3, base_delay=1.0, exceptions=(httpx.HTTPError,))
    async def fetch_sub_account_transactions(
        self,
        hospital: Hospital,
        date_from: str,
        date_to: str,
        cursor: Optional[str] = None,
        limit: int = 100,
    ) -> dict:
        """Fetch a single page of transactions on a Nomba sub-account.

        Arguments:
            hospital: The hospital whose sub-account to query.
            date_from: ISO-8601 start datetime string (UTC).
            date_to: ISO-8601 end datetime string (UTC).
            cursor: Pagination cursor from a previous response (None = first page).
            limit: Page size (max 100).

        Returns:
            The parsed JSON response containing ``results`` and ``cursor``.
        """
        access_token = await nomba_auth.get_access_token(hospital)
        params = {
            "dateFrom": date_from,
            "dateTo": date_to,
            "limit": str(limit),
        }
        if cursor:
            params["cursor"] = cursor

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{NOMBA_BASE_URL}/v1/transactions/accounts/{hospital.nomba_sub_account_id}",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "accountId": hospital.nomba_account_id,
                },
                params=params,
            )
            response.raise_for_status()
            return response.json()["data"]

    async def fetch_all_sub_account_transactions(
        self,
        hospital: Hospital,
        date_from: str,
        date_to: str,
    ) -> list[dict]:
        """Fetch every page of transactions on a Nomba sub-account.

        Handles pagination internally by following the ``cursor`` returned by
        Nomba until there are no more pages.

        Returns:
            A flat list of all transaction dictionaries.
        """
        all_results: list[dict] = []
        cursor: Optional[str] = None

        while True:
            page = await self.fetch_sub_account_transactions(
                hospital, date_from, date_to, cursor=cursor,
            )
            all_results.extend(page.get("results", []))
            cursor = page.get("cursor")
            if not cursor:
                break

        logger.info(
            "Fetched %d transactions for hospital %s (%s – %s)",
            len(all_results), hospital.id, date_from, date_to,
        )
        return all_results


    @async_retry_with_backoff(max_attempts=3, base_delay=1.0, exceptions=(httpx.HTTPError,))
    async def fetch_parent_account_details(self, hospital: Hospital) -> dict:
        """Fetch the parent account details from Nomba."""
        access_token = await nomba_auth.get_access_token(hospital)
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{NOMBA_BASE_URL}/v1/accounts/parent",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "accountId": hospital.nomba_account_id,
                },
            )
            response.raise_for_status()
            return response.json()["data"]

    @async_retry_with_backoff(max_attempts=3, base_delay=1.0, exceptions=(httpx.HTTPError,))
    async def fetch_sub_account_details(self, hospital: Hospital) -> dict:
        """Fetch the sub-account details from Nomba."""
        access_token = await nomba_auth.get_access_token(hospital)
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{NOMBA_BASE_URL}/v1/accounts/sub-account-details",
                params={"accountId": hospital.nomba_sub_account_id},
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "accountId": hospital.nomba_account_id,
                },
            )
            response.raise_for_status()
            return response.json()["data"]


__all__ = ['PaymentService']
