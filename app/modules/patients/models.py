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


class VA_TYPE(StrEnum):
    STATIC_VA = "static_va"
    DYNAMIC_VA = "dynmaic_va"


class AdmissionPatient(models.Model):
    id = fields.UUIDField(pk=True)
    user = fields.ForeignKeyField("models.User", related_name="admission_clerk", on_delete=fields.CASCADE)
    hospital = fields.ForeignKeyField("models.Hospital", related_name="admission_patients", on_delete=fields.RESTRICT)
    doctor = fields.ForeignKeyField("models.Doctor", related_name="admission_patients", on_delete=fields.SET_NULL, null=True)

    full_name = fields.CharField(max_length=100)
    phone = fields.CharField(max_length=20)
    ward = fields.CharEnumField(WardType)
    patient_type = fields.CharEnumField(PatientType, default=PatientType.ADMISSION)
    his_number = fields.CharField(max_length=30, null=True)
    nomba_account_ref = fields.CharField(max_length=255, null=True, unique=True)
    nomba_bank_account_number = fields.CharField(max_length=20, null=True)
    nomba_virtual_account_type = fields.CharEnumField(VA_TYPE, default=VA_TYPE.STATIC_VA)
    amount = fields.DecimalField(max_digits=12, decimal_places=2, null=True)
    nomba_bank_account_name = fields.CharField(max_length=255, null=True)
    nomba_bank_name = fields.CharField(max_length=255, null=True)
    nomba_account_holder_id = fields.CharField(max_length=255, null=True)
    nomba_account_status = fields.CharField(max_length=20, default="pending")
    paid = fields.BooleanField(default=False)
    paid_at = fields.DatetimeField(null=True)

    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "admission_patients"


class WalkInPatient(models.Model):
    id = fields.UUIDField(pk=True)
    hospital = fields.ForeignKeyField("models.Hospital", related_name="walk_in_patients", on_delete=fields.RESTRICT)
    user = fields.ForeignKeyField("models.User", related_name="walk_in_clerk", on_delete=fields.CASCADE)
    patient_name = fields.CharField(max_length=100)
    patient_location = fields.CharField(max_length=255)
    amount = fields.DecimalField(max_digits=12, decimal_places=2)
    payer_name = fields.CharField(max_length=100)
    his_number = fields.CharField(max_length=30, null=True)
    nomba_account_ref = fields.CharField(max_length=255, null=True, unique=True)
    nomba_bank_account_number = fields.CharField(max_length=20, null=True)
    nomba_bank_account_name = fields.CharField(max_length=255, null=True)
    nomba_bank_name = fields.CharField(max_length=255, null=True)
    nomba_account_holder_id = fields.CharField(max_length=255, null=True)
    nomba_account_status = fields.CharField(max_length=20, default="pending")
    nomba_virtual_account_type = fields.CharEnumField(VA_TYPE, default=VA_TYPE.DYNAMIC_VA)

    nomba_account_expires_at = fields.DatetimeField(null=True)
    paid = fields.BooleanField(default=False)
    paid_at = fields.DatetimeField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "walk_in_patients"


__all__ = ['AdmissionPatient', 'WalkInPatient', 'WardType', 'PatientType']
