from tortoise import fields, models
from enum import StrEnum


class WardType(StrEnum):
    EMERGENCY = 'Emergency'
    ICU = "ICU"
    OUT_PATIENT = "Out-Patient"
    IN_PATIENT = "In-Patient"
    CHRONIC = "Chronic"


class PatientType(StrEnum):
    ADMISSION = "admission"
    WALK_IN = "walk_in"


class Patient(models.Model):
    id = fields.UUIDField(pk=True)
    user = fields.OneToOneField("models.User", related_name="patient", on_delete=fields.CASCADE)
    hospital = fields.ForeignKeyField("models.Hospital", related_name="patients", on_delete=fields.RESTRICT)

    first_name = fields.CharField(max_length=100)
    last_name = fields.CharField(max_length=100)
    phone = fields.CharField(max_length=20)
    date_of_birth = fields.DateField(null=True)
    address = fields.TextField(null=True)
    ward = fields.CharEnumField(WardType)
    patient_type = fields.CharEnumField(PatientType, default=PatientType.ADMISSION)

    nomba_account_ref = fields.CharField(max_length=255, null=True, unique=True)
    nomba_bank_account_number = fields.CharField(max_length=20, null=True)
    nomba_bank_account_name = fields.CharField(max_length=255, null=True)
    nomba_bank_name = fields.CharField(max_length=255, null=True)
    nomba_account_holder_id = fields.CharField(max_length=255, null=True)
    nomba_account_status = fields.CharField(max_length=20, default="pending")

    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "patients"


__all__ = ['Patient', 'WardType', 'PatientType']
