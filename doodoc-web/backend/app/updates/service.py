"""In-memory store of recent GOV.UK announcements, refreshed by the background worker (and on demand if stale)."""
import logging
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime

from .feeds import FEEDS, LICENCE, Feed, FeedError, fetch_feed, parse_feed

log = logging.getLogger("doodoc.updates")
MAX_ITEMS = 120


class UpdatesService:
    def __init__(self, fetch: Callable[[str], bytes] = fetch_feed, feeds: tuple[Feed, ...] = FEEDS,
                 ttl: float = 600.0, clock: Callable[[], float] = time.time):
        self._fetch, self._feeds, self.ttl, self._clock = fetch, feeds, ttl, clock
        self._items: dict[str, dict] = {}
        self._errors: dict[str, str] = {}
        self._checked_at: float | None = None
        self._lock = threading.Lock()

    def refresh(self) -> list[dict]:
        """Fetch every feed once. Returns announcements not seen before (empty on the very first load)."""
        first = self._checked_at is None
        fresh: dict[str, dict] = {}
        errors: dict[str, str] = {}
        for feed in self._feeds:
            try:
                for item in parse_feed(self._fetch(feed.url), feed):
                    fresh[item["id"]] = item
            except FeedError as e:  # keep serving what we already have for this feed
                errors[feed.key] = str(e)
                log.warning("updates feed %s failed: %s", feed.key, e)
        new = [] if first else [i for k, i in fresh.items() if k not in self._items]
        merged = {**self._items, **fresh}
        keep = sorted(merged.values(), key=lambda i: i["published"], reverse=True)[:MAX_ITEMS]
        self._items = {i["id"]: i for i in keep}
        self._errors = errors
        if len(errors) < len(self._feeds):  # at least one feed answered
            self._checked_at = self._clock()
        for i in new:
            log.info("new GOV.UK announcement: [%s] %s", i["source_name"], i["title"])
        return sorted(new, key=lambda i: i["published"], reverse=True)

    def ensure_fresh(self) -> None:
        stale = self._checked_at is None or self._clock() - self._checked_at > self.ttl
        if not stale:
            return
        # The first load must wait; afterwards only one caller refreshes and the rest serve the cached copy.
        if self._lock.acquire(blocking=self._checked_at is None):
            try:
                if self._checked_at is None or self._clock() - self._checked_at > self.ttl:
                    self.refresh()
            finally:
                self._lock.release()

    def snapshot(self, source: str | None = None, limit: int = 30) -> dict:
        items = [i for i in sorted(self._items.values(), key=lambda i: i["published"], reverse=True)
                 if source in (None, "", i["source"])]
        checked = datetime.fromtimestamp(self._checked_at, UTC).isoformat().replace("+00:00", "Z") if self._checked_at else None
        return {"checked_at": checked, "unavailable": sorted(self._errors), "licence": LICENCE,
                "sources": [{"key": f.key, "name": f.name, "topic": f.topic} for f in self._feeds],
                "items": items[:limit]}


service = UpdatesService()
