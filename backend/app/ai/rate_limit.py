from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable


class RateLimitExceeded(Exception):
    def __init__(self, retry_after_seconds: float) -> None:
        super().__init__("rate limit exceeded")
        self.retry_after_seconds = retry_after_seconds


class SlidingWindowRateLimiter:
    """Thread-safe, process-local rolling-window limiter.

    It is a safety guard before calling the external provider (not a
    distributed quota).  The external provider's 429 is handled separately.
    """

    def __init__(
        self,
        limit: int,
        window_seconds: float = 60.0,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if limit < 1:
            raise ValueError("limit must be >= 1")
        self.limit = limit
        self.window_seconds = window_seconds
        self._clock = clock or time.monotonic
        self._events: deque[float] = deque()
        self._lock = threading.Lock()

    def acquire(self) -> None:
        now = self._clock()
        with self._lock:
            cutoff = now - self.window_seconds
            while self._events and self._events[0] <= cutoff:
                self._events.popleft()
            if len(self._events) >= self.limit:
                retry_after = max(0.0, self.window_seconds - (now - self._events[0]))
                raise RateLimitExceeded(retry_after)
            self._events.append(now)
