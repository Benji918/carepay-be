import hashlib
import hmac
import json
import base64
import logging
from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Request, HTTPException, Header
from tortoise.exceptions import DoesNotExist
from tortoise.transactions import in_transaction
from app.core.config import Settings
from app.modules.payments.models import Transaction, TransactionStatus
from app.modules.patients.models import AdmissionPatient, WalkInPatient
from app.modules.payments.schemas import WebhookResponse
from app.modules.payments.tasks import suspend_walkin_account_task

logger = logging.getLogger(__name__)

router = APIRouter()
settings = Settings()


def verify_webhook_signature(payload: dict, signature: str, timestamp: str) -> bool:
    """Verify that the webhook payload was signed by Nomba.

    Nomba builds a colon-separated string from specific fields in the JSON
    payload and signs it with HMAC-SHA256, Base64-encoded, using the webhook
    secret key.  The ``nomba-timestamp`` header is appended as the final field.
    """
    data = payload.get("data", {})
    merchant = data.get("merchant", {})
    transaction = data.get("transaction", {})

    event_type = payload.get("event_type", "")
    request_id = payload.get("requestId", "")
    user_id = merchant.get("userId", "")
    wallet_id = merchant.get("walletId", "")
    transaction_id = transaction.get("transactionId", "")
    transaction_type = transaction.get("type", "")
    transaction_time = transaction.get("time", "")
    transaction_response_code = transaction.get("responseCode", "")

    if transaction_response_code == "null":
        transaction_response_code = ""

    hashing_payload = (
        f"{event_type}:{request_id}:{user_id}:{wallet_id}:"
        f"{transaction_id}:{transaction_type}:{transaction_time}:"
        f"{transaction_response_code}:{timestamp}"
    )

    expected = base64.b64encode(
        hmac.new(
            settings.NOMBA_WEBHOOK_SECRET.encode(),
            hashing_payload.encode(),
            hashlib.sha256,
        ).digest()
    ).decode()

    return hmac.compare_digest(expected, signature)


@router.post("/webhooks/nomba", response_model=WebhookResponse)
async def nomba_webhook(
    request: Request,
    nomba_signature: str = Header(None),
    nomba_timestamp: str = Header(None),
):
    """Receive and process an incoming Nomba webhook notification.

    Signature verification comes first.  Duplicate detection is handled
    atomically via ``get_or_create`` with ``nomba_transaction_id`` as the
    unique key, so concurrent webhook deliveries for the same transaction
    are safe.
    """
    try:
        payload = await request.json()
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid or empty JSON body/headers")

    if not nomba_signature or not nomba_timestamp or not verify_webhook_signature(payload, nomba_signature, nomba_timestamp):
        logger.warning("Invalid Nomba webhook signature received")
        raise HTTPException(status_code=401, detail="Invalid signature")

    event_type = payload.get("event_type") or payload.get("event") or payload.get("eventType", "")

    result = {"status": "success", "event_type": event_type}
    logger.info("Received webhook event type: %s", event_type)
    logger.info("Received webhook payload: %s", payload)

    if event_type in ("payment_success", "VIRTUAL_ACCOUNT.CREDIT"):
        logger.info("Processing inbound payment")
        try:
            payment_data = await handle_inbound_payment(payload)
            if payment_data:
                result.update(payment_data)
        except Exception as e:
            logger.exception("Failed to process inbound payment: %s", e)
            result = {"status": "error", "event_type": event_type, "detail": str(e)}
    else:
        logger.info("Unhandled webhook event type: %s", event_type)

    return result


async def handle_inbound_payment(payload: dict) -> dict | None:
    """Process an inbound credit notification from Nomba.

    Creates or reconciles a ``Transaction`` record using the Nomba
    transaction ID as the deduplication key and updates the related
    patient's payment status.

    Returns processed data for the webhook response.
    """
    data = payload.get("data", {})
    txn_data = data.get("transaction", {})
    customer = data.get("customer", {})

    account_ref = txn_data.get("aliasAccountReference")
    amount_raw = txn_data.get("transactionAmount", "")
    transaction_id = txn_data.get("transactionId") or data.get("id")
    session_id = txn_data.get("sessionId")
    sender_name = customer.get("senderName")
    sender_bank = customer.get("bankName")
    narration = txn_data.get("narration", "")
    currency = txn_data.get("currency", "NGN")

    if not account_ref or not amount_raw or not data:
        logger.error("Webhook missing required fields: accountRef=%s, amount=%s, data=%s", account_ref, amount_raw, data)
        return None

    amount = Decimal(str(amount_raw))

    base = {
        "transaction_id": transaction_id,
        "amount": amount,
        "currency": currency,
        "narration": narration,
        "sender_account_name": sender_name,
        "sender_bank_name": sender_bank,
    }

    if account_ref.startswith("walkin_"):
        patient_result = await _handle_walk_in_payment(
            account_ref, transaction_id, session_id, amount,
            sender_name, sender_bank, narration, currency,
        )
    else:
        patient_result = await _handle_admission_payment(
            account_ref, transaction_id, session_id, amount,
            sender_name, sender_bank, narration, currency,
        )

    if patient_result:
        base.update(patient_result)
    return base


