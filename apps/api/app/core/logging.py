"""Structured JSON logging with secret redaction and correlation IDs."""

import json
import logging
import re
from contextvars import ContextVar
from typing import Any

from app.core.config import get_settings

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")
run_id_ctx: ContextVar[str] = ContextVar("run_id", default="-")

_TOKEN_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(r"(AIza[0-9A-Za-z\-_]{10,})"),
    re.compile(r"(sk-[A-Za-z0-9]{10,})"),
    re.compile(r"(postgresql(?:\+\w+)?://[^:\s]+:)([^@\s]+)(@)", re.IGNORECASE),
    re.compile(r"([?&](?:api_key|token|key)=)([^&\s]+)", re.IGNORECASE),
]


def redact_secrets(text: str) -> str:
    """Redact known secret patterns and configured API keys from text."""
    redacted = text
    for secret in get_settings().secret_values():
        redacted = redacted.replace(secret, "[REDACTED]")
    redacted = _TOKEN_PATTERNS[0].sub(r"\1[REDACTED]", redacted)
    redacted = _TOKEN_PATTERNS[1].sub("[REDACTED]", redacted)
    redacted = _TOKEN_PATTERNS[2].sub("[REDACTED]", redacted)
    redacted = _TOKEN_PATTERNS[3].sub(r"\1[REDACTED]\3", redacted)
    redacted = _TOKEN_PATTERNS[4].sub(r"\1[REDACTED]", redacted)
    return redacted


class JsonLogFormatter(logging.Formatter):
    """Format log records as single-line redacted JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "request_id": request_id_ctx.get(),
            "run_id": getattr(record, "run_id", run_id_ctx.get()),
            "message": redact_secrets(record.getMessage()),
        }
        if hasattr(record, "agent"):
            payload["agent"] = record.agent
        if hasattr(record, "duration_ms"):
            payload["duration_ms"] = record.duration_ms
        if hasattr(record, "status"):
            payload["status"] = record.status
        if record.exc_info:
            payload["exception"] = redact_secrets(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger for structured JSON output."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    root.handlers = [handler]
