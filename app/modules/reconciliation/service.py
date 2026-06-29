import logging
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import Optional

from app.modules.payments.models import (
    Transaction,
    TransactionStatus,
    ReconciliationIssue,
    ResolutionStatus,
)
from app.modules.hospitals.models import Hospital
from app.modules.patients.models import AdmissionPatient
from app.modules.payments.service import PaymentService

logger = logging.getLogger(__name__)

payment_service = PaymentService()

# Nomba transaction statuses that indicate the payment did not go through.
_NOMBA_FAILED_STATUSES = frozenset({"PENDING_BILLING", "CANCELLED", "PAYMENT_FAILED", "REVERSED_BY_VENDOR", "REFUND"})


class ReconciliationService:
    """Two-ledge reconciliation engine that uses Nomba as the source of truth.

    Architecture::

        Nomba  ──►  Reconciliation Engine  ──►  CarePay DB
                       │
                       ├─ Webhook    = primary payment confirmation (fast path)
                       ├─ Sub-account = reconciliation source of truth (daily)
                       └─ Requery     = resolve individual uncertain transactions

    The reconciliation flow for each hospital:

    1. Fetch **every** transaction from the Nomba sub-account (paginated).
    2. Group local ``Transaction`` records by ``nomba_transaction_id`` for O(1)
       lookups.
    3. For each Nomba transaction, compare statuses and act according to the
       cases below.

    **Case 1 — Nomba SUCCESS, DB PENDING (webhook lost)**
        The webhook never reached us or the DB write failed.  Nomba wins:
        update the local record to ``RECONCILED``.

    **Case 2 — DB SUCCESS/RECONCILED, Nomba FAILED (mismatch)**
        A serious discrepancy that should **not** be silently overwritten.
        A ``ReconciliationIssue`` is created for investigation.

    **Case 3 — Nomba FAILED, DB PENDING (clean miss)**
        The payment never went through.  Mark local record as ``FAILED``.

    **Case 4 — No matching local record**
        Nomba has a transaction we never recorded.  Create a ``Transaction``
        from the Nomba data and mark it ``RECONCILED``.

    **Case 5 — Both SUCCESS (in sync)**
        Already aligned; stamp ``reconciled_at`` if not already set.
    """

    async def run_full_reconciliation(self, since_minutes: int = 2880) -> None:
        """Run reconciliation for all verified, Nomba-onboarded hospitals.

        Arguments:
            since_minutes: How far back (in minutes) to scan Nomba
                transactions.  Defaults to 48 hours.
        """
        since = datetime.now(timezone.utc) - timedelta(minutes=since_minutes)
        hospitals = await Hospital.filter(nomba_onboarded=True, is_verified=True)

        for hospital in hospitals:
            try:
                await self._reconcile_hospital(hospital, since)
            except Exception as e:
                logger.exception("Reconciliation failed for hospital %s", hospital.id)

    async def _reconcile_hospital(self, hospital: Hospital, since: datetime) -> None:
        """Reconcile one hospital against its Nomba sub-account transactions.

        Steps:
            1. Fetch Nomba transactions for the time window.
            2. Build a lookup of local transactions keyed by nomba_transaction_id.
            3. Walk each Nomba transaction and apply the matching case.
        """
        date_from = since.strftime("%Y-%m-%dT%H:%M:%SZ")
        date_to = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        nomba_txns = await payment_service.fetch_all_sub_account_transactions(
            hospital, date_from, date_to,
        )
        if not nomba_txns:
            logger.info("No Nomba transactions found for hospital %s", hospital.id)
            return

        local_txns = await Transaction.filter(
            hospital=hospital,
            nomba_transaction_id__not_isnull=True,
        ).select_related("patient")

        local_map: dict[str, Transaction] = {}
        for txn in local_txns:
            if txn.nomba_transaction_id:
                local_map[txn.nomba_transaction_id] = txn

        logger.info(
            "Reconciling hospital %s: %d Nomba txns, %d local txns",
            hospital.id, len(nomba_txns), len(local_map),
        )

        for nomba_txn in nomba_txns:
            nomba_id = nomba_txn.get("id")
            if not nomba_id:
                continue

            db_txn = local_map.get(nomba_id)
            await self._resolve_transaction(hospital, nomba_txn, db_txn)

    async def _resolve_transaction(
        self,
        hospital: Hospital,
        nomba_txn: dict,
        db_txn: Optional[Transaction],
    ) -> None:
        """Compare a Nomba transaction against the local DB record and act.

        The resolution logic is described in the class docstring.
        """
        nomba_status = nomba_txn.get("status", "").upper()
        now = datetime.now(timezone.utc)
        is_nomba_failed = nomba_status in _NOMBA_FAILED_STATUSES

        # ---- Case 4: No local record — create one from Nomba data ----------
        if db_txn is None:
            await self._create_transaction_from_nomba(hospital, nomba_txn, nomba_status, now)
            return

        # ---- Cases 1-3 & 5: Local record exists ----------------------------
        db_status = db_txn.status

        if nomba_status == "SUCCESS":
            if db_status in (TransactionStatus.PENDING,):
                # Case 1 — webhook was lost; Nomba wins.
                db_txn.status = TransactionStatus.RECONCILED
                db_txn.reconciled_at = now
                db_txn.reconciliation_note = "Confirmed via sub-account reconciliation"
                await db_txn.save()
                logger.info(
                    "Case 1 — txn %s updated PENDING → RECONCILED (Nomba SUCCESS)",
                    db_txn.id,
                )
            elif db_status in (TransactionStatus.SUCCESS, TransactionStatus.RECONCILED):
                # Case 5 — already in sync; stamp reconciled_at if missing.
                if not db_txn.reconciled_at:
                    db_txn.reconciled_at = now
                    db_txn.reconciliation_note = "In sync with Nomba"
                    await db_txn.save()
            # else: FAILED/REVERSED — leave it; the local record is authoritative.

        elif is_nomba_failed:
            if db_status in (TransactionStatus.PENDING,):
                # Case 3 — payment never went through.
                db_txn.status = TransactionStatus.FAILED
                db_txn.reconciled_at = now
                db_txn.reconciliation_note = f"Nomba status: {nomba_status}"
                await db_txn.save()
                logger.info(
                    "Case 3 — txn %s updated PENDING → FAILED (Nomba %s)",
                    db_txn.id, nomba_status,
                )
            elif db_status in (TransactionStatus.SUCCESS, TransactionStatus.RECONCILED):
                # Case 2 — serious mismatch; create an issue.
                db_txn.reconciliation_note = f"Mismatch — DB={db_status.value}, Nomba={nomba_status}"
                await db_txn.save()

                await ReconciliationIssue.create(
                    transaction=db_txn,
                    internal_status=db_status,
                    nomba_status=nomba_status,
                    resolution_status=ResolutionStatus.PENDING,
                    notes=(
                        f"DB reports {db_status.value} but Nomba reports {nomba_status}. "
                        f"Transaction amount: {nomba_txn.get('amount')}. "
                        f"Nomba ID: {nomba_txn.get('id')}."
                    ),
                )
                logger.warning(
                    "Case 2 — ReconciliationIssue created for txn %s "
                    "(DB=%s, Nomba=%s)",
                    db_txn.id, db_status.value, nomba_status,
                )
            # else: both FAILED — already consistent.

        else:
            # Nomba returned an unrecognised status — log and move on.
            logger.info(
                "Unhandled Nomba status %s for txn %s", nomba_status, db_txn.id,
            )

    async def _create_transaction_from_nomba(
        self,
        hospital: Hospital,
        nomba_txn: dict,
        nomba_status: str,
        now: datetime,
    ) -> None:
        """Create a local ``Transaction`` from a Nomba transaction record.

        This handles **Case 4** — Nomba has a transaction that we never
        recorded (e.g. the webhook never fired).
        """
        amount = nomba_txn.get("amount", 0)

        mapped_status = TransactionStatus.SUCCESS
        if nomba_status == "SUCCESS":
            mapped_status = TransactionStatus.RECONCILED
        elif nomba_status in _NOMBA_FAILED_STATUSES:
            mapped_status = TransactionStatus.FAILED

        await Transaction.create(
            hospital=hospital,
            nomba_transaction_id=nomba_txn.get("id"),
            nomba_session_id=nomba_txn.get("paymentVendorReference"),
            amount=amount,
            currency="NGN",
            narration=f"Reconciled — Nomba {nomba_txn.get('type', 'unknown')}",
            sender_account_name=nomba_txn.get("customerBillerId"),
            status=mapped_status,
            source="reconciliation",
            reconciled_at=now,
            reconciliation_note=f"Created during reconciliation; Nomba status was {nomba_status}",
        )
        logger.info(
            "Case 4 — Transaction created from Nomba data (id=%s, status=%s)",
            nomba_txn.get("id"), nomba_status,
        )

    # ------------------------------------------------------------------
    #  Stale-pending requery (unchanged logic, kept for Case-1 catch-up)
    # ------------------------------------------------------------------

    async def requery_stale_pending(self) -> None:
        """Re-query Nomba for transactions stuck in PENDING for >15 minutes.

        This is a faster, targeted alternative to the full reconciliation
        scan and complements the webhook path.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=15)
        stale = await Transaction.filter(
            status=TransactionStatus.PENDING,
            created_at__lte=cutoff,
            nomba_session_id__isnull=False,
        ).select_related("hospital", "patient")

        for txn in stale:
            try:
                nomba_data = await payment_service.requery_transaction(txn.hospital, txn.nomba_session_id)
                await self._apply_requery_result(txn, nomba_data)
            except Exception as e:
                logger.error("Stale requery failed for %s: %s", txn.id, e)

    async def _apply_requery_result(self, txn: Transaction, nomba_data: dict) -> None:
        """Apply the result of a nomba requery to a local transaction."""
        nomba_status = nomba_data.get("status", "").upper()
        now = datetime.now(timezone.utc)

        if nomba_status == "SUCCESS":
            txn.status = TransactionStatus.RECONCILED
            txn.reconciled_at = now
            txn.reconciliation_note = "Confirmed via requery"
        elif nomba_status in ("FAILED", "REVERSED"):
            txn.status = TransactionStatus.FAILED
            txn.reconciliation_note = f"Nomba status: {nomba_status}"
        else:
            txn.reconciliation_note = f"Unresolved status from Nomba: {nomba_status}"

        await txn.save()
