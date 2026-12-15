"""Application configuration loaded from backend/.env via pydantic-settings."""

from __future__ import annotations

import logging
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"

if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE, override=False)

_logger = logging.getLogger("payguard.config")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE) if ENV_FILE.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "PayGuard"
    APP_ENV: Literal["development", "test", "staging", "production"] = "development"
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000

    MONGODB_URI: str = ""
    MONGODB_DATABASE: str = "payguard_db"
    MONGODB_TEST_DATABASE: str = "payguard_db_test"

    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    ACCESS_TOKEN_REMEMBER_MINUTES: int = 720

    FRONTEND_ORIGIN: str = "http://localhost:5173"
    MODEL_DIRECTORY: str = "./models"
    UPLOAD_DIRECTORY: str = "./uploads"
    MAX_UPLOAD_MB: int = 25
    MAX_UPLOAD_ROWS: int = 200000
    DISPLAY_TIMEZONE: str = "Asia/Kolkata"
    LOG_LEVEL: str = "INFO"

    LOGIN_RATE_LIMIT_ATTEMPTS: int = 5
    LOGIN_RATE_LIMIT_WINDOW_MINUTES: int = 15
    REGISTER_RATE_LIMIT_ATTEMPTS: int = 5
    REGISTER_RATE_LIMIT_WINDOW_MINUTES: int = 15

    CREDENTIAL_ENCRYPTION_KEY: str = ""
    GATEWAY_SYNC_INTERVAL_SECONDS: int = 60
    GATEWAY_BACKFILL_DAYS: int = 90

    SIMULATOR_AUTOSTART: bool = False
    SIMULATOR_BASE_RATE_PER_MIN: int = 60
    SIMULATOR_MAX_DOCS: int = 20000

    SEED_PASSWORD_ADMIN: str = ""
    SEED_PASSWORD_COMPANY: str = ""

    APP_VERSION: str = "1.0.0"
    MAX_REQUEST_BODY_BYTES: int = Field(default=30 * 1024 * 1024)

    @model_validator(mode="after")
    def _validate_jwt_secret(self) -> Settings:
        if not self.JWT_SECRET or not self.JWT_SECRET.strip():
            if self.APP_ENV in ("development", "test"):
                _logger.warning(
                    "JWT_SECRET is missing in %s mode; generating an ephemeral secret for this process.",
                    self.APP_ENV,
                )
                self.JWT_SECRET = secrets.token_urlsafe(48)
            else:
                raise RuntimeError(
                    f"JWT_SECRET must be set when APP_ENV={self.APP_ENV!r}. Refusing to start."
                )
        return self

    @property
    def model_dir_path(self) -> Path:
        p = Path(self.MODEL_DIRECTORY)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @property
    def upload_dir_path(self) -> Path:
        p = Path(self.UPLOAD_DIRECTORY)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
