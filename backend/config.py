"""App settings loaded from backend/.env. Secrets are SecretStr so they never print or log."""
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent / ".env"


class Settings(BaseSettings):
    app_name: str = "Goldline MVP"
    tomtom_api_key: SecretStr | None = None
    graphhopper_url: str = "http://localhost:8989"
    # Frontend dev server origins allowed to call the API (Vite default port).
    cors_origins: list[str] = ["http://localhost:5173"]
    # Base of the family link in logged SMS (S8.1); set PUBLIC_URL in .env for a phone on the LAN.
    public_url: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
