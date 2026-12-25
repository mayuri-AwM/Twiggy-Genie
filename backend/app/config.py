from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[1] / ".env")
    frontend_origin: str = "http://localhost:5173"
    database_url: SecretStr | None = None
    jwt_secret: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    unsplash_access_key: SecretStr | None = None
    llm_model: str = ""
    mcp_public_url: str = "http://localhost:8000/mcp"
