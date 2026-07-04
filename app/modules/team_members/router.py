from app.modules.auth.models import UserRole
from fastapi import APIRouter, Depends, Form, Query
from uuid import UUID
from app.modules.auth.models import User
from app.modules.auth.service import AuthService, rbac
from app.modules.hospitals.models import Hospital
from app.modules.team_members.service import team_member_service
from app.modules.team_members.schemas import TeamMemberUpdate, TeamMemberResponse, TeamMemberListResponse, TeamMemberInviteAcceptRequest, InviteAcceptResponse, SetPasswordResponse, TeamMemberResetPasswordResponse
from app.core.validators import verify_email_domain
from app.modules.patients.models import WardType

router = APIRouter(prefix="/team", tags=["team"])
auth_service = AuthService()


@router.post("/invite", response_model=TeamMemberResponse, status_code=202)
async def invite(
    email: str = Form(...),
    ward: WardType = Form(...),
    hospital: Hospital = Depends(rbac.require_hospital_admin),
    current_user: User = Depends(auth_service.get_current_user),
):
    verify_email_domain(email)
    return await team_member_service.invite(hospital, ward, current_user.name or current_user.email, email)


@router.post("/accept", response_model=InviteAcceptResponse)
async def accept_invite(
    token: str = Form(...),
    name: str = Form(...),
    phone_number: str = Form(...),
):
    data = TeamMemberInviteAcceptRequest(name=name, phone_number=phone_number)
    result = await team_member_service.accept_invite(token, data)
    access_token, _ = auth_service.create_access_token(str(result["member"].user_id), UserRole.CLERK)
    return InviteAcceptResponse(
        message="Invitation accepted successfully",
        email=result["member"].email,
        access_token=access_token,
    )




@router.post("/set-password", response_model=SetPasswordResponse)
async def set_password(
    new_password: str = Form(...),
    confirm_password: str = Form(...),
    current_user: User = Depends(auth_service.get_current_user),
):
    result = await team_member_service.set_password(current_user, new_password, confirm_password)
    return SetPasswordResponse(
        member=result["member"],
        access_token=result["access_token"],
        refresh_token=result["refresh_token"],
    )


@router.get("/members", response_model=TeamMemberListResponse)
async def list_members(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    return await team_member_service.list_members(hospital, page, limit)


@router.get("/members/{member_id}", response_model=TeamMemberResponse)
async def get_member(
    member_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    return await team_member_service.get_member(hospital, member_id)

@router.patch("/members/{member_id}", response_model=TeamMemberResponse)
async def update_member(
    member_id: UUID,
    data: TeamMemberUpdate,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    return await team_member_service.update_member(hospital, member_id, data)


@router.delete("/members/{member_id}", status_code=204)
async def remove_member(
    member_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    await team_member_service.remove_member(hospital, member_id)


@router.post("/members/{member_id}/reset-password", response_model=TeamMemberResetPasswordResponse)
async def reset_member_password(
    member_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    result = await team_member_service.reset_member_password(hospital, member_id)
    return TeamMemberResetPasswordResponse(
        message="Password reset email has been sent to the team member.",
        email=result["member"].email,
    )
