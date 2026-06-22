import logging
from datetime import datetime, timezone, timedelta
from app.modules.payments.models import Transaction, TransactionStatus, Invoice, InvoiceStatus
from app.modules.hospitals.models import Hospital
from app.modules.payments.service import PaymentService

logger = logging.getLogger(__name__)

payment_service = PaymentService()


class ReconciliationService:

    async def run_full_reconciliation(self):
        yesterday = datetime.now(timezone.utc) - timedelta(days=1)
        hospitals = await Hospital.filter(nomba_onboarded=True, is_verified=True)

        for hospital in hospitals:
            try:
                await self._reconcile_hospital(hospital, since=yesterday)
            except Exception as e:
                logger.error("Reconciliation failed for hospital %s: %s", hospital.id, e)

    async def _reconcile_hospital(self, hospital: Hospital, since: datetime):
        unreconciled = await Transaction.filter(
            hospital=hospital,
            status__in=[TransactionStatus.PENDING, TransactionStatus.SUCCESS],
            reconciled_at__isnull=True,
            created_at__gte=since,
        ).select_related("invoice")

        for txn in unreconciled:
            try:
                if txn.nomba_session_id:
                    nomba_data = await payment_service.requery_transaction(hospital, txn.nomba_session_id)
                    await self._apply_requery_result(txn, nomba_data)
            except Exception as e:
                logger.error("Requery failed for transaction %s: %s", txn.id, e)

    async def _apply_requery_result(self, txn: Transaction, nomba_data: dict):
        nomba_status = nomba_data.get("status", "").upper()
        now = datetime.now(timezone.utc)

        if nomba_status == "SUCCESS":
            txn.status = TransactionStatus.RECONCILED
            txn.reconciled_at = now
            txn.reconciliation_note = "Confirmed via requery"
        elif nomba_status in ("FAILED", "REVERSED"):
            txn.status = TransactionStatus.FAILED
            txn.reconciliation_note = f"Nomba status: {nomba_status}"
            if txn.invoice and txn.invoice.status == InvoiceStatus.PAID:
                txn.invoice.status = InvoiceStatus.PENDING
                txn.invoice.paid_at = None
                await txn.invoice.save()
        else:
            txn.reconciliation_note = f"Unresolved status from Nomba: {nomba_status}"

        await txn.save()

    async def requery_stale_pending(self):
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=15)
        stale = await Transaction.filter(
            status=TransactionStatus.PENDING,
            created_at__lte=cutoff,
            nomba_session_id__isnull=False,
        ).select_related("hospital", "invoice")

        for txn in stale:
            try:
                nomba_data = await payment_service.requery_transaction(txn.hospital, txn.nomba_session_id)
                await self._apply_requery_result(txn, nomba_data)
            except Exception as e:
                logger.error("Stale requery failed for %s: %s", txn.id, e)
