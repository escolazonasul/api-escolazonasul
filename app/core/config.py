from dataclasses import dataclass
from functools import lru_cache
from os import getenv
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env", encoding="utf-8-sig")


@dataclass(frozen=True)
class Settings:
    mongo_uri: str


@lru_cache
def get_settings() -> Settings:
    return Settings(
        mongo_uri=getenv("MONGO_URI", ""),
    )
