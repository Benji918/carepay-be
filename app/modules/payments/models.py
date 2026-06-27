from tortoise import fields, models
import enum


class InvoiceStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING = "pending"
    PAID = "paid"
    PARTIALLY_PAID = "partially_paid"
    OVERDUE = "overdue"
    CANCELLED = "cancelled"


class TransactionStatus(str, enum.Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    REVERSED = "reversed"
    RECONCILED = "reconciled"


class Invoice(models.Model):
    id = fields.UUIDField(pk=True)
    hospital = fields.ForeignKeyField("models.Hospital", related_name="invoices", on_delete=fields.RESTRICT)
    patient = fields.ForeignKeyField("models.AdmissionPatient", related_name="invoices", on_delete=fields.RESTRICT)
    invoice_number = fields.CharField(max_length=100, unique=True)
    description = fields.TextField()
    amount = fields.DecimalField(max_digits=12, decimal_places=2)
    amount_paid = fields.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = fields.CharEnumField(InvoiceStatus, default=InvoiceStatus.PENDING)
    due_date = fields.DateField(null=True)
    paid_at = fields.DatetimeField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "invoices"


class Transaction(models.Model):
    id = fields.UUIDField(pk=True)
    hospital = fields.ForeignKeyField("models.Hospital", related_name="transactions", on_delete=fields.RESTRICT)
    patient = fields.ForeignKeyField("models.AdmissionPatient", related_name="transactions", on_delete=fields.RESTRICT, null=True)
    invoice = fields.ForeignKeyField("models.Invoice", related_name="transactions", on_delete=fields.SET_NULL, null=True)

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
    webhook_event_id = fields.CharField(max_length=255, null=True, unique=True)

    reconciled_at = fields.DatetimeField(null=True)
    reconciliation_note = fields.TextField(null=True)

    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "transactions"


class WebhookEvent(models.Model):
    id = fields.UUIDField(pk=True)
    event_id = fields.CharField(max_length=255, unique=True)
    event_type = fields.CharField(max_length=100)
    payload = fields.JSONField()
    processed = fields.BooleanField(default=False)
    processing_error = fields.TextField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "webhook_events"


__all__ = ['Invoice', 'Transaction', 'WebhookEvent', 'InvoiceStatus', 'TransactionStatus']
