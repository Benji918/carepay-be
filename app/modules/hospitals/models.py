from tortoise import fields, models


class Hospital(models.Model):
    id = fields.UUIDField(pk=True)
    user = fields.OneToOneField("models.User", related_name="hospital", on_delete=fields.CASCADE)
    name = fields.CharField(max_length=255)
    email = fields.CharField(max_length=255, unique=True)
    phone = fields.CharField(max_length=20)
    address = fields.TextField()
    rc_number = fields.CharField(max_length=100, null=True)
    is_verified = fields.BooleanField(default=False)

    nomba_account_id = fields.CharField(max_length=255, null=True)
    nomba_onboarded = fields.BooleanField(default=False)

    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "hospitals"


__all__ = ['Hospital']
