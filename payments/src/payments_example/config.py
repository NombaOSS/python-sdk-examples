from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    port: int = 43904
    nomba_account_id: str
    nomba_client_id: str
    nomba_client_secret: str
    nomba_environment: Literal["sandbox", "production"] = "sandbox"
    nomba_webhook_secret: str
    database_path: str = "./payments_example.db"


# Validated at import time: a missing/malformed value crashes the process immediately
# instead of failing later, mid-request.
settings = Settings()  # type: ignore[call-arg]
