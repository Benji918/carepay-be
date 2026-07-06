from tortoise import fields, models
import enum


class TransactionStatus(str, enum.Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    REVERSED = "reversed"
    RECONCILED = "reconciled"


class ResolutionStatus(str, enum.Enum):
    PENDING = "pending"
    RESOLVED = "resolved"
    ESCALATED = "escalated"


class Transaction(models.Model):
    """Represents a payment transaction initiated via Nomba.

    A transaction is created either by a webhook notification (fast path) or
    by the reconciliation engine (catch-up path) and tracks the lifecycle of a
    payment from the patient to the hospital.
    """

    id = fields.UUIDField(pk=True)
    hospital = fields.ForeignKeyField("models.Hospital", related_name="transactions", on_delete=fields.RESTRICT)
    patient = fields.ForeignKeyField("models.AdmissionPatient", related_name="transactions", on_delete=fields.RESTRICT, null=True)
    walk_in_patient = fields.ForeignKeyField("models.WalkInPatient", related_name="transactions", on_delete=fields.RESTRICT, null=True)

    patient_name = fields.CharField(max_length=255, null=True)
    patient_phone = fields.CharField(max_length=20, null=True)
    patient_type = fields.CharField(max_length=20, null=True)
    his_number = fields.CharField(max_length=30, null=True)

    nomba_transaction_id = fields.CharField(max_length=255, null=True, unique=True)
    nomba_session_id = fields.CharField(max_length=255, null=True)
    nomba_account_ref = fields.CharField(max_length=255, null=True)

    amount = fields.DecimalField(max_digits=12, decimal_places=2)
    currency = fields.CharField(max_length=10, default="NGN")
    narration = fields.TextField(null=True)
    sender_account_name = fields.CharField(max_length=255, null=True)
    sender_bank_name = fields.CharField(max_length=255, null=True)
    status = fields.CharEnumField(TransactionStatus, default=TransactionStatus.PENDING)

    source = fields.CharField(max_length=20, default="webhook")

    reconciled_at = fields.DatetimeField(null=True)
    reconciliation_note = fields.TextField(null=True)

    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "transactions"


class ReconciliationIssue(models.Model):
    """Records a status mismatch discovered during reconciliation.

    When the reconciliation engine finds that our internal transaction status
    disagrees with the Nomba source of truth, it creates an issue for manual
    or automated investigation rather than blindly overwriting the record.
    """

    id = fields.UUIDField(pk=True)
    transaction = fields.ForeignKeyField("models.Transaction", related_name="reconciliation_issues")
    internal_status = fields.CharEnumField(TransactionStatus)
    nomba_status = fields.CharField(max_length=50)
    resolution_status = fields.CharEnumField(ResolutionStatus, default=ResolutionStatus.PENDING)
    notes = fields.TextField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "reconciliation_issues"


__all__ = [
    'Transaction',
    'ReconciliationIssue',
    'TransactionStatus',
    'ResolutionStatus',
]
