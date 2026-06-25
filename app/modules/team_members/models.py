from tortoise import fields, models
from enum import StrEnum


class TeamRole(StrEnum):
    ADMIN = "admin"
    CLERK = "clerk"


class TeamMember(models.Model):
    id = fields.UUIDField(pk=True)
    hospital = fields.ForeignKeyField("models.Hospital", related_name="team_members")
    user = fields.ForeignKeyField("models.User", related_name="team_memberships", null=True)
    email = fields.CharField(max_length=255, unique=True)
    role = fields.CharEnumField(TeamRole)
    status = fields.CharField(max_length=20, default="pending")
    invited_at = fields.DatetimeField(auto_now_add=True)
    accepted_at = fields.DatetimeField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "team_members"
        unique_together = ('role', 'user')


__all__ = ['TeamRole', 'TeamMember']

