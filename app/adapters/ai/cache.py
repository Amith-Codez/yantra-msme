"""SHA-256 keyed TTL + LRU in-memory cache for AI responses."""

import hashlib
import json
import time
from collections import OrderedDict
from collections.abc import Callable


def make_cache_key(*parts: object) -> str:
    """Build deterministic SHA-256 cache key from JSON-serializable parts."""
    payload = json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class TTLLRUCache[V]:
    """Bounded LRU cache with per-entry TTL expiration."""

    def __init__(
        self,
        max_size: int = 128,
        ttl_seconds: int = 3600,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Initialize cache capacity, TTL, and clock."""
        self._max_size = max_size
        self._ttl_seconds = ttl_seconds
        self._clock = clock
        self._store: OrderedDict[str, tuple[float, V]] = OrderedDict()

    def get(self, key: str) -> V | None:
        """Return cached value if present and unexpired, else None."""
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if self._clock() >= expires_at:
            del self._store[key]
            return None
        self._store.move_to_end(key)
        return value

    def set(self, key: str, value: V) -> None:
        """Insert or update entry and evict oldest if over capacity."""
        expires_at = self._clock() + self._ttl_seconds
        self._store[key] = (expires_at, value)
        self._store.move_to_end(key)
        while len(self._store) > self._max_size:
            self._store.popitem(last=False)
