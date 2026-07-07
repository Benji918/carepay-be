from app.modules.team_members.schemas import TeamMemberResponse
from app.modules.auth.models import UserRole
from app.modules.team_members.models import TeamMemberStatus
from app.modules.patients.models import WardType
import logging
import secrets
import json
from uuid import UUID
from app.modules.team_members.tasks import send_invite_email_task, send_welcome_email_task, send_password_reset_email_task
from datetime import datetime, timezone
from tortoise.exceptions import IntegrityError
from tortoise.transactions import in_transaction
from fastapi import HTTPException, status
from app.core.config import Settings
from app.core.redis import get_redis
# from app.core.email import send_email, build_invite_email
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.hospitals.models import Hospital
from app.modules.team_members.models import TeamMember, TeamRole
from app.modules.team_members.schemas import TeamMemberUpdate, TeamMemberInviteAcceptRequest

logger = logging.getLogger(__name__)
settings = Settings()
auth_service = AuthService()

INVITE_TOKEN_PREFIX = "team_invite:"
RESET_TOKEN_PREFIX = "password_reset:"


class TeamMemberService:

    async def invite(self, hospital: Hospital, ward: WardType, inviter_name: str, email: str) -> TeamMember:
        async with in_transaction() as conn:
            existing = await TeamMember.filter(hospital=hospital, email=email).using_db(conn).first()
            if existing and existing.status == "accepted":
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User is already on the team")
            if existing and existing.status == "pending":
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An invitation has already been sent to this email")

            try:
                member = await TeamMember.create(
                    hospital=hospital,
                    email=email,
                    role=TeamRole.CLERK,
                    status=TeamMemberStatus.PENDING,
                    ward=ward,
                    using_db=conn,
                )
            except IntegrityError:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A clerk already exists for this hospital",
                )

        token = secrets.token_urlsafe(32)
        redis = await get_redis()
        await redis.setex(
            f"{INVITE_TOKEN_PREFIX}{token}",
            settings.INVITE_EXPIRE_HOURS * 3600,
            json.dumps({"team_member_id": str(member.id), "email": email, "hospital_id": str(hospital.id)}),
        )

        invite_url = f"{settings.FRONTEND_URL}/accept-invite?token={token}"
        send_invite_email_task.delay(inviter_name, hospital.name, email, invite_url)

        return member

    async def accept_invite(self, token: str, data: TeamMemberInviteAcceptRequest) -> dict:
        redis = await get_redis()
        data_raw = await redis.get(f"{INVITE_TOKEN_PREFIX}{token}")
        if not data_raw:
            raise HTTPException(status_code=status.HTTP_410_GONE, detail="Invitation link has expired or is invalid")

        parsed = json.loads(data_raw)
        email = parsed["email"]

        member = await TeamMember.get_or_none(id=UUID(parsed["team_member_id"])).select_related("hospital")
        if not member:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found")
        if member.status == TeamMemberStatus.ACCEPTED:
            await redis.delete(f"{INVITE_TOKEN_PREFIX}{token}")
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You are already on the team")

        temp_password = secrets.token_urlsafe(12)

        async with in_transaction() as conn:
            try:
                user = await User.create(
                    email=email,
                    name=data.name,
                    password_hash=auth_service.hash_password(temp_password),
                    role=UserRole.CLERK,
                    phone_number=data.phone_number,
                    using_db=conn,
                )
            except IntegrityError:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A user with this email or phone number already exists",
                )

            member.user_id = user.id
            member.status = TeamMemberStatus.ACCEPTED
            member.password_set = False
            member.email = email
            member.accepted_at = datetime.now(timezone.utc)
            try:
                await member.save(
                    update_fields=["user_id", "status", "password_set", "email", "accepted_at", "updated_at"],
                    using_db=conn,
                )
            except IntegrityError:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This user already holds this role in this hospital",
                )

        await redis.delete(f"{INVITE_TOKEN_PREFIX}{token}")

        dashboard_url = f"{settings.FRONTEND_URL}/dashboard"
        send_welcome_email_task.delay(user.name, member.hospital.name, email, dashboard_url)
        
        return {"member": member}

    async def set_password(self, user: User, new_password: str, confirm_password: str) -> dict:
        if new_password != confirm_password:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Passwords do not match")
        if len(new_password) < 8:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must be at least 8 characters")

        user.password_hash = auth_service.hash_password(new_password)
        await user.save(update_fields=["password_hash", "updated_at"])

        member = await TeamMember.filter(user=user, status=TeamMemberStatus.ACCEPTED).select_related("user").first()
        if not member:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team member record not found")
        member.password_set = True
        await member.save(update_fields=["password_set", "updated_at"])

        access_token, _ = auth_service.create_access_token(str(user.id), user.role)
        refresh_token, _ = auth_service.create_refresh_token(str(user.id), user.role)

        return {"member": member, "access_token": access_token, "refresh_token": refresh_token}

    async def update_member(self, hospital: Hospital, member_id: UUID, data: TeamMemberUpdate) -> TeamMember:
        member = await TeamMember.filter(id=member_id, hospital=hospital).select_related('user').first()
        if not member:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team member not found")
        if data.ward is not None:
            if data.ward not in [ward.value for ward in WardType]:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid ward")
            member.ward = data.ward
        if data.role is not None:
            if data.role not in [role.value for role in TeamRole]:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role")
            member.role = data.role
            member.user.role = data.role
            await member.user.save(update_fields=["role"])
        await member.save(update_fields=["ward", "role", "updated_at"])
        return member

    async def list_members(self, hospital: Hospital, page: int = 1, limit: int = 20) -> dict:
        offset = (page - 1) * limit
        base = TeamMember.filter(hospital=hospital)
        items = await base.select_related('user').order_by("-created_at").offset(offset).limit(limit)
        total = await base.count()
        return {"items": [TeamMemberResponse.model_validate(member, from_attributes=True) for member in items], "total": total, "page": page, "limit": limit}

    async def remove_member(self, hospital: Hospital, member_id: UUID):
        member = await TeamMember.get_or_none(id=member_id, hospital=hospital)
        if not member:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team member not found")
        await member.delete()

    async def get_member_by_user(self, user: User) -> TeamMember | None:
        return await TeamMember.filter(user=user, status=TeamMemberStatus.ACCEPTED).select_related("hospital").first()

    async def reset_member_password(self, hospital: Hospital, member_id: UUID) -> dict:
        member = await TeamMember.filter(id=member_id, hospital=hospital).select_related("user").first()
        if not member:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team member not found")
        if member.status != TeamMemberStatus.ACCEPTED or not member.user:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Team member has not accepted the invitation yet")
        if member.role == TeamRole.ADMIN:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot reset password for an admin")

        token = secrets.token_urlsafe(32)
        redis = await get_redis()
        await redis.setex(
            f"{RESET_TOKEN_PREFIX}{token}",
            settings.INVITE_EXPIRE_HOURS * 3600,
            json.dumps({"member_id": str(member.id), "email": member.email}),
        )

        reset_url = f"{settings.FRONTEND_URL}/set-password?token={token}"
        send_password_reset_email_task.delay(member.email, reset_url)

        return {"member": member}
    
    async def get_member(self, hospital: Hospital, member_id: UUID) -> TeamMember:
        member = await TeamMember.filter(id=member_id, hospital=hospital).select_related("user").first()
        if not member:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team member not found")
        return member


team_member_service = TeamMemberService()
