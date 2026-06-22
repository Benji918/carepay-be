from fastapi import APIRouter, Depends
from app.modules.auth.models import User
from app.modules.auth.service import AuthService
from app.modules.auth.schemas import UserRegister, UserLogin, TokenResponse, UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])
auth_service = AuthService()

# @router.post("/register", response_model=UserResponse, status_code=201)
# async def register(data: UserRegister):
#     user = await auth_service.register(data)
#     return user


@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin):
    user = await auth_service.login(data)
    token = auth_service.create_access_token(str(user.id), user.role)
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(auth_service.get_current_user)):
    return current_user
