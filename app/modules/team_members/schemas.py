from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from typing import Optional
from enum import StrEnum


class TeamRole(StrEnum):
    ADMIN = "admin"
    CLERK = "clerk"


class InviteCreate(BaseModel):
    email: str
    role: TeamRole = TeamRole.CLERK


class InviteAccept(BaseModel):
    token: str


class TeamMemberResponse(BaseModel):
    id: UUID
    hospital_id: UUID
    user_id: Optional[UUID]
    email: str
    role: TeamRole
    status: str
    invited_at: datetime
    accepted_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class TeamMemberListResponse(BaseModel):
    items: list[TeamMemberResponse]
    total: int
    page: int
    limit: int


__all__ = ['TeamRole', 'InviteCreate', 'InviteAccept', 'TeamMemberResponse', 'TeamMemberListResponse']
