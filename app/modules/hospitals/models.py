from tortoise import fields, models
from enum import StrEnum


class RecordManagement(StrEnum):
    PAPER = "paper"
    HIS = "his"


class HospitalType(StrEnum):
    FEDERAL = "federal"
    GOVERNMENT = "government"
    PRIVATE = "private"


class HospitalState(StrEnum):
    LAGOS = "lagos"
    ABUJA = "abuja"
    RIVERS = "rivers"
    KANO = "kano"
    ENUGU = "enugu"
    ONDO = "ondo"
    EKITI = "ekiti"
    OSUN = "osun"
    OYO = "oyo"
    OGUN = "ogun"
    IMO = "imo"
    EDO = "edo"


class Hospital(models.Model):
    id = fields.UUIDField(pk=True)
    user = fields.OneToOneField("models.User", related_name="hospital", on_delete=fields.CASCADE)
    name = fields.CharField(max_length=255)
    email = fields.CharField(max_length=255, unique=True)
    phone = fields.CharField(max_length=20)
    address = fields.TextField(null=True)
    hospital_type = fields.CharEnumField(HospitalType)
    state = fields.CharEnumField(HospitalState)
    record_management = fields.CharEnumField(RecordManagement, null=True)
    is_verified = fields.BooleanField(default=False)

    nomba_account_id = fields.CharField(max_length=255, null=True)
    nomba_sub_account_id = fields.CharField(max_length=255, null=True)
    nomba_onboarded = fields.BooleanField(default=False)

    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "hospitals"


class Doctor(models.Model):
    id = fields.UUIDField(pk=True)
    hospital = fields.ForeignKeyField("models.Hospital", related_name="doctors", on_delete=fields.CASCADE)
    name = fields.CharField(max_length=255)
    email = fields.CharField(max_length=255, unique=True)
    phone = fields.CharField(max_length=20)
    is_verified = fields.BooleanField(default=False)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "doctors"


__all__ = ['Hospital', 'HospitalType', 'HospitalState', 'RecordManagement', 'Doctor']
