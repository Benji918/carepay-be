from fastapi import APIRouter, Depends, Query
from uuid import UUID
from app.modules.auth.models import User
from app.modules.auth.service import AuthService, rbac
from app.modules.hospitals.models import Hospital
from app.modules.team_members.service import team_member_service
from app.modules.team_members.schemas import InviteCreate, InviteAccept, TeamMemberResponse, TeamMemberListResponse

router = APIRouter(prefix="/team", tags=["team"])
auth_service = AuthService()

@router.post("/invite", response_model=TeamMemberResponse, status_code=201)
async def invite(
    data: InviteCreate,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
    current_user: User = Depends(auth_service.get_current_user),
):
    return await team_member_service.invite(hospital, current_user.email, data.email, data.role)


@router.post("/accept", response_model=TeamMemberResponse)
async def accept_invite(
    data: InviteAccept,
    current_user: User = Depends(auth_service.get_current_user),
):
    return await team_member_service.accept_invite(data.token, current_user)


@router.get("/members", response_model=TeamMemberListResponse)
async def list_members(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    return await team_member_service.list_members(hospital, page, limit)


@router.delete("/members/{member_id}", status_code=204)
async def remove_member(
    member_id: UUID,
    hospital: Hospital = Depends(rbac.require_hospital_admin),
):
    await team_member_service.remove_member(hospital, member_id)
