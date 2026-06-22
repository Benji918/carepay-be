from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from typing import Optional


class InviteCreate(BaseModel):
    email: str
    role: str = "clerk"


class InviteAccept(BaseModel):
    token: str


class TeamMemberResponse(BaseModel):
    id: UUID
    hospital_id: UUID
    user_id: Optional[UUID]
    email: str
    role: str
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


__all__ = ['InviteCreate', 'InviteAccept', 'TeamMemberResponse', 'TeamMemberListResponse']
