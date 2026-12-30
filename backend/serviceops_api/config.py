import os
from datetime import date, datetime, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    api_host: str = "127.0.0.1"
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
    langsmith_api_key: str | None = None
    google_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    ai_mode: Literal["deterministic", "gemini"] = "deterministic"
    gemini_timeout_seconds: float = Field(default=20.0, ge=1.0, le=120.0)
    gemini_max_retries: int = Field(default=2, ge=0, le=5)
    ai_execution_budget_seconds: float = Field(default=30.0, ge=1.0, le=300.0)
    gemini_circuit_failure_threshold: int = Field(default=3, ge=1, le=20)
    gemini_circuit_recovery_seconds: int = Field(default=60, ge=5, le=3600)
    security_enforced: bool = False
    session_ttl_minutes: int = Field(default=60, ge=5, le=1440)
    csrf_cookie_name: str = "serviceops_csrf"
    session_cookie_name: str = "serviceops_session"
    allowed_hosts: Annotated[list[str], NoDecode] = ["localhost", "127.0.0.1", "testserver"]
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ]
    redis_url: str | None = None
    job_worker_concurrency: int = Field(default=2, ge=1, le=32)
    job_lease_seconds: int = Field(default=120, ge=30, le=3600)
    retrieval_mode: Literal["deterministic", "sentence_transformer"] = "deterministic"
    embedding_model: str = "intfloat/multilingual-e5-small"
    retrieval_reranker: Literal["none", "cross_encoder"] = "none"
    cross_encoder_model: str = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
    retrieval_evidence_threshold: float = Field(default=0.08, ge=0.0, le=1.0)
    retrieval_chunk_size: int = Field(default=700, ge=100, le=4000)
    retrieval_chunk_overlap: int = Field(default=100, ge=0, le=1000)
    voice_stt_mode: Literal["deterministic", "local_whisper"] = "deterministic"
    voice_whisper_model: str = "base"
    voice_max_audio_bytes: int = Field(default=10_000_000, ge=100_000, le=50_000_000)
    voice_max_duration_seconds: int = Field(default=120, ge=5, le=600)
    voice_session_max_seconds: int = Field(default=900, ge=30, le=3600)
    voice_stream_buffer_bytes: int = Field(default=2_000_000, ge=64_000, le=20_000_000)
    voice_vad_rms_threshold: float = Field(default=0.008, ge=0.0, le=1.0)
    voice_allowed_audio_types: Annotated[list[str], NoDecode] = [
        "audio/wav",
        "audio/x-wav",
        "audio/mpeg",
        "audio/mp4",
        "audio/webm",
        "audio/ogg",
    ]
    twilio_enabled: bool = False
    twilio_account_sid: str | None = None
    twilio_auth_token: str | None = None
    twilio_from_number: str | None = None
    twilio_webhook_base_url: str | None = None
    twilio_verify_webhook: bool = True
    twilio_test_numbers: Annotated[list[str], NoDecode] = []

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("target_service_date", mode="before")
    @classmethod
    def empty_target_date_is_none(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("allowed_hosts", mode="before")
    @classmethod
    def parse_allowed_hosts(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("voice_allowed_audio_types", mode="before")
    @classmethod
    def parse_voice_audio_types(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("twilio_test_numbers", mode="before")
    @classmethod
    def parse_twilio_test_numbers(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def production_must_be_secure(self) -> "Settings":
        if self.app_env == "production" and not self.security_enforced:
            raise ValueError("SECURITY_ENFORCED=true is required when APP_ENV=production")
        return self

    def resolved_target_service_date(self) -> date:
        if self.target_service_date:
            return self.target_service_date
        return datetime.now(ZoneInfo(self.service_timezone)).date() + timedelta(days=1)


settings = Settings()

if settings.langsmith_tracing and settings.langsmith_api_key:
    # LangChain/LangGraph read these standard names. The value is never logged or
    # included in workflow state; this only enables tracing for an authorized run.
    os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
    os.environ.setdefault("LANGCHAIN_API_KEY", settings.langsmith_api_key)
    os.environ.setdefault("LANGCHAIN_PROJECT", settings.langsmith_project)