async def _handle_walk_in_payment(
    account_ref: str,
    transaction_id: str,
    session_id: str | None,
    amount: Decimal,
    sender_name: str | None,
    sender_bank: str | None,
    narration: str,
    currency: str,
) -> dict | None:
    """Record a payment for a walk-in patient."""
    try:
        walk_in = await WalkInPatient.get(nomba_account_ref=account_ref).select_related("hospital")
    except DoesNotExist:
        logger.error("No walk-in patient found for accountRef: %s", account_ref)
        return {"patient_type": "walk_in", "patient_id": None, "patient_name": None}

    async with in_transaction() as conn:
        transaction, created = await Transaction.get_or_create(
            nomba_transaction_id=transaction_id,
            defaults={
                "hospital": walk_in.hospital,
                "walk_in_patient": walk_in,
                "patient_name": walk_in.patient_name,
                "his_number": walk_in.his_number,
                "patient_type": "walk_in",
                "nomba_session_id": session_id,
                "nomba_account_ref": account_ref,
                "amount": amount,
                "currency": currency,
                "narration": narration,
                "sender_account_name": sender_name,
                "sender_bank_name": sender_bank,
                "status": TransactionStatus.SUCCESS,
                "source": "webhook",
            },
            using_db=conn,
        )
        logger.info("Transaction %s created: %s", transaction_id, transaction)

        if created:
            walk_in.paid = True
            walk_in.paid_at = datetime.now(timezone.utc)
            await walk_in.save(update_fields=["paid", "paid_at", "updated_at"], using_db=conn)
            logger.info("Walk-in patient %s marked as paid", walk_in.id)

            suspend_walkin_account_task.delay(str(walk_in.id))      

    return {
        "patient_type": "walk_in",
        "patient_id": str(walk_in.id),
        "patient_name": walk_in.patient_name,
    }


async def _handle_admission_payment(
    account_ref: str,
    transaction_id: str,
    session_id: str | None,
    amount: Decimal,
    sender_name: str | None,
    sender_bank: str | None,
    narration: str,
    currency: str,
) -> dict | None:
    """Record a payment for an admission patient."""
    try:
        patient = await AdmissionPatient.get(nomba_account_ref=account_ref).select_related("hospital")
    except DoesNotExist:
        logger.error("No patient found for accountRef: %s", account_ref)
        return {"patient_type": "admission", "patient_id": None, "patient_name": None}

    async with in_transaction() as conn:
        transaction, created = await Transaction.get_or_create(
            nomba_transaction_id=transaction_id,
            defaults={
                "hospital": patient.hospital,
                "patient": patient,
                "patient_name": patient.full_name,
                "patient_phone": patient.phone,
                "patient_type": "admission",
                "his_number": patient.his_number,
                "nomba_session_id": session_id,
                "nomba_account_ref": account_ref,
                "amount": amount,
                "currency": currency,
                "narration": narration,
                "sender_account_name": sender_name,
                "sender_bank_name": sender_bank,
                "status": TransactionStatus.SUCCESS,
                "source": "webhook",
            },
            using_db=conn,
        )
        logger.info("Transaction %s created: %s", transaction_id, transaction)

        if created:
            patient.paid = True
            patient.paid_at = datetime.now(timezone.utc)
            await patient.save(update_fields=["paid", "paid_at", "updated_at"], using_db=conn)
            logger.info("Admission patient %s marked as paid", patient.id)
        else:
            logger.info("Transaction %s already exists, skipping", transaction_id)

    return {
        "patient_type": "admission",
        "patient_id": str(patient.id),
        "patient_name": patient.full_name,
    }
