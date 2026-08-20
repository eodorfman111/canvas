from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration.

    The Canvas token is server-side only and is never returned by any API route.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    canvas_base_url: str = "https://canvas.instructure.com"
    canvas_access_token: str = ""

    database_url: str = "sqlite:///./canvas_brief.db"

    sync_interval_minutes: int = 90
    enable_scheduler: bool = True

    # Local IANA timezone used for "today" boundaries and notification scheduling.
    timezone: str = "America/New_York"

    # Web push (VAPID). Generate with `python -m app.vapid_keys`.
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:admin@example.com"

    cors_origins: str = "http://localhost:3000"

    @property
    def canvas_api_root(self) -> str:
        return self.canvas_base_url.rstrip("/") + "/api/v1"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
