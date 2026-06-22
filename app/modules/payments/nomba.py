import httpx
import logging
from app.core.config import Settings
from app.core.redis import get_redis
from app.core.vault import VaultService
from app.modules.hospitals.models import Hospital

logger = logging.getLogger(__name__)
settings=Settings()
vault = VaultService()

NOMBA_BASE_URL = settings.NOMBA_BASE_URL
NOMBA_TOKEN_URL = f"{NOMBA_BASE_URL}/v1/auth/token/issue"
NOMBA_REFRESH_URL = f"{NOMBA_BASE_URL}/v1/auth/token/refresh"
NOMBA_REVOKE_URL = f"{NOMBA_BASE_URL}/v1/auth/token/revoke"
ACCESS_TOKEN_TTL = 1500


class NombaAuthService:

    async def get_access_token(self, hospital: Hospital) -> str:
        redis = await get_redis()
        cache_key = f"nomba:access_token:{hospital.id}"

        cached = await redis.get(cache_key)
        if cached:
            return cached.decode()

        creds = vault.get_nomba_credentials(str(hospital.id))
        refresh_token = creds.get("refresh_token", "")

        if refresh_token:
            try:
                return await self._refresh_access_token(hospital, refresh_token)
            except Exception as e:
                logger.warning("Refresh token failed for hospital %s: %s. Falling back to full re-auth.", hospital.id, e)

        return await self._issue_token(hospital)

    async def _issue_token(self, hospital: Hospital) -> str:
        creds = vault.get_nomba_credentials(str(hospital.id))
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                NOMBA_TOKEN_URL,
                headers={"accountId": hospital.nomba_account_id, "Content-Type": "application/json"},
                json={
                    "grant_type": "client_credentials",
                    "client_id": creds["client_id"],
                    "client_secret": creds["client_secret"],
                },
            )
            response.raise_for_status()
            data = response.json()["data"]

        await self._persist_tokens(hospital, data)
        return data["access_token"]

    async def _refresh_access_token(self, hospital: Hospital, refresh_token: str) -> str:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                NOMBA_REFRESH_URL,
                headers={"accountId": hospital.nomba_account_id, "Content-Type": "application/json"},
                json={"grant_type": "refresh_token", "refresh_token": refresh_token},
            )
            response.raise_for_status()
            data = response.json()["data"]

        await self._persist_tokens(hospital, data)
        return data["access_token"]

    async def _persist_tokens(self, hospital: Hospital, data: dict):
        redis = await get_redis()
        await redis.setex(f"nomba:access_token:{hospital.id}", ACCESS_TOKEN_TTL, data["access_token"])

        vault.update_nomba_refresh_token(str(hospital.id), data["refresh_token"])

    async def revoke_token(self, hospital: Hospital, access_token: str):
        creds = vault.get_nomba_credentials(str(hospital.id))
        async with httpx.AsyncClient(timeout=30.0) as client:
            await client.post(
                NOMBA_REVOKE_URL,
                headers={"accountId": hospital.nomba_account_id, "Content-Type": "application/json"},
                json={"clientId": creds["client_id"], "access_token": access_token},
            )
        redis = await get_redis()
        await redis.delete(f"nomba:access_token:{hospital.id}")


__all__ = ['NombaAuthService']
