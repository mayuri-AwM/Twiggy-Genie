from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[1] / ".env", extra="ignore")
    google_client_id: str = ""
    google_client_secret: SecretStr | None = None
    frontend_origin: str = "http://localhost:5173"
    database_url: SecretStr | None = None
    jwt_secret: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    unsplash_access_key: SecretStr | None = None
    eval_api_key: SecretStr | None = None
    gemini_user_rpm: int = 24
    gemini_global_rpm: int = 120
    gemini_global_daily: int = 1500
    llm_model: str = ""
    mcp_public_url: str = "http://localhost:8000/mcp"
