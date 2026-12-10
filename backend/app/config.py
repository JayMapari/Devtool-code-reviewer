from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite:///./reviewer.db"
    redis_url: str = "redis://localhost:6379/0"
    github_app_id: str = ""
    github_app_private_key: str = ""
    github_webhook_secret: str = ""
    github_client_id: str = ""
    github_client_secret: str = ""
    github_oauth_callback_url: str = "http://localhost:8000/auth/callback"
    session_secret: str = "development-only-change-me"
    openai_api_key: str = ""
    openai_model: str = "gpt-6.2-sol"
    frontend_origin: str = "http://localhost:5173"

    @model_validator(mode="after")
    def require_production_secrets(self):
        if self.app_env == "production":
            required = {
                "DATABASE_URL": self.database_url,
                "GITHUB_APP_ID": self.github_app_id,
                "GITHUB_APP_PRIVATE_KEY": self.github_app_private_key,
                "GITHUB_WEBHOOK_SECRET": self.github_webhook_secret,
                "GITHUB_CLIENT_ID": self.github_client_id,
                "GITHUB_CLIENT_SECRET": self.github_client_secret,
                "SESSION_SECRET": self.session_secret,
                "OPENAI_API_KEY": self.openai_api_key,
            }
            missing = [
                key
                for key, value in required.items()
                if not value or value == "development-only-change-me"
            ]
            if missing:
                raise ValueError(f"Production configuration is missing: {', '.join(missing)}")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
