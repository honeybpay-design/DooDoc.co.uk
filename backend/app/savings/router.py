"""Savings goals, tax reserve allocations & Personal Discipline Index."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from ..auth import AuthenticatedUser, current_user
from ..db import member_transaction
from ..tax_engine import gbp_to_pence, pence_to_gbp

router = APIRouter(tags=["savings-goals"])


class SavingsGoalInput(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    goal_type: Literal["emergency_fund", "tax_reserve", "house_deposit", "custom"] = "custom"
    target_gbp: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    current_gbp: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    monthly_allocation_gbp: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    target_date: date | None = None


class AllocationInput(BaseModel):
    amount_gbp: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


def _format_goal(row: dict[str, Any]) -> dict[str, Any]:
    target = int(row["target_pence"])
    current = int(row["current_pence"])
    return {
        "id": str(row["id"]),
        "name": row["name"],
        "goal_type": row["goal_type"],
        "target_gbp": str(pence_to_gbp(target)),
        "current_gbp": str(pence_to_gbp(current)),
        "monthly_allocation_gbp": str(pence_to_gbp(row["monthly_allocation_pence"])),
        "progress_pct": min(100, round((current / target) * 100)) if target > 0 else 0,
        "target_date": str(row["target_date"]) if row.get("target_date") else None,
    }


@router.get("/v1/savings/goals")
def list_goals(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        rows = conn.execute(
            "SELECT * FROM doodoc.savings_goals WHERE owner_id = %s ORDER BY created_at DESC",
            (member["id"],),
        ).fetchall()
        return [_format_goal(r) for r in rows]


@router.post("/v1/savings/goals", status_code=status.HTTP_201_CREATED)
def create_goal(payload: SavingsGoalInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute(
            """INSERT INTO doodoc.savings_goals
               (id, owner_id, name, goal_type, target_pence, current_pence, monthly_allocation_pence, target_date)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
            (
                uuid4(), member["id"], payload.name.strip(), payload.goal_type,
                gbp_to_pence(payload.target_gbp), gbp_to_pence(payload.current_gbp),
                gbp_to_pence(payload.monthly_allocation_gbp), payload.target_date,
            ),
        ).fetchone()
        return _format_goal(row)


@router.post("/v1/savings/goals/{goal_id}/allocate")
def allocate_to_goal(goal_id: UUID, payload: AllocationInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        add_p = gbp_to_pence(payload.amount_gbp)
        row = conn.execute(
            """UPDATE doodoc.savings_goals
               SET current_pence = current_pence + %s
               WHERE id = %s AND owner_id = %s RETURNING *""",
            (add_p, goal_id, member["id"]),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Savings goal not found")
        return _format_goal(row)


@router.delete("/v1/savings/goals/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(goal_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute(
            "DELETE FROM doodoc.savings_goals WHERE id = %s AND owner_id = %s RETURNING id",
            (goal_id, member["id"]),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Savings goal not found")


@router.get("/v1/savings/discipline-index")
def discipline_index(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    """Personal habit score against chosen habits — explicitly NOT a credit score."""
    with member_transaction(user.subject) as (conn, member):
        oid = member["id"]
        docs_total = conn.execute("SELECT count(*) AS c FROM doodoc.documents WHERE owner_id = %s", (oid,)).fetchone()["c"]
        docs_conf = conn.execute("SELECT count(*) AS c FROM doodoc.documents WHERE owner_id = %s AND review_status = 'confirmed'", (oid,)).fetchone()["c"]
        tx_total = conn.execute("SELECT count(*) AS c FROM doodoc.transactions WHERE owner_id = %s", (oid,)).fetchone()["c"]
        goals = conn.execute("SELECT target_pence, current_pence FROM doodoc.savings_goals WHERE owner_id = %s", (oid,)).fetchall()
        lessons_done = conn.execute("SELECT count(*) AS c FROM doodoc.learning_progress WHERE owner_id = %s AND completed = true", (oid,)).fetchone()["c"]

        evidence_score = 25 if docs_total == 0 else round((docs_conf / docs_total) * 25)
        ledger_score = 25 if tx_total >= 5 else tx_total * 5
        savings_score = 0
        if goals:
            avg_ratio = sum(min(1.0, g["current_pence"] / max(1, g["target_pence"])) for g in goals) / len(goals)
            savings_score = round(avg_ratio * 25)
        learning_score = min(25, lessons_done * 5)
        total = evidence_score + ledger_score + savings_score + learning_score

        return {
            "score": total,
            "max_score": 100,
            "is_credit_score": False,
            "disclaimer": "Personal habit consistency index inside DooDoc only — not a credit score and never shared externally.",
            "pillars": [
                {"name": "Evidence confirmation", "score": evidence_score, "max": 25},
                {"name": "Consistent ledger logging", "score": ledger_score, "max": 25},
                {"name": "Savings & reserve progress", "score": savings_score, "max": 25},
                {"name": "Tax & finance education", "score": learning_score, "max": 25},
            ],
        }
