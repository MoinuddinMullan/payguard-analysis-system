"""Unified error hierarchy and FastAPI exception handlers (Master Prompt §6.1)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette import status

_logger = logging.getLogger("payguard.errors")


class AppError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: list[dict[str, Any]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or []
        self.headers = headers or {}


class ValidationAppError(AppError):
    def __init__(self, message: str = "Validation failed", details: list[dict[str, Any]] | None = None):
        super().__init__("VALIDATION_ERROR", message, status.HTTP_422_UNPROCESSABLE_CONTENT, details)


class UnauthenticatedError(AppError):
    def __init__(self, message: str = "Authentication required", details: list[dict[str, Any]] | None = None):
        super().__init__("UNAUTHENTICATED", message, status.HTTP_401_UNAUTHORIZED, details)


class ForbiddenError(AppError):
    def __init__(self, message: str = "You do not have permission to perform this action", details: list[dict[str, Any]] | None = None):
        super().__init__("FORBIDDEN", message, status.HTTP_403_FORBIDDEN, details)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", details: list[dict[str, Any]] | None = None):
        super().__init__("NOT_FOUND", message, status.HTTP_404_NOT_FOUND, details)


class ConflictError(AppError):
    def __init__(self, message: str = "Resource conflict", code: str = "CONFLICT", details: list[dict[str, Any]] | None = None):
        super().__init__(code, message, status.HTTP_409_CONFLICT, details)


class RateLimitedError(AppError):
    def __init__(self, retry_after_seconds: int, message: str = "Too many requests. Please try again later."):
        super().__init__(
            "RATE_LIMITED",
            message,
            status.HTTP_429_TOO_MANY_REQUESTS,
            details=[{"retry_after_seconds": retry_after_seconds}],
            headers={"Retry-After": str(retry_after_seconds)},
        )


class PayloadTooLargeError(AppError):
    def __init__(self, message: str = "Uploaded payload exceeds size limit"):
        super().__init__("PAYLOAD_TOO_LARGE", message, status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


def error_payload(code: str, message: str, details: list[dict[str, Any]], request_id: str) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": request_id,
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(exc.code, exc.message, exc.details, _request_id(request)),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        details = []
        for err in exc.errors():
            loc = ".".join(str(x) for x in err.get("loc", []) if x != "body")
            details.append({"field": loc or "request", "message": err.get("msg", "Invalid value")})
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=error_payload("VALIDATION_ERROR", "Request validation failed", details, _request_id(request)),
        )

    @app.exception_handler(HTTPException)
    def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        code_map = {
            401: "UNAUTHENTICATED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            409: "CONFLICT",
            413: "PAYLOAD_TOO_LARGE",
            422: "VALIDATION_ERROR",
            429: "RATE_LIMITED",
        }
        code = code_map.get(exc.status_code, "INTERNAL_ERROR" if exc.status_code >= 500 else "HTTP_ERROR")
        msg = str(exc.detail) if exc.detail else "Request failed"
        return JSONResponse(
            status_code=exc.status_code,
            content=error_payload(code, msg, [], _request_id(request)),
            headers=getattr(exc, "headers", None) or {},
        )

    @app.exception_handler(Exception)
    def handle_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
        req_id = _request_id(request)
        _logger.exception("Unhandled exception [request_id=%s]: %s", req_id, type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_payload("INTERNAL_ERROR", "An internal server error occurred.", [], req_id),
        )
