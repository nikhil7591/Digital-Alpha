"""
src/utils/logging.py
─────────────────────
Structured JSON logging via structlog.

Every node logs at least:
  log.info("node.start",  node="router", thread_id=tid)
  log.info("node.end",    node="router", thread_id=tid, duration_ms=42)

In production, pipe stdout to your preferred log aggregator (Datadog, Loki, etc.).
"""
from __future__ import annotations

import logging
import os
import sys
from functools import cache
from typing import Any

import structlog

_CONFIGURED = False


def _configure_structlog() -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return

    log_level = os.getenv("LOG_LEVEL", "INFO").upper()

    # Note: add_logger_name requires stdlib loggers; omit it when using PrintLoggerFactory.
    # We inject the name via get_logger(name).bind(logger=name) instead.
    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    if sys.stdout.isatty():
        renderer: Any = structlog.dev.ConsoleRenderer()
    else:
        renderer = structlog.processors.JSONRenderer()

    structlog.configure(
        processors=shared_processors + [renderer],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, log_level, logging.INFO)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Also configure stdlib logging so third-party libraries play nicely
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level, logging.INFO),
    )

    _CONFIGURED = True


@cache
def get_logger(name: str) -> structlog.BoundLogger:
    """Return a named structlog logger, configuring structlog on first call."""
    _configure_structlog()
    # Bind the module name explicitly so it appears in every log line
    return structlog.get_logger().bind(logger=name)
