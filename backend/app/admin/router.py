"""Internal staff administration dashboard (Honey-B2024 Ltd).

Protected by RBAC; deliberately does NOT display customer financial records by default.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..auth import AuthenticatedUser, require_staff
from ..config import PLANS
from ..db import log_audit, raw_transaction

router = APIRouter(prefix="/v1/admin", tags=["admin-operations"])


class FeatureFlagUpdate(BaseModel):
    enabled: bool


@router.get("/overview")
def admin_overview(staff: tuple[AuthenticatedUser, dict[str, Any]] = Depends(require_staff())) -> dict[str, Any]:
    _, actor = staff
    with raw_transaction() as conn:
        total_users = conn.execute("SELECT count(*) AS c FROM doodoc.members").fetchone()["c"]
        sub_rows = conn.execute(
            "SELECT plan_code, count(*) AS c FROM doodoc.subscriptions WHERE status = 'active' GROUP BY plan_code"
        ).fetchall()
        paid_users = sum(r["c"] for r in sub_rows if r["plan_code"] != "free")
        mrr = sum(Decimal(PLANS[r["plan_code"]]["monthly_gbp"]) * r["c"] for r in sub_rows if r["plan_code"] in PLANS)

        pending_changes = conn.execute(
            "SELECT count(*) AS c FROM doodoc.regulatory_changes WHERE review_status = 'pending'"
        ).fetchone()["c"]
        pending_rules = conn.execute(
            "SELECT count(*) AS c FROM doodoc.tax_rule_versions WHERE review_status = 'pending'"
        ).fetchone()["c"]
        ai_stats = conn.execute(
            """SELECT count(*) AS runs,
                      COALESCE(SUM(estimated_cost_gbp), 0) AS total_cost_gbp,
                      COALESCE(AVG(CASE WHEN quality_passed THEN 1.0 ELSE 0.0 END), 1.0) AS pass_rate,
                      SUM(CASE WHEN escalation_flag THEN 1 ELSE 0 END) AS escalations
               FROM doodoc.ai_runs"""
        ).fetchone()
        flags = conn.execute("SELECT * FROM doodoc.feature_flags ORDER BY key").fetchall()

        return {
            "staff_actor": {"id": str(actor["id"]), "role": actor["role"]},
            "privacy_notice": "Customer financial records are hidden from staff overview by default.",
            "commercial": {
                "registered_users": total_users,
                "paid_users": paid_users,
                "mrr_gbp": f"{mrr:.2f}",
                "plan_breakdown": [dict(r) for r in sub_rows],
            },
            "cloud_health": {
                "api": "healthy",
                "postgresql": "connected",
                "region": "uksouth",
            },
            "tax_policy": {
                "pending_regulatory_changes": pending_changes,
                "pending_rule_versions": pending_rules,
            },
            "ai_and_quality": {
                "total_runs": ai_stats["runs"],
                "total_cost_gbp": str(ai_stats["total_cost_gbp"]),
                "quality_pass_rate": round(float(ai_stats["pass_rate"]) * 100, 1),
                "escalations": ai_stats["escalations"] or 0,
            },
            "feature_flags": [dict(f) for f in flags],
        }


@router.get("/policy/changes")
def list_policy_changes(staff: tuple[AuthenticatedUser, dict[str, Any]] = Depends(require_staff())) -> dict[str, Any]:
    with raw_transaction() as conn:
        changes = conn.execute("SELECT * FROM doodoc.regulatory_changes ORDER BY detected_at DESC LIMIT 50").fetchall()
        rules = conn.execute(
            """SELECT v.*, r.title, r.jurisdiction
               FROM doodoc.tax_rule_versions v
               JOIN doodoc.tax_rules r ON r.id = v.rule_id
               ORDER BY v.created_at DESC LIMIT 50"""
        ).fetchall()
        return {"regulatory_changes": [dict(c) for c in changes], "rule_versions": [dict(r) for r in rules]}


@router.post("/policy/rules/{version_id}/approve")
def approve_tax_rule_version(
    version_id: UUID,
    staff: tuple[AuthenticatedUser, dict[str, Any]] = Depends(require_staff(("admin", "tax_reviewer"))),
) -> dict[str, Any]:
    _, actor = staff
    with raw_transaction() as conn:
        row = conn.execute(
            """UPDATE doodoc.tax_rule_versions
               SET review_status = 'active', approved_by = %s, approved_at = %s
               WHERE id = %s RETURNING *""",
            (actor["id"], datetime.now(timezone.utc), version_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Tax rule version not found")
        log_audit(
            conn,
            owner_id=None,
            actor_id=str(actor["id"]),
            actor_role=actor["role"],
            action="policy.rule_approved",
            resource_type="tax_rule_version",
            resource_id=str(version_id),
        )
        return dict(row)


@router.post("/policy/rules/{version_id}/rollback")
def rollback_tax_rule_version(
    version_id: UUID,
    staff: tuple[AuthenticatedUser, dict[str, Any]] = Depends(require_staff(("admin", "tax_reviewer"))),
) -> dict[str, Any]:
    _, actor = staff
    with raw_transaction() as conn:
        row = conn.execute(
            "UPDATE doodoc.tax_rule_versions SET review_status = 'rolled_back' WHERE id = %s RETURNING *",
            (version_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Tax rule version not found")
        log_audit(
            conn,
            owner_id=None,
            actor_id=str(actor["id"]),
            actor_role=actor["role"],
            action="policy.rule_rolled_back",
            resource_type="tax_rule_version",
            resource_id=str(version_id),
        )
        return dict(row)


@router.get("/security/audit")
def list_audit_events(staff: tuple[AuthenticatedUser, dict[str, Any]] = Depends(require_staff())) -> list[dict[str, Any]]:
    with raw_transaction() as conn:
        rows = conn.execute(
            """SELECT id, actor_id, actor_role, action, resource_type, resource_id, trace_id, metadata, created_at
               FROM doodoc.audit_events ORDER BY created_at DESC LIMIT 100"""
        ).fetchall()
        return [dict(r) for r in rows]


@router.put("/feature-flags/{key}")
def update_feature_flag(
    key: str,
    payload: FeatureFlagUpdate,
    staff: tuple[AuthenticatedUser, dict[str, Any]] = Depends(require_staff(("admin", "security_officer"))),
) -> dict[str, Any]:
    _, actor = staff
    with raw_transaction() as conn:
        row = conn.execute(
            """INSERT INTO doodoc.feature_flags (key, enabled, updated_by, updated_at)
               VALUES (%s, %s, %s, now())
               ON CONFLICT (key) DO UPDATE SET enabled = EXCLUDED.enabled, updated_by = EXCLUDED.updated_by, updated_at = now()
               RETURNING *""",
            (key, payload.enabled, str(actor["id"])),
        ).fetchone()
        log_audit(
            conn,
            owner_id=None,
            actor_id=str(actor["id"]),
            actor_role=actor["role"],
            action="feature_flag.updated",
            resource_type="feature_flag",
            resource_id=key,
            metadata={"enabled": payload.enabled},
        )
        return dict(row)
