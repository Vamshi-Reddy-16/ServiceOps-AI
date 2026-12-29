from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from pydantic import BaseModel

from serviceops_api.api import router
from serviceops_api.config import settings
from serviceops_api.db.session import close_database_clients


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    timestamp: datetime


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    close_database_clients()


app = FastAPI(
    title="ServiceOps-AI API",
    version="0.1.0",
    description="Milestone 0 foundation API for appliance repair scheduling.",
    lifespan=lifespan,
)
app.include_router(router)


@app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="serviceops-api",
        environment=settings.app_env,
        timestamp=datetime.now(UTC),
    )
