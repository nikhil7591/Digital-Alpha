"""
src/utils/retry.py
──────────────────
Retry decorator built on tenacity.

Usage:
    @with_retry(max_attempts=3, wait_seconds=1.0)
    def call_external_api(...): ...

The decorator retries on any Exception except the ones in `no_retry_on`.
It logs each attempt via structlog.
"""
from __future__ import annotations

import functools
import time
from collections.abc import Callable
from typing import Any

from src.utils.logging import get_logger

log = get_logger(__name__)


def with_retry(
    max_attempts: int = 3,
    wait_seconds: float = 1.0,
    backoff_factor: float = 2.0,
    no_retry_on: tuple[type[Exception], ...] | None = None,
) -> Callable:
    """
    Decorator factory that wraps a function with exponential-backoff retry logic.

    Args:
        max_attempts:   Total attempts (including the first one).
        wait_seconds:   Initial wait between retries (doubles each time).
        backoff_factor: Multiplier applied to wait_seconds after each failure.
        no_retry_on:    Exception types that should NOT trigger a retry.
    """
    _no_retry = no_retry_on or ()

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            wait = wait_seconds
            last_exc: Exception | None = None

            for attempt in range(1, max_attempts + 1):
                try:
                    return fn(*args, **kwargs)
                except _no_retry:
                    raise  # don't retry auth / not-found errors
                except Exception as exc:
                    last_exc = exc
                    if attempt == max_attempts:
                        log.error(
                            "retry.exhausted",
                            fn=fn.__name__,
                            attempt=attempt,
                            error=str(exc),
                        )
                        raise
                    log.warning(
                        "retry.attempt",
                        fn=fn.__name__,
                        attempt=attempt,
                        max=max_attempts,
                        wait_s=round(wait, 2),
                        error=str(exc),
                    )
                    time.sleep(wait)
                    wait *= backoff_factor

            raise last_exc  # type: ignore[misc]

        return wrapper

    return decorator
