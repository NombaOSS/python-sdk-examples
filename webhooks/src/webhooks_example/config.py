from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    port: int = 43902
    nomba_account_id: str
    nomba_client_id: str
    nomba_client_secret: str
    nomba_environment: Literal["sandbox", "production"] = "sandbox"
    nomba_webhook_secret: str
    database_path: str = "./webhooks_example.db"
    cors_allowed_origins: str = ""

    @property
    def cors_allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]


# Validated at import time: a missing/malformed value crashes the process immediately
# instead of failing later, mid-request.
settings = Settings()  # type: ignore[call-arg]
