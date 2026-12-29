from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    database_url: str = (
        "postgresql+psycopg://serviceops:serviceops_dev_only@localhost:5432/serviceops"
    )
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_database: str = "serviceops"
    mongodb_server_selection_timeout_ms: int = Field(default=1500, ge=100, le=30000)
    target_service_date: date | None = None
    service_timezone: str = "Asia/Kolkata"
    langsmith_tracing: bool = False
    langsmith_project: str = "serviceops-ai"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("target_service_date", mode="before")
    @classmethod
    def empty_target_date_is_none(cls, value: object) -> object:
        return None if value == "" else value

    def resolved_target_service_date(self) -> date:
        if self.target_service_date:
            return self.target_service_date
        return datetime.now(ZoneInfo(self.service_timezone)).date() + timedelta(days=1)


settings = Settings()
