"""AI Coach & 12-Role Agent Roster API endpoints."""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..auth import AuthenticatedUser, current_user
from ..db import get_feature_flag, member_transaction
from ..ledger.router import compute_financial_summary
from ..tax_engine import gbp_to_pence, pence_to_gbp
from .orchestrator import AGENT_ROSTER, run_orchestrated_chat

router = APIRouter(tags=["ai-agents-coach"])


class CoachChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@router.get("/v1/agents/roster")
def get_agent_roster() -> dict[str, Any]:
    return {
        "architecture": "12 specialised roles behind one governed AI gateway",
        "human_governance": "Agents cannot change production tax rules, submit an unapproved return, move customer money, or bypass tenant access.",
        "roles": AGENT_ROSTER,
    }


@router.post("/v1/coach/chat")
async def coach_chat(payload: CoachChatRequest, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        if not get_feature_flag(conn, "ai_coach"):
            raise HTTPException(status_code=503, detail="AI Coach is temporarily disabled")
        summary = compute_financial_summary(conn, member)
        today_dt = date.today()
        ty_start = date(today_dt.year if (today_dt.month, today_dt.day) >= (4, 6) else today_dt.year - 1, 4, 6)
        rows = conn.execute(
            """SELECT type, entry_kind, amount, vat
               FROM doodoc.transactions
               WHERE owner_id = %s AND transaction_date >= %s""",
            (member["id"], ty_start),
        ).fetchall()
        vat_reg = bool(member.get("vat_registered"))
        ytd_in = 0
        ytd_ex = 0
        for r in rows:
            if r["entry_kind"] in {"transfer", "loan", "savings_transfer", "tax_payment", "personal"}:
                continue
            net_p = max(0, gbp_to_pence(r["amount"]) - (gbp_to_pence(r["vat"] or 0) if vat_reg else 0))
            if r["type"] == "income":
                ytd_in += net_p
            else:
                ytd_ex += net_p

        result = await run_orchestrated_chat(
            message=payload.message,
            context={
                "jurisdiction": member.get("jurisdiction") or "england_wales_ni",
                "financial_summary": summary,
                "ytd_income_gbp": str(pence_to_gbp(ytd_in)),
                "ytd_expenses_gbp": str(pence_to_gbp(ytd_ex)),
            },
        )
        conn.execute(
            """INSERT INTO doodoc.ai_runs
               (id, owner_id, agent_role, trace_id, model_name, latency_ms, estimated_cost_gbp, quality_passed, escalation_flag)
               VALUES (%s, %s, %s, %s, %s, %s, %s, true, %s)""",
            (
                uuid4(), member["id"], result.agent_role, result.trace_id, result.model_name,
                result.latency_ms, result.estimated_cost_gbp, result.escalation_flag,
            ),
        )
        return {
            "trace_id": result.trace_id,
            "agent_role": result.agent_role,
            "reply": result.reply,
            "citations": result.citations,
            "escalation_flag": result.escalation_flag,
            "compliance_note": result.compliance_note,
            "model_name": result.model_name,
            "deterministic_data": result.deterministic_data,
        }
