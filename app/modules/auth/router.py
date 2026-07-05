from app.modules.team_members.models import TeamRole
from fastapi import APIRouter, Depends
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.auth.schemas import UserLogin, TokenResponse, UserResponse, UserUpdate, RefreshRequest, PasswordResetRequest, PasswordResetResponse, LogoutRequest

router = APIRouter(prefix="/auth", tags=["auth"])
auth_service = AuthService()

@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin):
    user = await auth_service.login(data)
    access_token, _ = auth_service.create_access_token(str(user.id), user.role)
    refresh_token, _ = auth_service.create_refresh_token(str(user.id), user.role)

    member = next(iter(user.team_memberships), None) if user.team_memberships else None
    hospital = user.hospital
    requires_password_set = member is not None and not member.password_set
    team_invite_accepted = member is not None
    nomba_onboarded = hospital.nomba_onboarded if hospital else (member.hospital.nomba_onboarded if member else False)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        role=user.role,
        requires_password_set=requires_password_set,
        nomba_onboarded=nomba_onboarded,
        team_invite_accepted=team_invite_accepted,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(data: RefreshRequest):
    result = await auth_service.refresh_tokens(data.refresh_token)
    return TokenResponse(access_token=result["access_token"], refresh_token=result["refresh_token"])


@router.post("/logout", status_code=204)
async def logout(data: LogoutRequest, current_user: User = Depends(auth_service.get_current_user),):
    await auth_service.logout(data.access_token, data.refresh_token)


@router.post("/reset-password", response_model=PasswordResetResponse, status_code=200)
async def reset_password(
    data: PasswordResetRequest,
    current_user: User = Depends(auth_service.get_current_user),
):
    await auth_service.reset_password(current_user, data.current_password, data.new_password)
    return PasswordResetResponse(message="Password reset successfully")


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(auth_service.get_current_user)):
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_me(
    data: UserUpdate,
    current_user: User = Depends(auth_service.get_current_user),
):
    return await auth_service.update_user(current_user, data)
