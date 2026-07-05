from app.modules.auth.schemas import UserResponse
import re
from pydantic import BaseModel, field_validator
from uuid import UUID
from datetime import datetime
from typing import Optional
from app.modules.patients.models import WardType


class TeamMemberResponse(BaseModel):
    id: UUID
    hospital_id: UUID
    user_id: Optional[UUID]
    user: Optional[UserResponse] = None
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


class TeamMemberInviteAcceptRequest(BaseModel):
    name: str
    phone_number: str

    @field_validator("phone_number")
    @classmethod
    def phone_must_be_nigerian(cls, value: str) -> str:
        if not value.startswith("+"):
            raise ValueError("Phone number must include a country code (e.g., +234...)")
        if not value.startswith("+234"):
            raise ValueError("Phone number must be Nigerian (+234)")
        stripped = value.lstrip("+")
        if not stripped.isdigit():
            raise ValueError("Phone number must contain only digits after +")
        if len(stripped) < 10 or len(stripped) > 15:
            raise ValueError("Phone number must be 10-15 digits")
        return value

    @field_validator("name")
    @classmethod
    def name_must_be_letters_only(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z]+(?:\s[A-Za-z]+)*", value):
            raise ValueError("Must contain only letters and spaces (no numbers or special characters)")
        return value


class InviteAcceptResponse(BaseModel):
    message: str
    email: str
    access_token : str


class SetPasswordResponse(BaseModel):
    member: TeamMemberResponse
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TeamMemberResetPasswordResponse(BaseModel):
    message: str
    email: str


__all__ = ['TeamMemberResponse', 'TeamMemberListResponse', 'TeamMemberInviteAcceptRequest',
           'InviteAcceptResponse', 'TeamMemberUpdate', 'SetPasswordResponse', 'TeamMemberResetPasswordResponse']
