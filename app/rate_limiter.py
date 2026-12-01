"""Token bucket rate limiter, applied per client IP as a FastAPI dependency."""
import threading
import time

from fastapi import HTTPException, Request

from .config import settings


class TokenBucket:
    def __init__(self, capacity: int, refill_per_sec: float):
        self.capacity = capacity
        self.refill_per_sec = refill_per_sec
        self.tokens = float(capacity)
        self.last = time.monotonic()

    def consume(self, now: float | None = None) -> tuple[bool, float]:
        """Try to take one token. Returns (allowed, seconds_until_next_token)."""
        now = time.monotonic() if now is None else now
        elapsed = now - self.last
        self.last = now
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_per_sec)
        if self.tokens >= 1:
            self.tokens -= 1
            return True, 0.0
        return False, (1 - self.tokens) / self.refill_per_sec


class RateLimiter:
    def __init__(self, capacity: int, refill_per_sec: float):
        self.capacity = capacity
        self.refill_per_sec = refill_per_sec
        self._buckets: dict[str, TokenBucket] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> tuple[bool, float]:
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = self._buckets[key] = TokenBucket(self.capacity, self.refill_per_sec)
            return bucket.consume()

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


limiter = RateLimiter(settings.rate_limit_capacity, settings.rate_limit_refill_per_sec)


def rate_limit(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    allowed, retry_after = limiter.check(client)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many requests",
            headers={"Retry-After": str(max(1, int(retry_after) + 1))},
        )
