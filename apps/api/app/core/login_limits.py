"""Bounded, thread-safe single-process throttling; no raw identity storage."""

from hashlib import sha256
from math import ceil
from threading import Lock
from time import monotonic


class LoginLimiter:
    def __init__(self, window: int = 300, capacity: int = 10000):
        self.window = window
        self.capacity = capacity
        self._buckets: dict[str, tuple[float, int]] = {}
        self._lock = Lock()

    def check(self, category: str, identity: str, limit: int) -> int:
        """Count every attempt; return retry delay or zero. Never evict active buckets."""
        key = sha256(f"{category}:{identity}".encode()).hexdigest()
        now = monotonic()
        with self._lock:
            self._buckets = {k: v for k, v in self._buckets.items() if v[0] > now}
            expires, count = self._buckets.get(key, (now + self.window, 0))
            if count >= limit:
                return max(1, ceil(expires - now))
            if key not in self._buckets and len(self._buckets) >= self.capacity:
                return self.window
            self._buckets[key] = (expires, count + 1)
            return 0
