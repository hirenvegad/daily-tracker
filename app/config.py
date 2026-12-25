import secrets
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    database_url: str = f"sqlite:///{BASE_DIR / 'tracker.db'}"
    secret_key: str = secrets.token_urlsafe(32)
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 14  # 14 days
    # Comma-separated list, e.g. "https://myapp.fly.dev,capacitor://localhost,http://localhost"
    # capacitor://localhost / http://localhost cover requests from the packaged Android app.
    # Explicit validation_alias so the env var is TRACKER_CORS_ORIGINS (not
    # TRACKER_CORS_ORIGINS_RAW, which env_prefix + the field name would otherwise produce).
    cors_origins_raw: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        validation_alias="TRACKER_CORS_ORIGINS",
    )

    model_config = SettingsConfigDict(env_file=".env", env_prefix="TRACKER_")

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]


settings = Settings()
