import hashlib
import hmac
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Request, HTTPException, Header
from tortoise.exceptions import DoesNotExist
from app.core.config import Settings
from app.modules.payments.models import Transaction, Invoice, WebhookEvent, TransactionStatus, InvoiceStatus
from app.modules.patients.models import AdmissionPatient, WalkInPatient

logger = logging.getLogger(__name__)

router = APIRouter()
settings = Settings()

def verify_webhook_signature(payload: bytes, signature: str) -> bool:
    expected = hmac.new(
        settings.NOMBA_WEBHOOK_SECRET.encode(),
        payload,
        hashlib.sha512
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/webhooks/nomba")
async def nomba_webhook(request: Request, x_nomba_signature: str = Header(None)):
    raw_body = await request.body()

    if not x_nomba_signature or not verify_webhook_signature(raw_body, x_nomba_signature):
        logger.warning("Invalid Nomba webhook signature received")
        raise HTTPException(status_code=401, detail="Invalid signature")

    payload = await request.json()
    event_type = payload.get("event") or payload.get("eventType", "")
    event_id = payload.get("eventId") or payload.get("id", "")

    existing = await WebhookEvent.filter(event_id=event_id).first()
    if existing and existing.processed:
        logger.info("Duplicate webhook event %s, skipping", event_id)
        return {"status": "already_processed"}

    webhook_event, _ = await WebhookEvent.get_or_create(
        event_id=event_id,
        defaults={"event_type": event_type, "payload": payload, "processed": False},
    )

    try:
        if event_type in ("COLLECTION.CREDIT", "VIRTUAL_ACCOUNT.CREDIT"):
            await handle_inbound_payment(payload)
        else:
            logger.info("Unhandled webhook event type: %s", event_type)

        webhook_event.processed = True
        await webhook_event.save(update_fields=["processed"])

    except Exception as e:
        webhook_event.processing_error = str(e)
        await webhook_event.save(update_fields=["processing_error"])
        logger.error("Webhook processing error for event %s: %s", event_id, e)
        return {"status": "processing_error", "message": str(e)}

    return {"status": "success"}


async def handle_inbound_payment(payload: dict):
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
        try:
            walk_in = await WalkInPatient.get(nomba_account_ref=account_ref).select_related("hospital")
        except DoesNotExist:
            logger.error("No walk-in patient found for accountRef: %s", account_ref)
            return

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
        )

        if created:
            walk_in.paid = True
            walk_in.paid_at = datetime.now(timezone.utc)
            await walk_in.save(update_fields=["paid", "paid_at", "updated_at"])
            logger.info("Walk-in patient %s marked as paid", walk_in.id)

        return

    try:
        patient = await AdmissionPatient.get(nomba_account_ref=account_ref).select_related("hospital")
    except DoesNotExist:
        logger.error("No patient found for accountRef: %s", account_ref)
        return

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
    )

    if not created:
        logger.info("Transaction %s already exists, skipping", transaction_id)
        return

    pending_invoice = (
        await Invoice.filter(patient=patient, status=InvoiceStatus.PENDING)
        .order_by("created_at")
        .first()
    )

    if pending_invoice:
        transaction.invoice = pending_invoice
        await transaction.save(update_fields=["invoice"])

        if float(amount) >= float(pending_invoice.amount):
            pending_invoice.status = InvoiceStatus.PAID
            pending_invoice.amount_paid = amount
            pending_invoice.paid_at = datetime.now(timezone.utc)
            await pending_invoice.save()
            logger.info("Invoice %s marked as PAID for patient %s", pending_invoice.id, patient.id)
        else:
            pending_invoice.amount_paid += float(amount)
            pending_invoice.status = InvoiceStatus.PARTIALLY_PAID
            await pending_invoice.save()
