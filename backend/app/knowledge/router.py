"""Tax Knowledge Base (RAG) & DooDoc Financial Academy (14 lessons)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from ..auth import AuthenticatedUser, current_user
from ..db import member_transaction, raw_transaction

router = APIRouter(tags=["knowledge-academy"])


class LessonProgressInput(BaseModel):
    completed: bool = True
    quiz_score: int = Field(default=100, ge=0, le=100)


@router.get("/v1/knowledge/search")
def search_knowledge(q: str = Query(..., min_length=2, max_length=200)) -> dict[str, Any]:
    """Retrieve approved official guidance & versioned tax rules (model memory is not a legal authority)."""
    pattern = f"%{q.strip()}%"
    with raw_transaction() as conn:
        rules = conn.execute(
            """SELECT r.id, r.engine_family, r.jurisdiction, r.title, r.description, r.source_name, r.source_url,
                      v.version_tag, v.tax_year_id, v.effective_from, v.effective_to
               FROM doodoc.tax_rules r
               JOIN doodoc.tax_rule_versions v ON v.rule_id = r.id AND v.review_status = 'active'
               WHERE r.title ILIKE %s OR r.description ILIKE %s
               ORDER BY v.tax_year_id DESC LIMIT 10""",
            (pattern, pattern),
        ).fetchall()
        lessons = conn.execute(
            """SELECT id, slug, title, category, summary, official_sources, review_date
               FROM doodoc.academy_lessons
               WHERE title ILIKE %s OR summary ILIKE %s OR body_markdown ILIKE %s
               ORDER BY sort_order LIMIT 10""",
            (pattern, pattern, pattern),
        ).fetchall()
        sources = conn.execute("SELECT * FROM doodoc.knowledge_sources WHERE active = true").fetchall()
        return {
            "query": q,
            "rules": [dict(r) for r in rules],
            "lessons": [dict(l) for l in lessons],
            "official_sources": [dict(s) for s in sources],
        }


@router.get("/v1/academy/lessons")
def list_academy_lessons(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        lessons = conn.execute("SELECT * FROM doodoc.academy_lessons ORDER BY sort_order").fetchall()
        progress = conn.execute(
            "SELECT lesson_id, completed, quiz_score, completed_at FROM doodoc.learning_progress WHERE owner_id = %s",
            (member["id"],),
        ).fetchall()
        prog_map = {p["lesson_id"]: dict(p) for p in progress}
        return [
            {
                **dict(l),
                "progress": prog_map.get(l["id"], {"completed": False, "quiz_score": 0, "completed_at": None}),
            }
            for l in lessons
        ]


@router.get("/v1/public/academy/lessons")
def list_public_academy_lessons() -> list[dict[str, Any]]:
    """Free accessible lessons per Blueprint §12."""
    with raw_transaction() as conn:
        rows = conn.execute("SELECT * FROM doodoc.academy_lessons ORDER BY sort_order").fetchall()
        return [dict(r) for r in rows]


@router.post("/v1/academy/lessons/{lesson_id}/progress")
def save_lesson_progress(
    lesson_id: str,
    payload: LessonProgressInput,
    user: AuthenticatedUser = Depends(current_user),
) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        lesson = conn.execute("SELECT id FROM doodoc.academy_lessons WHERE id = %s", (lesson_id,)).fetchone()
        if lesson is None:
            raise HTTPException(status_code=404, detail="Lesson not found")
        from uuid import uuid4
        now = datetime.now(timezone.utc) if payload.completed else None
        row = conn.execute(
            """INSERT INTO doodoc.learning_progress (id, owner_id, lesson_id, completed, quiz_score, completed_at)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (owner_id, lesson_id) DO UPDATE SET
                 completed = EXCLUDED.completed,
                 quiz_score = GREATEST(doodoc.learning_progress.quiz_score, EXCLUDED.quiz_score),
                 completed_at = COALESCE(doodoc.learning_progress.completed_at, EXCLUDED.completed_at),
                 updated_at = now()
               RETURNING *""",
            (uuid4(), member["id"], lesson_id, payload.completed, payload.quiz_score, now),
        ).fetchone()
        return dict(row)
