import base64
import logging
import hvac
from hvac.exceptions import VaultError, InvalidPath, Forbidden
from app.core.config import settings

logger = logging.getLogger(__name__)


class VaultService:
    """
    VaultService using Vault Agent as a proxy.

    The Vault Agent (running at VAULT_AGENT_URL) handles:
      - AppRole authentication
      - Token renewal/rotation
      - Caching

    This service never holds a static token — the agent injects
    auth headers automatically on every request.
    """

    AGENT_TOKEN_PATH = "/tmp/vault-agent-token"

    def __init__(self):
        self.client = self._build_client()

    def _build_client(self) -> hvac.Client:
        """
        Build an hvac client pointed at the Vault Agent listener.
        Falls back to reading the agent token sink file if a token is needed.
        """
        client = hvac.Client(
            url=settings.VAULT_AGENT_URL,
        )

        if not client.is_authenticated():
            token = self._read_agent_token()
            if token:
                client.token = token
            else:
                raise RuntimeError(
                    "Vault Agent is not reachable and no token sink file found. "
                    "Ensure vault agent is running at VAULT_AGENT_URL."
                )

        return client

    def _read_agent_token(self) -> str | None:
        """Read the latest token written by Vault Agent to the sink file."""
        try:
            with open(self.AGENT_TOKEN_PATH, "r") as f:
                return f.read().strip()
        except FileNotFoundError:
            logger.warning("Vault Agent token sink file not found at %s", self.AGENT_TOKEN_PATH)
            return None

    def _refresh_client(self):
        """Re-build the client — called when a token has expired or a 403 is hit."""
        logger.info("Refreshing Vault client from agent token sink...")
        self.client = self._build_client()

    # -------------------------------------------------------------------------
    # Transit — Encrypt / Decrypt
    # -------------------------------------------------------------------------

    def encrypt(self, value: str) -> str:
        """
        Encrypt a plaintext string using the carepay-key transit key.
        Returns the Vault ciphertext string (vault:v1:...).
        """
        # Vault transit requires base64-encoded plaintext
        b64_plaintext = base64.b64encode(value.encode()).decode()

        try:
            result = self.client.secrets.transit.encrypt_data(
                name="carepay-key",
                plaintext=b64_plaintext,
            )
            return result["data"]["ciphertext"]

        except Forbidden:
            logger.warning("Forbidden on encrypt — refreshing client and retrying...")
            self._refresh_client()
            result = self.client.secrets.transit.encrypt_data(
                name="carepay-key",
                plaintext=b64_plaintext,
            )
            return result["data"]["ciphertext"]

        except VaultError as e:
            logger.error("Vault encrypt error: %s", e)
            raise

    def decrypt(self, ciphertext: str) -> str:
        """
        Decrypt a Vault ciphertext string (vault:v1:...).
        Returns the original plaintext string.
        """
        try:
            result = self.client.secrets.transit.decrypt_data(
                name="carepay-key",
                ciphertext=ciphertext,
            )
            # Vault returns base64-encoded plaintext — decode it back
            return base64.b64decode(result["data"]["plaintext"]).decode()

        except Forbidden:
            logger.warning("Forbidden on decrypt — refreshing client and retrying...")
            self._refresh_client()
            result = self.client.secrets.transit.decrypt_data(
                name="carepay-key",
                ciphertext=ciphertext,
            )
            return base64.b64decode(result["data"]["plaintext"]).decode()

        except VaultError as e:
            logger.error("Vault decrypt error: %s", e)
            raise

    # -------------------------------------------------------------------------
    # KV Secrets
    # -------------------------------------------------------------------------

    def get_secret(self, user_id: str) -> str:
        """
        Read an api_key from the KV v2 store at secret/data/nomba/<user_id>.
        """
        try:
            result = self.client.secrets.kv.v2.read_secret_version(
                mount_point="secret",
                path=f"nomba/{user_id}",
            )
            return result["data"]["data"]["api_key"]

        except InvalidPath:
            logger.error("Secret not found for user_id: %s", user_id)
            raise

        except Forbidden:
            logger.warning("Forbidden on get_secret — refreshing client and retrying...")
            self._refresh_client()
            result = self.client.secrets.kv.v2.read_secret_version(
                mount_point="secret",
                path=f"nomba/{user_id}",
            )
            return result["data"]["data"]["api_key"]

        except VaultError as e:
            logger.error("Vault get_secret error: %s", e)
            raise
    
    def save_secret(
        self,
        user_id: str,
        secret: str
    ):

        try:

            self.client.secrets.kv.v2.create_or_update_secret_version(
                mount_point="secret",
                path=f"nomba/{user_id}",
                secret={"api_key": secret}
            )
        except VaultError as e:
            logger.error("Vault save_secret error: %s", e)
            raise