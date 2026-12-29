from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from serviceops_api.api import router
from serviceops_api.config import settings


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    timestamp: datetime


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(
    title="ServiceOps-AI API",
    version="0.1.0",
    description="ServiceOps-AI appliance repair scheduling and agent operations API.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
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
