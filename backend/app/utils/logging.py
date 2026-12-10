"""Structured JSON logging with secret redaction filter (Master Prompt §6.1 & §11)."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from app.utils.timeutils import to_iso_z, utc_now

SECRET_KEY_PATTERN = re.compile(
    r"(password|token|secret|authorization|api_key|mongodb_uri|cvv|pin|otp|card_number)",
    re.IGNORECASE,
)
URI_CREDENTIAL_PATTERN = re.compile(r"mongodb(\+srv)?://[^\s\"']+", re.IGNORECASE)
BEARER_PATTERN = re.compile(r"Bearer\s+[A-Za-z0-9\-_\.]+", re.IGNORECASE)


def redact_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: ("[REDACTED]" if SECRET_KEY_PATTERN.search(str(k)) else redact_value(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    if isinstance(value, str):
        s = URI_CREDENTIAL_PATTERN.sub("mongodb://[REDACTED]", value)
        s = BEARER_PATTERN.sub("Bearer [REDACTED]", s)
        return s
    return value


class SecretRedactionFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_value(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = redact_value(record.args)
            elif isinstance(record.args, tuple):
                record.args = tuple(redact_value(a) for a in record.args)
        for attr in ("extra_data", "payload", "headers"):
            if hasattr(record, attr):
                setattr(record, attr, redact_value(getattr(record, attr)))
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        log_obj: dict[str, Any] = {
            "timestamp": to_iso_z(utc_now()),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_value(record.getMessage()),
        }
        for key in ("request_id", "method", "path", "status_code", "duration_ms", "actor"):
            val = getattr(record, key, None)
            if val is not None:
                log_obj[key] = redact_value(val)
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_obj, default=str)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    handler.addFilter(SecretRedactionFilter())
    root.handlers = [handler]
