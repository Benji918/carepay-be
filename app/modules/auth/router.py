from fastapi import APIRouter, Depends
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.auth.schemas import UserLogin, TokenResponse, UserResponse
from app.modules.team_members.models import TeamMember

router = APIRouter(prefix="/auth", tags=["auth"])
auth_service = AuthService()

@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin):
    user = await auth_service.login(data)
    token = auth_service.create_access_token(str(user.id), user.role)
    member = await TeamMember.get_or_none(user=user, status="accepted")
    requires_password_set = member is not None and not member.password_set
    return TokenResponse(access_token=token, requires_password_set=requires_password_set)


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(auth_service.get_current_user)):
    return current_user
