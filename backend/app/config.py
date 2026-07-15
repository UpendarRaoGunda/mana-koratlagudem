from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    mongodb_uri: str
    mongodb_db: str
    jwt_secret: str
    jwt_expire_days: int
    public_base_url: str
    allowed_origins: list[str]
    max_media_bytes: int
    mongo_mock: bool


def get_settings() -> Settings:
    origins = [item.strip() for item in os.getenv("ALLOWED_ORIGINS", "*").split(",") if item.strip()]
    return Settings(
        mongodb_uri=os.getenv("MONGODB_URI", "").strip(),
        mongodb_db=os.getenv("MONGODB_DB", "mana_koratlagudem").strip(),
        jwt_secret=os.getenv("JWT_SECRET", "local-development-secret-change-before-deploy").strip(),
        jwt_expire_days=int(os.getenv("JWT_EXPIRE_DAYS", "30")),
        public_base_url=os.getenv("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/"),
        allowed_origins=origins or ["*"],
        max_media_bytes=int(os.getenv("MAX_MEDIA_BYTES", str(10 * 1024 * 1024))),
        mongo_mock=os.getenv("MONGO_MOCK", "0") == "1",
    )

