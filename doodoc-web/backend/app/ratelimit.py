"""Small in-memory fixed-window limiter. Per replica, so it is a brake on abuse, not an exact quota."""
import time
from collections import defaultdict

from fastapi import HTTPException, Request

from . import security_log


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int = 60, clock=time.monotonic, name: str = "limiter"):
        self.limit, self.window, self.clock, self.name = limit, window_seconds, clock, name
        self.hits: dict[str, tuple[float, int]] = defaultdict(lambda: (0.0, 0))

    def check(self, key: str) -> None:
        now = self.clock()
        start, count = self.hits[key]
        if now - start >= self.window:
            start, count = now, 0
        count += 1
        self.hits[key] = (start, count)
        if len(self.hits) > 10_000:  # bound memory: drop expired windows
            self.hits = defaultdict(lambda: (0.0, 0), {k: v for k, v in self.hits.items() if now - v[0] < self.window})
        if count > self.limit:
            if count == self.limit + 1:   # once per window and caller, so an attack cannot flood the log
                security_log.event("rate_limited", limiter=self.name)
            raise HTTPException(429, "Too many requests. Please wait a minute and try again.",
                                headers={"Retry-After": str(self.window)})


def client_ip(request: Request) -> str:
    # Behind Front Door the real client is in X-Azure-ClientIP; otherwise use the socket peer.
    return request.headers.get("x-azure-clientip") or (request.client.host if request.client else "unknown")
