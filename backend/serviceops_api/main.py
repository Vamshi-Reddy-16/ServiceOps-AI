from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from time import monotonic
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, PlainTextResponse

from serviceops_api.api import router
from serviceops_api.auth_api import router as auth_router
from serviceops_api.config import settings
from serviceops_api.evaluation_api import router as evaluation_router
from serviceops_api.jobs_api import router as jobs_router
from serviceops_api.reporting_api import router as reporting_router
from serviceops_api.retrieval_api import router as retrieval_router
from serviceops_api.telemetry import increment, prometheus_text
from serviceops_api.twilio_api import router as twilio_router
from serviceops_api.voice_api import router as voice_router


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    timestamp: datetime


class SecurityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.requests: dict[str, deque[float]] = defaultdict(deque)
        self.redis = None
        if settings.redis_url:
            try:
                from redis import Redis

                self.redis = Redis.from_url(settings.redis_url, decode_responses=True)
                self.redis.ping()
            except Exception:
                if settings.app_env == "production":
                    raise RuntimeError("Configured REDIS_URL is unavailable in production")
                self.redis = None

    async def dispatch(self, request, call_next):
        request_id = request.headers.get("X-Request-ID") or f"req-{uuid4().hex}"
        request.state.request_id = request_id
        increment("serviceops_http_requests_total", path=request.url.path, method=request.method)
        length = int(request.headers.get("content-length", "0") or 0)
        if length > 1_000_000:
            return JSONResponse(
                {"detail": "Request too large", "request_id": request_id},
                status_code=413,
                headers={"X-Request-ID": request_id},
            )
        key = f"{request.client.host if request.client else 'unknown'}:{request.url.path}"
        now = monotonic()
        limit = 10 if request.url.path.endswith("/login") else 120
        if self.redis:
            redis_key = f"serviceops:ratelimit:{key}"
            count = int(self.redis.incr(redis_key))
            if count == 1:
                self.redis.expire(redis_key, 60)
            if count > limit:
                return JSONResponse(
                    {"detail": "Too many requests", "request_id": request_id},
                    status_code=429,
                    headers={"Retry-After": "60", "X-Request-ID": request_id},
                )
        else:
            bucket = self.requests[key]
            while bucket and bucket[0] < now - 60:
                bucket.popleft()
            if len(bucket) >= limit:
                return JSONResponse(
                    {"detail": "Too many requests", "request_id": request_id},
                    status_code=429,
                    headers={"Retry-After": "60", "X-Request-ID": request_id},
                )
            bucket.append(now)
        try:
            response = await call_next(request)
        except Exception:
            response = JSONResponse(
                {"detail": "Internal server error", "request_id": request_id}, status_code=500
            )
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'"
        return response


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
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)
app.add_middleware(SecurityMiddleware)
app.include_router(router)
app.include_router(auth_router)
app.include_router(retrieval_router)
app.include_router(voice_router)
app.include_router(jobs_router)
app.include_router(evaluation_router)
app.include_router(reporting_router)
app.include_router(twilio_router)


@app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="serviceops-api",
        environment=settings.app_env,
        timestamp=datetime.now(UTC),
    )


@app.get("/metrics", include_in_schema=False)
def metrics() -> PlainTextResponse:
    return PlainTextResponse(prometheus_text(), media_type="text/plain; version=0.0.4")
