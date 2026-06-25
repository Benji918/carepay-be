import base64
import logging
import hvac
from hvac.exceptions import Forbidden
from app.core.config import Settings

logger = logging.getLogger(__name__)

AGENT_TOKEN_PATH = "/tmp/vault-agent-token"

settings = Settings()


class VaultService:
    def __init__(self):
        if settings.APP_ENV == "dev":
            self.client = None
            return
        self.client = self._build_client()

    def _build_client(self) -> hvac.Client:
        client = hvac.Client(url=settings.VAULT_AGENT_URL)
        if not client.is_authenticated():
            token = self._read_agent_token()
            if token:
                client.token = token
            else:
                raise RuntimeError("Vault Agent unreachable and no token sink found")
        return client

    def _read_agent_token(self) -> str | None:
        try:
            with open(AGENT_TOKEN_PATH) as f:
                return f.read().strip()
        except FileNotFoundError:
            return None


    def _refresh_client(self):
        self.client = self._build_client()

    def encrypt(self, value: str) -> str:
        b64 = base64.b64encode(value.encode()).decode()
        try:
            result = self.client.secrets.transit.encrypt_data(name="carepay-key", plaintext=b64)
            return result["data"]["ciphertext"]
        except Forbidden:
            self._refresh_client()
            result = self.client.secrets.transit.encrypt_data(name="carepay-key", plaintext=b64)
            return result["data"]["ciphertext"]

    def decrypt(self, ciphertext: str) -> str:
        try:
            result = self.client.secrets.transit.decrypt_data(name="carepay-key", ciphertext=ciphertext)
            return base64.b64decode(result["data"]["plaintext"]).decode()
        except Forbidden:
            self._refresh_client()
            result = self.client.secrets.transit.decrypt_data(name="carepay-key", ciphertext=ciphertext)
            return base64.b64decode(result["data"]["plaintext"]).decode()

    def store_nomba_credentials(self, hospital_id: str, client_id: str, client_secret: str):
        self.client.secrets.kv.v2.create_or_update_secret(
            mount_point="secret",
            path=f"nomba/{hospital_id}",
            secret={
                "client_id": self.encrypt(client_id),
                "client_secret": self.encrypt(client_secret),
                "refresh_token": "",
            },
        )

    def get_nomba_credentials(self, hospital_id: str) -> dict:
        try:
            result = self.client.secrets.kv.v2.read_secret_version(
                mount_point="secret", path=f"nomba/{hospital_id}"
            )
        except Forbidden:
            self._refresh_client()
            result = self.client.secrets.kv.v2.read_secret_version(
                mount_point="secret", path=f"nomba/{hospital_id}"
            )
        secret = result["data"]["data"]
        refresh_token = secret["refresh_token"]
        return {
            "client_id": self.decrypt(secret["client_id"]),
            "client_secret": self.decrypt(secret["client_secret"]),
            "refresh_token": self.decrypt(refresh_token) if refresh_token else "",
        }

    def update_nomba_refresh_token(self, hospital_id: str, refresh_token: str):
        current = self.get_nomba_credentials(hospital_id)
        self.client.secrets.kv.v2.create_or_update_secret(
            mount_point="secret",
            path=f"nomba/{hospital_id}",
            secret={
                "client_id": self.encrypt(current["client_id"]),
                "client_secret": self.encrypt(current["client_secret"]),
                "refresh_token": self.encrypt(refresh_token),
            },
        )
