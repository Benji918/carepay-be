import base64
import hmac
import hashlib
import json
import io
import qrcode
from typing import Union, Optional
import httpx
import logging
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from app.core.retry import async_retry_with_backoff
from app.modules.payments.nomba import NombaAuthService
from app.modules.hospitals.models import Hospital
from app.modules.patients.models import AdmissionPatient, PatientType, WalkInPatient, VA_TYPE
from app.modules.payments.models import Transaction, TransactionStatus
from app.core.config import Settings
from jinja2 import Environment, FileSystemLoader, select_autoescape
from num2words import num2words
from weasyprint import HTML
from fastapi import HTTPException, status

logger = logging.getLogger(__name__)

settings = Settings()
nomba_auth = NombaAuthService()
NOMBA_BASE_URL = settings.NOMBA_BASE_URL

WALK_IN_ACCOUNT_DAYS = 1

TEMPLATES_DIR = "app/templates"
 
_env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    autoescape=select_autoescape(["html"]),
)
 
# Map internal transaction status -> what shows on the receipt.
_STATUS_DISPLAY = {
    TransactionStatus.SUCCESS: ("CONFIRMED", "confirmed"),
    TransactionStatus.RECONCILED: ("CONFIRMED", "confirmed"),
    TransactionStatus.PENDING: ("PENDING", "pending"),
    TransactionStatus.FAILED: ("FAILED", "failed"),
    TransactionStatus.REVERSED: ("REVERSED", "failed"),
}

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
            # "expectedAmount": float(amount)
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
            response = await client.delete(
                f"{NOMBA_BASE_URL}/v1/accounts/virtual/{patient.nomba_account_ref}",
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
    
    
    async def _amount_parts(self,amount: Decimal) -> tuple[str, str]:
        """Split a Decimal amount into ('15,000', '00') naira/kobo display strings."""
        naira = int(amount)
        kobo = int((amount - naira) * 100)
        return f"{naira:,}", f"{kobo:02d}"

    async def _amount_in_words(self, amount: Decimal) -> str:
        naira = int(amount)
        words = num2words(naira).replace("-", " ").capitalize()
        return f"{words} naira only"
 
 
    async def _generate_qr_base64(self, payload: str) -> str:
        """Generate a QR code PNG (as base64) encoding a verification payload/URL."""
        qr = qrcode.QRCode(border=1, box_size=6)
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
    
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("ascii")
 
 
    async def build_receipt_context(self, transaction: Transaction) -> dict:
        """
        Pulls everything the template needs out of a Transaction (and its
        related hospital / patient), doing the necessary awaited FK fetches.
        """
        hospital = await Hospital.get_or_none(id=transaction.hospital_id)
        if hospital is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Hospital associated with this transaction no longer exists",
            )
        patient: AdmissionPatient | WalkInPatient | None = None
        is_admission = transaction.patient_type == "admission"
        if is_admission:
            if transaction.patient_id:
                patient = await transaction.patient
        else:
            if transaction.walk_in_patient_id:
                patient = await transaction.walk_in_patient

        naira, kobo = await self._amount_parts(transaction.amount)
        status_label, status_class = _STATUS_DISPLAY.get(
            transaction.status, (transaction.status.upper(), "pending")
        )

        # Prefer live patient record fields, fall back to the snapshot stored on
        # the transaction itself (patient_name/his_number columns) for cases
        # where the patient FK is null or was later modified.
        patient_name = patient.full_name if is_admission and patient else transaction.patient_name
        his_number = patient.his_number if patient else transaction.his_number
        ward = patient.ward if is_admission and patient else ""
        attending_doctor = None
        if is_admission and patient and patient.doctor_id:
            doctor = await patient.doctor
            attending_doctor = getattr(doctor, "full_name", None) if doctor else None
    
        hospital_id = str(hospital.id) if hospital else ""
        verification_data = json.dumps({
            "id": str(transaction.id),
            "amount": str(transaction.amount),
            "status": transaction.status,
            "ts": transaction.created_at.isoformat(),
            "hospital": hospital_id,
        }, separators=(",", ":"), sort_keys=True)
        signature = hmac.new(
            settings.JWT_SECRET.encode(),
            verification_data.encode(),
            hashlib.sha256,
        ).hexdigest()[:16]
        verification_payload = base64.b64encode(
            json.dumps({"d": verification_data, "s": signature}, separators=(",", ":")).encode()
        ).decode()
        # print(transaction.patient.nomba_account_ref)
        return {
            "hospital_name": hospital.name,
            "hospital_address": getattr(hospital, "address", "") or "",
            "hospital_phone": getattr(hospital, "phone", None),
            "amount_naira": naira,
            "amount_kobo": kobo,
            "amount_in_words": await self._amount_in_words(transaction.amount),
            "patient_name": patient_name,
            "his_number": his_number,
            "ward": ward,
            "payment_date": transaction.created_at.strftime("%-d %B %Y, %H:%M"),
            "nomba_reference": transaction.nomba_transaction_id,
            "virtual_account": patient.nomba_bank_account_number,
            "attending_doctor": attending_doctor,
            "received_by": None,  # populate if/when you track a cashier/user on the txn
            "status_label": status_label,
            "status_class": status_class,
            "receipt_no": f"RCP-{transaction.created_at.year}-{str(transaction.id)[:8].upper()}",
            "qr_code_base64": await self._generate_qr_base64(verification_payload),
        }
    
    @async_retry_with_backoff(max_attempts=3, base_delay=1.0, exceptions=(httpx.HTTPError,))
    async def render_transaction_receipt_pdf(self, transaction: Transaction) -> bytes:
        """Public entrypoint: Transaction -> PDF bytes."""
        context = await self.build_receipt_context(transaction)
        template = _env.get_template("receipt.html")
        html_string = template.render(**context)
        return HTML(string=html_string, base_url=TEMPLATES_DIR).write_pdf()


__all__ = ['PaymentService']
