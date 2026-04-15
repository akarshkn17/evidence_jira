import logging
import sys
from typing import Any

import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars
from structlog.dev import ConsoleRenderer

SENSITIVE_FIELD_MARKERS = (
    "authorization",
    "api_key",
    "apikey",
    "token",
    "secret",
    "password",
)


def configure_logging(log_level: str = "INFO", pretty: bool = False) -> None:
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(stream=sys.stdout, level=level, format="%(message)s")
    renderer = (
        ConsoleRenderer(colors=sys.stdout.isatty())
        if pretty
        else structlog.processors.JSONRenderer()
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.dict_tracebacks,
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str):
    return structlog.get_logger(name)


def bind_log_context(**values: Any) -> None:
    sanitized = {key: value for key, value in values.items() if value is not None}
    if sanitized:
        bind_contextvars(**sanitized)


def clear_log_context() -> None:
    clear_contextvars()


def sanitize_for_logging(value: Any) -> Any:
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for key, nested_value in value.items():
            if any(marker in key.lower() for marker in SENSITIVE_FIELD_MARKERS):
                sanitized[key] = "***REDACTED***"
            else:
                sanitized[key] = sanitize_for_logging(nested_value)
        return sanitized

    if isinstance(value, list):
        return [sanitize_for_logging(item) for item in value]

    return value
