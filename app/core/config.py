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
    )


settings = get_settings()
