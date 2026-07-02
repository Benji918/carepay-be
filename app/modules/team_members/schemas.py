from pydantic import BaseModel
from uuid import UUID
from datetime import datetime
from typing import Optional
from app.modules.patients.models import WardType


class TeamMemberResponse(BaseModel):
    id: UUID
    hospital_id: UUID
    user_id: Optional[UUID]
    email: str
    role: str
    status: str
    ward: Optional[WardType]
    password_set: bool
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


class TeamMemberUpdate(BaseModel):
    ward: Optional[WardType] = None
    role: Optional[str] = None


class InviteAcceptResponse(BaseModel):
    message: str
    email: str
    temporary_password: str


class SetPasswordResponse(BaseModel):
    member: TeamMemberResponse
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TeamMemberResetPasswordResponse(BaseModel):
    message: str
    email: str


__all__ = ['TeamMemberResponse', 'TeamMemberListResponse', 'InviteAcceptResponse',
           'TeamMemberUpdate', 'SetPasswordResponse', 'TeamMemberResetPasswordResponse']
