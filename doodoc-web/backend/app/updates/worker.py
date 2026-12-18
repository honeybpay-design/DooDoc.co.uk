"""Background worker: polls the GOV.UK feeds and picks up new announcements as soon as they appear.

Runs inside the API process (started from the app lifespan), so no extra infrastructure is needed. It can also
be run on its own, e.g. from cron or a container job:  python -m app.updates.worker --once
Environment: UPDATES_POLL=0 disables it; UPDATES_POLL_SECONDS sets the interval (default 600, minimum 120).
"""
import asyncio
import logging
import os
import sys

from .service import UpdatesService, service

log = logging.getLogger("doodoc.updates")


def interval() -> float:
    try:
        return max(120.0, float(os.environ.get("UPDATES_POLL_SECONDS", "600")))
    except ValueError:
        return 600.0


def enabled() -> bool:
    return os.environ.get("UPDATES_POLL", "1") != "0"


async def run_forever(svc: UpdatesService = service, every: float | None = None) -> None:
    every = every or interval()
    while True:
        try:
            await asyncio.to_thread(svc.refresh)
        except Exception:  # never let one bad poll stop the worker
            log.exception("updates poll failed")
        await asyncio.sleep(every)


def start() -> "asyncio.Task | None":
    return asyncio.create_task(run_forever()) if enabled() else None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    if "--once" in sys.argv:
        service.refresh()
        snap = service.snapshot(limit=10)
        print(f"checked_at={snap['checked_at']} unavailable={snap['unavailable']}")
        for i in snap["items"]:
            print(f"{i['published'][:10]}  [{i['source_name']}] {i['title']}")
    else:
        asyncio.run(run_forever())
