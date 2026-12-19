from fastapi import APIRouter, Depends, HTTPException, Request

from ..entitlements import current_tier as get_tier
from .lessons import LESSONS, REVIEWED, TIER_ORDER

router = APIRouter(prefix="/v1/academy")


def _meta(lesson: dict, tier: str) -> dict:
    return {"slug": lesson["slug"], "title": lesson["title"], "summary": lesson["summary"],
            "tier": lesson["tier"], "minutes": lesson["minutes"],
            "track": lesson.get("track", "core"), "group": lesson.get("group"),
            "locked": TIER_ORDER[lesson["tier"]] > TIER_ORDER[tier]}


@router.get("/lessons")
def list_lessons(request: Request, track: str | None = None, tier: str = Depends(get_tier)):
    items = [x for x in LESSONS if track is None or x.get("track", "core") == track]
    return {"reviewed": REVIEWED, "your_tier": tier, "lessons": [_meta(x, tier) for x in items]}


@router.get("/lessons/{slug}")
def get_lesson(slug: str, tier: str = Depends(get_tier)):
    lesson = next((x for x in LESSONS if x["slug"] == slug), None)
    if lesson is None:
        raise HTTPException(404, "Lesson not found")
    if TIER_ORDER[lesson["tier"]] > TIER_ORDER[tier]:
        # The body is never sent to members of a lower tier.
        raise HTTPException(402, {"message": "Membership required", "tier_required": lesson["tier"]})
    return {**_meta(lesson, tier), "reviewed": REVIEWED, "blocks": lesson["blocks"], "sources": lesson["sources"]}
