"""FastAPI application factory, middleware, lifespan, and router wiring (Master Prompt §6.1)."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database.indexes import ensure_collections_and_indexes
from app.database.mongodb import close_client, get_db, ping_db
from app.jobs.runner import shutdown_executors
from app.routes import (
    analytics,
    audit,
    auth,
    companies,
    connections,
    customers,
    fraud,
    health,
    investigations,
    merchants,
    meta,
    models,
    monitoring,
    notifications,
    reports,
    transactions,
    users,
)
from app.routes import settings as settings_routes
from app.security.auth import verify_password_hashing_works
from app.services.simulator_service import simulator_manager
from app.utils.errors import error_payload, register_exception_handlers
from app.utils.logging import configure_logging

_logger = logging.getLogger("payguard.http")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    cfg = get_settings()
    configure_logging(cfg.LOG_LEVEL)
    verify_password_hashing_works()
    cfg.model_dir_path.mkdir(parents=True, exist_ok=True)
    cfg.upload_dir_path.mkdir(parents=True, exist_ok=True)

    if cfg.MONGODB_URI:
        ok, err = ping_db()
        if ok and cfg.APP_ENV == "development":
            try:
                ensure_collections_and_indexes(get_db())
            except Exception as exc:
                _logger.warning("Index/validator ensure on startup skipped: %s", type(exc).__name__)
        elif not ok:
            _logger.warning("MongoDB ping failed at startup: %s", err)
    else:
        _logger.warning("MONGODB_URI is empty; running without live MongoDB connection.")

    if cfg.APP_ENV != "test":
        simulator_manager.start_background_thread()

    yield
    simulator_manager.stop_background_thread()
    shutdown_executors()
    close_client()


def create_app() -> FastAPI:
    cfg = get_settings()
    is_prod = cfg.APP_ENV == "production"

    app = FastAPI(
        title="PayGuard API",
        version=cfg.APP_VERSION,
        description="Intelligent Payment Failure & Fraud Pattern Analytics Platform",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[cfg.FRONTEND_ORIGIN],
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context_and_security_headers(request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = req_id

        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > cfg.MAX_REQUEST_BODY_BYTES:
                    return JSONResponse(
                        status_code=413,
                        content=error_payload(
                            "PAYLOAD_TOO_LARGE",
                            "Request body exceeds maximum allowed size.",
                            [],
                            req_id,
                        ),
                    )
            except ValueError:
                pass

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"

        _logger.info(
            "http_request",
            extra={
                "request_id": req_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response

    register_exception_handlers(app)

    api_prefix = "/api"
    app.include_router(health.router, prefix=api_prefix)
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(companies.router, prefix=api_prefix)
    app.include_router(connections.router, prefix=api_prefix)
    app.include_router(users.router, prefix=api_prefix)
    app.include_router(settings_routes.router, prefix=api_prefix)
    app.include_router(audit.router, prefix=api_prefix)
    app.include_router(transactions.router, prefix=api_prefix)
    app.include_router(analytics.router, prefix=api_prefix)
    app.include_router(customers.router, prefix=api_prefix)
    app.include_router(merchants.router, prefix=api_prefix)
    app.include_router(fraud.router, prefix=api_prefix)
    app.include_router(investigations.router, prefix=api_prefix)
    app.include_router(models.router, prefix=api_prefix)
    app.include_router(monitoring.router, prefix=api_prefix)
    app.include_router(notifications.router, prefix=api_prefix)
    app.include_router(reports.router, prefix=api_prefix)
    app.include_router(meta.router, prefix=api_prefix)

    return app


app = create_app()
