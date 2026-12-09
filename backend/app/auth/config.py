from typing import Literal
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import Settings

_LOCAL_ORIGINS = [
    f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (5173, 8000, 8501)
]
_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _is_origin(value: str, *, https_only: bool) -> bool:
    try:
        url = urlsplit(value)
        # Reading port also rejects malformed port syntax.
        _ = url.port
        return (
            url.scheme in ({"https"} if https_only else {"http", "https"})
            and bool(url.hostname)
            and url.username is None
            and url.password is None
            and value == f"{url.scheme}://{url.netloc}"
            and url.netloc == url.netloc.lower()
            and not any(char.isspace() or char in "*\\%" for char in value)
        )
    except ValueError:
        return False


class AuthSettings(BaseSettings):
    model_config = SettingsConfigDict(**Settings.model_config, hide_input_in_errors=True)

    ENV: str = "development"
    AUTH_DATABASE_URL: SecretStr | None = None
    AUTH_SECRET_KEY: SecretStr | None = None
    AUTH_EMAIL_OUTBOX_KEY: SecretStr | None = None
    AUTH_JWT_ISSUER: str = "dsa-document-assistant"
    AUTH_JWT_AUDIENCE: str = "dsa-account-api"
    AUTH_CORS_ORIGINS: list[str] = Field(default_factory=list)
    AUTH_APP_URL: str = "http://127.0.0.1:5173"
    AUTH_COOKIE_SECURE: bool = True
    AUTH_COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    AUTH_SMTP_HOST: str = ""
    AUTH_SMTP_PORT: int = Field(587, ge=1, le=65535)
    AUTH_SMTP_MODE: Literal["starttls", "tls", "plain"] = "starttls"
    AUTH_SMTP_FROM: str = ""
    AUTH_SMTP_USERNAME: str = ""
    AUTH_SMTP_PASSWORD: SecretStr | None = None
    AUTH_SMTP_TIMEOUT: float = Field(10, gt=0, le=30)

    @property
    def protected_environment(self) -> bool:
        return self.ENV.strip().casefold() not in {"development", "test"}

    @property
    def docker_local(self) -> bool:
        return self.ENV.strip().casefold() == "docker-local"

    @property
    def enabled(self) -> bool:
        return self.protected_environment or bool(self.AUTH_DATABASE_URL or self.AUTH_SECRET_KEY)

    @property
    def origins(self) -> list[str]:
        origins = self.AUTH_CORS_ORIGINS
        if not origins and not self.protected_environment:
            origins = _LOCAL_ORIGINS
        https_only = self.protected_environment and not self.docker_local
        if not origins or any(not _is_origin(origin, https_only=https_only) for origin in origins):
            raise RuntimeError("AUTH_CORS_ORIGINS must contain exact origins (HTTPS in production)")
        if self.docker_local and any(urlsplit(origin).hostname not in _LOOPBACK_HOSTS for origin in origins):
            raise RuntimeError("docker-local AUTH_CORS_ORIGINS must use loopback hosts")
        return origins

    @property
    def signing_key(self) -> bytes:
        raw_key = self.AUTH_SECRET_KEY.get_secret_value() if self.AUTH_SECRET_KEY else ""
        try:
            key = bytes.fromhex(raw_key)
        except ValueError:
            key = b""
        if len(raw_key) != 64 or len(key) != 32 or len(set(key)) < 8:
            raise RuntimeError("AUTH_SECRET_KEY must be a random 32-byte key encoded as 64 hex digits")
        return key

    def validate_runtime(self) -> None:
        origins = self.origins
        if not self.enabled:
            return
        _ = self.signing_key
        if not self.AUTH_DATABASE_URL:
            raise RuntimeError("AUTH_DATABASE_URL is required")
        self.outbox_cipher()
        if not self.AUTH_JWT_ISSUER.strip() or not self.AUTH_JWT_AUDIENCE.strip():
            raise RuntimeError("JWT issuer and audience must be configured")
        if self.AUTH_APP_URL not in origins:
            raise RuntimeError("AUTH_APP_URL must be an origin in AUTH_CORS_ORIGINS")
        production_transport = self.protected_environment and not self.docker_local
        if not self.AUTH_COOKIE_SECURE and (production_transport or self.AUTH_COOKIE_SAMESITE == "none"):
            raise RuntimeError("Secure cookies are required in production and for SameSite=None")
        if not self.AUTH_SMTP_HOST.strip() or not self.AUTH_SMTP_FROM.strip():
            raise RuntimeError("AUTH_SMTP_HOST and AUTH_SMTP_FROM are required")
        smtp_password = bool(self.AUTH_SMTP_PASSWORD and self.AUTH_SMTP_PASSWORD.get_secret_value())
        if bool(self.AUTH_SMTP_USERNAME) != smtp_password:
            raise RuntimeError("Set both SMTP username and password when authenticating")
        if self.AUTH_SMTP_MODE == "plain" and (production_transport or smtp_password):
            raise RuntimeError("SMTP TLS is required in production and when authenticating")
        if self.docker_local and self.AUTH_SMTP_MODE == "plain" and self.AUTH_SMTP_HOST != "mailpit":
            raise RuntimeError("docker-local plain SMTP is only supported for the Mailpit service")
        if production_transport and not smtp_password:
            raise RuntimeError("SMTP credentials are required in production")

    def outbox_cipher(self) -> Fernet:
        value = self.AUTH_EMAIL_OUTBOX_KEY.get_secret_value() if self.AUTH_EMAIL_OUTBOX_KEY else ""
        try:
            return Fernet(value)
        except (TypeError, ValueError):
            raise RuntimeError("AUTH_EMAIL_OUTBOX_KEY must contain a Fernet key") from None
