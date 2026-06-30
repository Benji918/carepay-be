from contextlib import asynccontextmanager
from fastapi import FastAPI, status, Request
from app.core.database import init_db, close_db
from app.core.redis import close_redis
from app.modules.auth.router import router as auth_router
from app.modules.hospitals.router import router as hospitals_router
from app.modules.patients.router import router as patients_router, walkin_router
from app.modules.payments.router import router as payments_router
from app.modules.payments.webhook import router as webhook_router
from app.modules.team_members.router import router as team_router
from app.modules.dashboard.router import router as dashboard_router
from slowapi.errors import RateLimitExceeded
from starlette.middleware.sessions import SessionMiddleware
from slowapi.middleware import SlowAPIMiddleware
from slowapi import Limiter
from app.core.config import Settings
from fastapi.responses import JSONResponse
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.cors import CORSMiddleware
from app.core.responses import error, APIError
from pydantic import ValidationError
from fastapi.exceptions import RequestValidationError
import logging
import time

logger = logging.getLogger(__name__)
settings = Settings()

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await close_db()
    await close_redis()


app = FastAPI(
    title="CarePay API",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(hospitals_router)
app.include_router(patients_router)
app.include_router(walkin_router)
app.include_router(payments_router)
app.include_router(webhook_router)
app.include_router(team_router)
app.include_router(dashboard_router)

@app.middleware("http")
async def add_response_time_header(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    response.headers["X-Response-Time"] = f"{elapsed:.3f}s"
    return response


app.add_middleware(
    GZipMiddleware,
    minimum_size=1000,
)
app.add_middleware(SessionMiddleware, secret_key=settings.JWT_SECRET)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.rstrip("/") for origin in settings.CORS_ORIGINS],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RateLimitExceeded)
async def handle_rate_limit_error(_: Request, exc: RateLimitExceeded):
    return error(
        "Too many requests — please slow down.",
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        code="rate_limit_exceeded",
        details={"limit": str(exc.detail)},
    )


@app.exception_handler(APIError)
async def handle_api_error(_: Request, exc: APIError):
    return error(
        exc.message,
        status_code=exc.status_code,
        code=exc.code,
        details=exc.details,
    )


@app.exception_handler(ValidationError)
async def handle_pydantic_error(_: Request, exc: ValidationError):
    details = [
        {
            "field": e["loc"][-1] if e["loc"] else "unknown",
            "message": e["msg"].replace("Value error, ", ""),
            "type": e["type"],
        }
        for e in exc.errors()
    ]
    return error(
        "Validation failed",
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        code="validation_error",
        details=details,
    )


@app.exception_handler(RequestValidationError)
async def handle_validation_error(_: Request, exc: RequestValidationError):
    details = [
        {
            "field": e["loc"][-1] if e["loc"] else "unknown",
            "message": e["msg"].replace("Value error, ", ""),
            "type": e["type"],
        }
        for e in exc.errors()
    ]
    return error(
        "Request validation failed",
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        code="422",
        details=details,
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(_: Request, exc: Exception):
    logger.exception("Unhandled exception: %s", exc)
    return error(
        "An unexpected error occurred",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        code="internal_error",
    )


@app.get("/health")
async def health():
    """Health check that verifies core service connectivity.

    Returns ``200`` with ``"status": "ok"`` when everything is healthy, or
    ``200`` with ``"status": "degraded"`` plus per-service error details when
    a dependency is unreachable.  Vault is only checked in non-dev environments.
    """
    from tortoise import Tortoise
    from app.core.vault import VaultService

    result = {"status": "ok"}

    # -- Database -----------------------------------------------------------
    try:
        conn = Tortoise.get_connection("default")
        await conn.execute_query("SELECT 1")
        result["database"] = "connected"
    except Exception as e:
        result["database"] = f"unreachable: {e}"
        result["status"] = "degraded"

    # -- Vault & Vault Agent (only outside dev) -----------------------------
    if settings.APP_ENV == "dev":
        result["vault"] = "skipped (dev)"
        result["vault_agent"] = "skipped (dev)"
    else:
        try:
            vault = VaultService()
            if vault.client and vault.client.is_authenticated():
                result["vault"] = "connected"
                result["vault_agent"] = "connected"
            else:
                result["vault"] = "not_authenticated"
                result["vault_agent"] = "not_authenticated"
                result["status"] = "degraded"
        except Exception as e:
            result["vault"] = f"unreachable: {e}"
            result["vault_agent"] = f"unreachable: {e}"
            result["status"] = "degraded"

    return result


@app.get("/")
async def home():
    return {"message": "Welcome to CarePay API"}
