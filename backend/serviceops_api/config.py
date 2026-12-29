from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    langsmith_tracing: bool = False
    langsmith_project: str = "serviceops-ai"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

