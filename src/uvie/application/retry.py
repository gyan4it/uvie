"""Bounded retry helper for transient failures."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def retry_call(
    func: Callable[[], T],
    *,
    retries: int = 1,
    delay_seconds: float = 0.1,
    retryable_exceptions: tuple[type[BaseException], ...] = (Exception,),
) -> T:
    """Call ``func`` with bounded retries for retryable exceptions.

    Non-retryable exceptions propagate immediately.
    """
    last_exc: BaseException | None = None
    for attempt in range(retries + 1):
        try:
            return func()
        except retryable_exceptions as exc:
            last_exc = exc
            if attempt >= retries:
                break
            time.sleep(delay_seconds)
    if last_exc is not None:
        raise last_exc
    raise RuntimeError("retry_call failed without exception")
