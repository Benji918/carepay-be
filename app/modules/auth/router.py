from fastapi import APIRouter, Depends
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.auth.schemas import UserLogin, TokenResponse, UserResponse, RefreshRequest
from app.modules.team_members.models import TeamMember

router = APIRouter(prefix="/auth", tags=["auth"])
auth_service = AuthService()

@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin):
    user = await auth_service.login(data)
    access_token = auth_service.create_access_token(str(user.id), user.role)
    refresh_token, _ = auth_service.create_refresh_token(str(user.id))
    member = await TeamMember.get_or_none(user=user, status="accepted")
    requires_password_set = member is not None and not member.password_set
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, requires_password_set=requires_password_set)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(data: RefreshRequest):
    result = await auth_service.refresh_tokens(data.refresh_token)
    return TokenResponse(access_token=result["access_token"], refresh_token=result["refresh_token"])


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(auth_service.get_current_user)):
    return current_user
