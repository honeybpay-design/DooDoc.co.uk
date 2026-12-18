from typing import Literal

from fastapi import APIRouter, Query, Request

from ..ratelimit import RateLimiter, client_ip
from .service import service

router = APIRouter(prefix="/v1")
limiter = RateLimiter(limit=60, window_seconds=60)


@router.get("/updates")
def list_updates(request: Request, source: Literal["hmrc", "treasury"] | None = None,
                 limit: int = Query(30, ge=1, le=100)):
    """Latest official tax and money announcements from GOV.UK (HMRC and HM Treasury)."""
    limiter.check(client_ip(request))
    service.ensure_fresh()
    return service.snapshot(source=source, limit=limit)
