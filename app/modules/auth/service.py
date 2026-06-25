import logging
from datetime import datetime, timezone, timedelta
from uuid import UUID
from passlib.context import CryptContext
from jose import jwt, JWTError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.config import Settings
from app.modules.auth.models import User
from app.modules.auth.schemas import UserRegister, UserLogin

logger = logging.getLogger(__name__)

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

security = HTTPBearer()

settings = Settings()


class AuthService:

    @staticmethod
    def hash_password(password: str) -> str:
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(password: str, password_hash: str) -> bool:
        return pwd_context.verify(password, password_hash)

    @staticmethod
    def create_access_token(user_id: str, role: str) -> str:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        payload = {"sub": user_id, "role": role, "exp": expire}
        return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

    @staticmethod
    def decode_token(token: str) -> dict:
        try:
            return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        except JWTError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    async def register(self, data: UserRegister) -> User:
        existing = await User.filter(email=data.email).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        user = await User.create(
            email=data.email,
            password_hash=self.hash_password(data.password),
            role=data.role,
        )
        return user

    async def login(self, data: UserLogin) -> User:
        user = await User.filter(email=data.email).first()
        if not user or not self.verify_password(data.password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")
        return user

    @staticmethod
    async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> User:
        payload = AuthService.decode_token(credentials.credentials)
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")
        user = await User.get_or_none(id=UUID(user_id))
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
        return user


class RBAC:

    @staticmethod
    async def require_hospital_admin(current_user: User = Depends(AuthService.get_current_user)):
        from app.modules.hospitals.models import Hospital
        hospital = await Hospital.get_or_none(user=current_user)
        if hospital:
            return hospital
        from app.modules.team_members.models import TeamMember
        member = await TeamMember.get_or_none(user=current_user, status="accepted").select_related("hospital")
        if member and member.role == "admin":
            return member.hospital
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")

    @staticmethod
    async def require_hospital_access(current_user: User = Depends(AuthService.get_current_user)):
        from app.modules.hospitals.models import Hospital
        hospital = await Hospital.get_or_none(user=current_user)
        if hospital:
            return hospital
        from app.modules.team_members.models import TeamMember
        member = await TeamMember.get_or_none(user=current_user, status="accepted").select_related("hospital")
        if member:
            return member.hospital
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Hospital access required")


auth_service = AuthService()
rbac = RBAC()

__all__ = ['AuthService', 'RBAC', 'auth_service', 'rbac']
