"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from backend import routers
from backend.core import close_db, get_db, init_db, settings, ping_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("neurosync")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting STRATIQ...")
    init_db(settings.mongodb_uri, settings.db_name)
    yield
    close_db()
    logger.info("STRATIQ shutdown complete.")


app = FastAPI(
    title="STRATIQ API",
    description="STRATIQ — Think Beyond Data. AI-powered business decision intelligence: insights, risk, forecasts, scenarios and governed decisions.",
    version="4.0.0",
    lifespan=lifespan,
    docs_url=None if settings.app_env.lower() == "production" else "/docs",
    openapi_url=None if settings.app_env.lower() == "production" else "/openapi.json",
    redoc_url=None if settings.app_env.lower() == "production" else "/redoc",
)

limiter = routers.limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if settings.app_env.lower() == "production":
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        )
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

MAX_REQUEST_BYTES = settings.max_upload_mb * 1024 * 1024 + (64 * 1024)


@app.middleware("http")
async def limit_request_body_size(request: Request, call_next):
    content_length = request.headers.get("content-length", "")
    if content_length.isdigit() and int(content_length) > MAX_REQUEST_BYTES:
        return JSONResponse(
            status_code=413,
            content={"success": False, "error": {"code": "PAYLOAD_TOO_LARGE", "message": "Request body is too large."}},
        )
    return await call_next(request)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    logger.exception("Unhandled exception method=%s path=%s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"success": False, "error": {"code": "INTERNAL_SERVER_ERROR", "message": "An unexpected server error occurred."}},
    )


@app.exception_handler(PyMongoError)
async def database_unavailable(request: Request, exc: PyMongoError):
    logger.warning("Database unavailable method=%s path=%s: %s", request.method, request.url.path, type(exc).__name__)
    return JSONResponse(
        status_code=503,
        content={
            "success": False,
            "error": {
                "code": "DATABASE_UNAVAILABLE",
                "message": "Database unavailable. Please try again shortly.",
            },
        },
        headers={"Retry-After": "30"},
    )


app.include_router(routers.auth_router)
app.include_router(routers.datasets_router)
app.include_router(routers.decisions_router)
app.include_router(routers.ai_router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "STRATIQ", "version": app.version}


@app.get("/health/live")
def liveness():
    return {"status": "ok", "service": "STRATIQ"}


@app.get("/health/ready")
def readiness():
    try:
        db = get_db()
        db.command("ping")
        return {"status": "ready", "service": "STRATIQ"}
    except Exception:
        logger.exception("Readiness check failed.")
        return JSONResponse(status_code=503, content={"status": "not_ready", "service": "STRATIQ"})


@app.get("/")
def root():
    return {"success": True, "message": "STRATIQ API Running", "data": {"version": app.version}}
