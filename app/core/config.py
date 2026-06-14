"""Configurações da aplicação carregadas por variáveis de ambiente."""

from dataclasses import dataclass
from functools import lru_cache
from os import getenv
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env", encoding="utf-8-sig")


@dataclass(frozen=True)
class Settings:
    """Representa as configurações necessárias para inicializar a API."""

    mongo_uri: str
    mongo_db_name: str = "escola_data"
    app_name: str = "Sistema de Gestão para Creches Comunitárias"
    app_version: str = "0.1.0"
    auth_secret_key: str = "dev-secret-change-me"
    access_token_expire_minutes: int = 60
    email_provider: str = "smtp"
    email_from: str = ""
    email_from_name: str = "Escola Zona Sul"
    brevo_api_key: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    validation_code_expire_minutes: int = 15


def _getenv_int(name: str, default: int) -> int:
    """Le uma variavel de ambiente inteira com fallback seguro."""

    try:
        return int(getenv(name, str(default)).strip())
    except ValueError:
        return default


def _getenv_bool(name: str, default: bool) -> bool:
    """Le uma variavel booleana usando valores comuns de .env."""

    value = getenv(name)
    if value is None:
        return default

    return value.strip().lower() in {"1", "true", "yes", "sim", "on"}


@lru_cache
def get_settings() -> Settings:
    """Retorna as configurações cacheadas da aplicação."""

    return Settings(
        mongo_uri=getenv("MONGO_URI", "").strip(),
        mongo_db_name=getenv("MONGO_DB_NAME", "escola_data").strip() or "escola_data",
        app_name=getenv(
            "APP_NAME",
            "Sistema de Gestão para Creches Comunitárias",
        ).strip(),
        app_version=getenv("APP_VERSION", "0.1.0").strip(),
        auth_secret_key=getenv("AUTH_SECRET_KEY", "dev-secret-change-me").strip()
        or "dev-secret-change-me",
        access_token_expire_minutes=_getenv_int("ACCESS_TOKEN_EXPIRE_MINUTES", 60),
        email_provider=getenv("EMAIL_PROVIDER", "smtp").strip().lower() or "smtp",
        email_from=getenv("EMAIL_FROM", "").strip(),
        email_from_name=getenv("EMAIL_FROM_NAME", "Escola Zona Sul").strip()
        or "Escola Zona Sul",
        brevo_api_key=getenv("BREVO_API_KEY", "").strip(),
        smtp_host=getenv("SMTP_HOST", "").strip(),
        smtp_port=_getenv_int("SMTP_PORT", 587),
        smtp_username=getenv("SMTP_USERNAME", "").strip(),
        smtp_password=getenv("SMTP_PASSWORD", "").strip(),
        smtp_use_tls=_getenv_bool("SMTP_USE_TLS", True),
        validation_code_expire_minutes=_getenv_int(
            "VALIDATION_CODE_EXPIRE_MINUTES",
            15,
        ),
    )


settings = get_settings()
