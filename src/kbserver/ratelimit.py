"""Per-client token-bucket rate limit, in memory (one bucket per key id; per server instance)."""

from __future__ import annotations

import math
import time
from collections import OrderedDict
from collections.abc import Callable


class RateLimiter:
    """`per_minute` requests per client, refilled continuously, with bursts up to `per_minute`."""

    def __init__(
        self,
        per_minute: int,
        clock: Callable[[], float] = time.monotonic,
        max_clients: int = 10_000,
    ) -> None:
        self.capacity = float(per_minute)
        self.rate = per_minute / 60.0
        self._clock = clock
        self._max = max_clients
        self._buckets: OrderedDict[str, tuple[float, float]] = OrderedDict()  # tokens, last

    def retry_after(self, client: str) -> int:
        """Take one token: 0 if allowed, else whole seconds until the next token."""
        if self.capacity <= 0:
            return 0
        now = self._clock()
        tokens, last = self._buckets.pop(client, (self.capacity, now))
        tokens = min(self.capacity, tokens + (now - last) * self.rate)
        allowed = tokens >= 1.0
        self._buckets[client] = (tokens - 1.0 if allowed else tokens, now)
        if len(self._buckets) > self._max:
            self._buckets.popitem(last=False)  # forget the least recently seen client
        return 0 if allowed else max(1, math.ceil((1.0 - tokens) / self.rate))
