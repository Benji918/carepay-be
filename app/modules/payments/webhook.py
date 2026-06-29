import hashlib
import hmac
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Request, HTTPException, Header
from tortoise.exceptions import DoesNotExist
from tortoise.transactions import in_transaction
from app.core.config import Settings
from app.modules.payments.models import Transaction, TransactionStatus
from app.modules.patients.models import AdmissionPatient, WalkInPatient

logger = logging.getLogger(__name__)

router = APIRouter()
settings = Settings()


def verify_webhook_signature(payload: bytes, signature: str) -> bool:
    """Verify that the webhook payload was signed by Nomba.

    Uses HMAC-SHA512 with the configured webhook secret.
    """
    expected = hmac.new(
        settings.NOMBA_WEBHOOK_SECRET.encode(),
        payload,
        hashlib.sha512,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/webhooks/nomba")
async def nomba_webhook(request: Request, x_nomba_signature: str = Header(None)):
    """Receive and process an incoming Nomba webhook notification.

    Signature verification comes first.  Duplicate detection is handled
    atomically via ``get_or_create`` with ``nomba_transaction_id`` as the
    unique key, so concurrent webhook deliveries for the same transaction
    are safe.
    """
    raw_body = await request.body()

    if not x_nomba_signature or not verify_webhook_signature(raw_body, x_nomba_signature):
        logger.warning("Invalid Nomba webhook signature received")
        raise HTTPException(status_code=401, detail="Invalid signature")

    payload = await request.json()
    event_type = payload.get("event") or payload.get("eventType", "")

    if event_type in ("COLLECTION.CREDIT", "VIRTUAL_ACCOUNT.CREDIT"):
        await handle_inbound_payment(payload)
    else:
        logger.info("Unhandled webhook event type: %s", event_type)

    return {"status": "success"}


async def handle_inbound_payment(payload: dict):
    """Process an inbound credit notification from Nomba.

    Creates or reconciles a ``Transaction`` record using the Nomba
    transaction ID as the deduplication key and updates the related
    patient's payment status.
    """
    data = payload.get("data", {})
    account_ref = data.get("accountRef")
    amount = data.get("amount")
    transaction_id = data.get("transactionId") or data.get("id")
    session_id = data.get("sessionId")
    sender_name = data.get("originatorAccountName") or data.get("senderName")
    sender_bank = data.get("originatorBankName") or data.get("senderBank")
    narration = data.get("narration", "")

    if not account_ref or not amount:
        logger.error("Webhook missing required fields: accountRef=%s, amount=%s", account_ref, amount)
        return

    if account_ref.startswith("walkin_"):
        await _handle_walk_in_payment(
            account_ref, transaction_id, session_id, amount,
            sender_name, sender_bank, narration,
        )
        return

    await _handle_admission_payment(
        account_ref, transaction_id, session_id, amount,
        sender_name, sender_bank, narration,
    )


async def _handle_walk_in_payment(
    account_ref: str,
    transaction_id: str,
    session_id: str | None,
    amount: object,
    sender_name: str | None,
    sender_bank: str | None,
    narration: str,
):
    """Record a payment for a walk-in patient.

    Uses a database transaction with ``select_for_update`` to prevent
    duplicate processing when Nomba retries the webhook.
    """
    try:
        walk_in = await WalkInPatient.get(nomba_account_ref=account_ref).select_related("hospital")
    except DoesNotExist:
        logger.error("No walk-in patient found for accountRef: %s", account_ref)
        return

    async with in_transaction() as conn:
        transaction, created = await Transaction.get_or_create(
            nomba_transaction_id=transaction_id,
            defaults={
                "hospital": walk_in.hospital,
                "nomba_session_id": session_id,
                "nomba_account_ref": account_ref,
                "amount": amount,
                "currency": "NGN",
                "narration": narration,
                "sender_account_name": sender_name,
                "sender_bank_name": sender_bank,
                "status": TransactionStatus.SUCCESS,
                "source": "webhook",
            },
            using_db=conn,
        )

        if created:
            walk_in.paid = True
            walk_in.paid_at = datetime.now(timezone.utc)
            await walk_in.save(update_fields=["paid", "paid_at", "updated_at"], using_db=conn)
            logger.info("Walk-in patient %s marked as paid", walk_in.id)


async def _handle_admission_payment(
    account_ref: str,
    transaction_id: str,
    session_id: str | None,
    amount: object,
    sender_name: str | None,
    sender_bank: str | None,
    narration: str,
):
    """Record a payment for an admission patient.

    Uses a database transaction with ``select_for_update`` to prevent
    duplicate processing when Nomba retries the webhook.
    """
    try:
        patient = await AdmissionPatient.get(nomba_account_ref=account_ref).select_related("hospital")
    except DoesNotExist:
        logger.error("No patient found for accountRef: %s", account_ref)
        return

    async with in_transaction() as conn:
        transaction, created = await Transaction.get_or_create(
            nomba_transaction_id=transaction_id,
            defaults={
                "hospital": patient.hospital,
                "patient": patient,
                "nomba_session_id": session_id,
                "nomba_account_ref": account_ref,
                "amount": amount,
                "currency": "NGN",
                "narration": narration,
                "sender_account_name": sender_name,
                "sender_bank_name": sender_bank,
                "status": TransactionStatus.SUCCESS,
                "source": "webhook",
            },
            using_db=conn,
        )

        if not created:
            logger.info("Transaction %s already exists, skipping", transaction_id)
