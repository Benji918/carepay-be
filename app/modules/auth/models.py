from tortoise import fields, models
from enum import Enum

class UserRole(str, Enum):
    ADMIN = "admin"
    CLERK = "clerk"

class User(models.Model):
    id = fields.UUIDField(pk=True)
    name = fields.CharField(max_length=100, null=True)
    email = fields.CharField(max_length=255, unique=True)
    password_hash = fields.CharField(max_length=255)
    role = fields.CharEnumField(UserRole, default=UserRole.CLERK)
    phone_number = fields.CharField(max_length=20, unique=True, null=True)
    is_active = fields.BooleanField(default=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "users"


class BlacklistedToken(models.Model):
    token = fields.CharField(max_length=500, unique=True)
    blacklisted_at = fields.DatetimeField(auto_now_add=True)
    expires_at = fields.DatetimeField(null=True)

    class Meta:
        table = "blacklisted_tokens"


__all__ = ['User', 'BlacklistedToken']
