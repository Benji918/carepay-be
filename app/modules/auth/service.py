import secrets
import logging
from datetime import datetime, timezone, timedelta
from uuid import UUID
from passlib.context import CryptContext
from jose import jwt, JWTError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.config import Settings
from app.core.redis import get_redis
from app.modules.auth.models import User, BlacklistedToken
from app.modules.auth.schemas import UserRegister, UserLogin, UserRole

logger = logging.getLogger(__name__)

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

security = HTTPBearer()

settings = Settings()

API_AUDIENCE = "carepay-api"
JWT_ISSUER = "carepay-be"
ACCESS_BLACKLIST_PREFIX = "access_blacklist:"
REFRESH_TOKEN_TTL = 60 * 60 * 24 * 7  # 7 days in seconds
VALID_ROLES = {"admin", "clerk"}


class AuthService:

    @staticmethod
    def hash_password(password: str) -> str:
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(password: str, password_hash: str) -> bool:
        return pwd_context.verify(password, password_hash)

    @staticmethod
    def create_access_token(user_id: str, role: str) -> tuple[str, str]:
        jti = secrets.token_urlsafe(16)
        now = datetime.now(timezone.utc)
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        payload = {
            "sub": user_id,
            "role": role,
            "jti": jti,
            "iat": now,
            "nbf": now,
            "iss": JWT_ISSUER,
            "aud": API_AUDIENCE,
            "exp": expire,
        }
        return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM), jti

    @staticmethod
    def create_refresh_token(user_id: str, role: str) -> tuple[str, str]:
        jti = secrets.token_urlsafe(16)
        now = datetime.now(timezone.utc)
        expire = now + timedelta(seconds=REFRESH_TOKEN_TTL)
        payload = {
            "sub": user_id,
            "role": role,
            "jti": jti,
            "iat": now,
            "nbf": now,
            "iss": JWT_ISSUER,
            "aud": API_AUDIENCE,
            "exp": expire,
        }
        return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM), jti

    @staticmethod
    def decode_token(token: str) -> dict:
        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET,
                algorithms=[settings.JWT_ALGORITHM],
                audience=API_AUDIENCE,
                issuer=JWT_ISSUER,
                options={"verify_aud": True},
            )
            if not payload.get("jti"):
                raise JWTError("Missing JWT ID")
            return payload
        except JWTError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    @staticmethod
    async def refresh_tokens(refresh_token: str) -> dict:
        payload = AuthService.decode_token(refresh_token)
        jti = payload.get("jti")
        user_id = payload.get("sub")

        if not jti or not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token payload")

        blacklisted = await BlacklistedToken.get_or_none(token=jti)
        if blacklisted:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has been revoked")

        user = await User.get_or_none(id=UUID(user_id))
        if not user or not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")

        exp = payload.get("exp")
        expires_at = datetime.fromtimestamp(exp, tz=timezone.utc) if exp else None
        await BlacklistedToken.create(token=jti, expires_at=expires_at)

        new_access, _ = AuthService.create_access_token(str(user.id), user.role)
        new_refresh, _ = AuthService.create_refresh_token(str(user.id), user.role)
        return {"access_token": new_access, "refresh_token": new_refresh}

    @staticmethod
    async def logout(access_token: str, refresh_token: str) -> None:
        access_payload = AuthService.decode_token(access_token)
        access_jti = access_payload.get("jti")
        access_exp = access_payload.get("exp")
        if access_jti and access_exp:
            redis = await get_redis()
            now = datetime.now(timezone.utc).timestamp()
            remaining_ttl = max(0, int(access_exp - now))
            if remaining_ttl > 0:
                await redis.setex(f"{ACCESS_BLACKLIST_PREFIX}{access_jti}", remaining_ttl, "1")

        refresh_payload = AuthService.decode_token(refresh_token)
        refresh_jti = refresh_payload.get("jti")
        if refresh_jti:
            refresh_exp = refresh_payload.get("exp")
            expires_at = datetime.fromtimestamp(refresh_exp, tz=timezone.utc) if refresh_exp else None
            existing = await BlacklistedToken.get_or_none(token=refresh_jti)
            if not existing:
                await BlacklistedToken.create(token=refresh_jti, expires_at=expires_at)

    @staticmethod
    def validate_role(role: str) -> str:
        if role not in VALID_ROLES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid role '{role}'. Must be one of: {', '.join(sorted(VALID_ROLES))}",
            )
        return role

    async def register(self, data: UserRegister) -> User:
        existing = await User.filter(email=data.email).first()
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        user = await User.create(
            email=data.email,
            password_hash=self.hash_password(data.password),
            role=self.validate_role(data.role),
        )
        return user

    async def login(self, data: UserLogin) -> User:
        from app.modules.team_members.models import TeamMember, TeamMemberStatus
        from tortoise.query_utils import Prefetch

        user = await User.filter(email=data.email) \
            .select_related('hospital') \
            .prefetch_related(
                Prefetch(
                    'team_memberships', 
                    queryset=TeamMember.filter(
                        email=data.email, 
                        status=TeamMemberStatus.ACCEPTED
                    ).select_related('hospital')
                )
            ).first()
        

        if not user or not self.verify_password(data.password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")

        if not user.hospital and not user.team_memberships:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User is not associated with any hospital",
            )

        return user

    async def update_user(self, user: User, data) -> User:
        if data.name is not None:
            user.name = data.name
        if data.phone_number is not None:
            user.phone_number = data.phone_number
        await user.save(update_fields=["name", "phone_number", "updated_at"])
        return user

    async def reset_password(self, user: User, current_password: str, new_password: str) -> None:
        if not self.verify_password(current_password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
        if len(new_password) < 8:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password must be at least 8 characters")

        user.password_hash = self.hash_password(new_password)
        await user.save(update_fields=["password_hash", "updated_at"])

        from app.modules.team_members.models import TeamMember
        member = await TeamMember.get_or_none(user=user, status="accepted")
        if member and not member.password_set:
            member.password_set = True
            await member.save(update_fields=["password_set", "updated_at"])

    @staticmethod
    async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> User:
        payload = AuthService.decode_token(credentials.credentials)
        user_id = payload.get("sub")
        jti = payload.get("jti")
        if not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")

        if jti:
            redis = await get_redis()
            blacklisted = await redis.get(f"{ACCESS_BLACKLIST_PREFIX}{jti}")
            if blacklisted:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has been revoked")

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
