"""DooDoc AI Department: 12-Role Governed Orchestrator (Blueprint Part G §23-24).

One governed gateway routing across 12 specialist roles.
Agents NEVER edit live tax rules, submit unapproved returns, move customer money,
or bypass tenant isolation. Computations ALWAYS invoke the deterministic tax engine.
"""

from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from ..config import get_settings
from ..tax_engine import PersonalTaxInput, calculate_personal_tax, gbp_to_pence

AGENT_ROSTER: list[dict[str, Any]] = [
    {"id": "01_tax_research", "code": "01", "name": "Tax Research", "responsibility": "Retrieve official tax sources and explain verified knowledge", "tools": ["knowledge_search"]},
    {"id": "02_policy_monitoring", "code": "02", "name": "Policy Monitoring", "responsibility": "Detect daily legislative and guidance changes", "tools": ["regulatory_diff"]},
    {"id": "03_document_intelligence", "code": "03", "name": "Document Intelligence", "responsibility": "Extract and classify supported records", "tools": ["document_parser"]},
    {"id": "04_verification", "code": "04", "name": "Verification", "responsibility": "Check evidence, discrepancies and missing fields", "tools": ["evidence_audit"]},
    {"id": "05_tax_calculation", "code": "05", "name": "Tax Calculation", "responsibility": "Invoke the approved deterministic calculation engine", "tools": ["deterministic_tax_engine"]},
    {"id": "06_tax_planning", "code": "06", "name": "Tax Planning", "responsibility": "Screen eligibility and run scenario comparisons", "tools": ["scenario_engine"]},
    {"id": "07_financial_coach", "code": "07", "name": "Financial Coach", "responsibility": "Explain spending, income and cash-flow trends", "tools": ["ledger_summary"]},
    {"id": "08_savings_coach", "code": "08", "name": "Savings Coach", "responsibility": "Track customer-defined saving habits and targets", "tools": ["savings_tracker"]},
    {"id": "09_education", "code": "09", "name": "Education", "responsibility": "Deliver reviewed lessons and contextual explanations", "tools": ["academy_lessons"]},
    {"id": "10_tax_return", "code": "10", "name": "Tax Return", "responsibility": "Prepare mapped draft returns and check completeness", "tools": ["return_validator"]},
    {"id": "11_tax_refund", "code": "11", "name": "Tax Refund", "responsibility": "Identify potential overpayments and applicable routes", "tools": ["refund_scanner"]},
    {"id": "12_compliance", "code": "12", "name": "Compliance", "responsibility": "Flag legal, privacy and service-perimeter risks", "tools": ["perimeter_guard"]},
]

_PII_PATTERNS = [
    (re.compile(r"\b[A-CEGHJ-PR-TW-Z]{2}\s?\d{2}\s?\d{2}\s?\d{2}\s?[A-D]\b", re.I), "[REDACTED_NINO]"),
    (re.compile(r"\b\d{10}\b"), "[REDACTED_UTR_OR_NUM]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED_EMAIL]"),
]

_REGULATED_ADVICE_RE = re.compile(
    r"\b(which\s+stock|what\s+fund|invest\s+my|pick\s+a\s+pension\s+provider|debt\s+management\s+plan|iva|bankruptcy|guarantee\s+refund)\b",
    re.I,
)


def redact_pii(text: str) -> str:
    cleaned = text or ""
    for pat, repl in _PII_PATTERNS:
        cleaned = pat.sub(repl, cleaned)
    return cleaned


def route_agent_role(message: str) -> str:
    q = message.lower()
    if any(k in q for k in ("refund", "overpay", "p800", "emergency code", "cis")):
        return "11_tax_refund"
    if any(k in q for k in ("sa100", "sa103", "ct600", "vat return", "file", "submit", "mtd", "quarterly")):
        return "10_tax_return"
    if any(k in q for k in ("ev", "electric vehicle", "relief", "grant", "scenario", "pension", "isa", "marriage allowance", "gift aid")):
        return "06_tax_planning"
    if any(k in q for k in ("calculate", "how much tax", "class 4", "income tax", "personal allowance", "profit")):
        return "05_tax_calculation"
    if any(k in q for k in ("save", "saving", "emergency fund", "reserve", "discipline", "goal")):
        return "08_savings_coach"
    if any(k in q for k in ("spend", "cash flow", "budget", "expense", "income", "remaining cash")):
        return "07_financial_coach"
    if any(k in q for k in ("receipt", "p60", "document", "ocr", "upload", "invoice")):
        return "03_document_intelligence"
    if any(k in q for k in ("lesson", "learn", "academy", "explain", "what is")):
        return "09_education"
    if any(k in q for k in ("rule", "budget announcement", "law", "legislation", "hmrc")):
        return "01_tax_research"
    return "07_financial_coach"


@dataclass
class OrchestratorResult:
    trace_id: str
    agent_role: str
    reply: str
    citations: list[str]
    escalation_flag: bool
    compliance_note: str
    model_name: str
    latency_ms: int
    estimated_cost_gbp: float
    deterministic_data: dict[str, Any] | None = None


async def run_orchestrated_chat(
    *,
    message: str,
    context: dict[str, Any],
    use_foundry: bool = True,
) -> OrchestratorResult:
    t0 = time.perf_counter()
    trace_id = str(uuid4())
    safe_msg = redact_pii(message.strip())
    role = route_agent_role(safe_msg)
    escalation = bool(_REGULATED_ADVICE_RE.search(safe_msg))
    citations: list[str] = ["https://www.gov.uk/income-tax-rates"]
    det_data: dict[str, Any] | None = None

    # Role 05 / 07 / 08 / 11 ground answers in deterministic figures from the customer's ledger
    summary = context.get("financial_summary") or {}
    month_data = summary.get("month") or {}
    reserve_data = summary.get("tax_reserve") or {}
    ytd_income_p = gbp_to_pence(context.get("ytd_income_gbp", 0))
    ytd_expense_p = gbp_to_pence(context.get("ytd_expenses_gbp", 0))

    if role in {"05_tax_calculation", "06_tax_planning", "11_tax_refund"}:
        det_data = calculate_personal_tax(
            PersonalTaxInput(
                tax_year="2026-27",
                jurisdiction=context.get("jurisdiction") or "england_wales_ni",
                trading_revenue_pence=ytd_income_p,
                trading_expenses_pence=ytd_expense_p,
                tax_reserve_pence=gbp_to_pence(reserve_data.get("current_reserve_gbp", 0)),
            )
        )

    # Compliance perimeter check (Agent 12)
    compliance_note = (
        "Escalation flagged: regulated investment, pension product, debt advice or complex tax cases must be referred to an FCA-authorised adviser or qualified UK accountant."
        if escalation
        else "Information and deterministic estimates only; not regulated financial, pension, debt or tax advice."
    )

    # Optional live Microsoft Foundry call when configured and explicitly permitted
    settings = get_settings()
    model_name = "deterministic-governed-gateway"
    reply_text = ""

    if use_foundry and settings.foundry_project_endpoint and os.getenv("ENABLE_FOUNDRY_CALLS", "false").lower() == "true":
        try:
            from agent_framework import Agent
            from agent_framework.foundry import FoundryChatClient
            from azure.identity import AzureCliCredential, ManagedIdentityCredential

            cred = ManagedIdentityCredential() if os.getenv("AZURE_CREDENTIAL_MODE", "cli").lower() == "managed-identity" else AzureCliCredential()
            client = FoundryChatClient(project_endpoint=settings.foundry_project_endpoint, model=settings.foundry_model, credential=cred)
            agent = Agent(
                client=client,
                name=f"DooDoc-{role}",
                instructions=(
                    f"You are DooDoc role {role}. Use ONLY the verified deterministic figures below; "
                    "never invent tax rates, never promise refunds, and refer regulated advice to authorised professionals. "
                    f"Verified context: {summary} | Deterministic calc: {det_data['totals'] if det_data else 'N/A'}"
                ),
            )
            res = await agent.run(safe_msg)
            reply_text = res.text
            model_name = settings.foundry_model
            await client.close()
            await cred.close()
        except Exception:
            reply_text = ""

    if not reply_text:
        if escalation:
            reply_text = (
                "DooDoc can explain UK tax rules and model general scenarios, but specific investment, "
                "pension provider, or regulated debt advice requires an FCA-authorised adviser (or MoneyHelper for free impartial debt guidance). "
                "We have flagged this question for human/professional referral."
            )
            citations = ["https://www.moneyhelper.org.uk/", "https://www.fca.org.uk/"]
        elif role == "05_tax_calculation" and det_data:
            t = det_data["totals"]
            reply_text = (
                f"Using DooDoc's deterministic UK tax engine (rule version {det_data['tax_rule_version']}, "
                f"jurisdiction: {det_data['jurisdiction']}): on your recorded year-to-date profit of "
                f"£{det_data['intermediate']['trading_profit_gbp']}, estimated Income Tax is £{t['income_tax_gbp']} "
                f"and Class 4 NI is £{t['class4_ni_gbp']} (total £{t['total_tax_gbp']}; monthly reserve target £{t['monthly_allocation_gbp']})."
            )
        elif role == "06_tax_planning":
            reply_text = (
                "Proactive planning compares a do-nothing baseline against legitimate UK reliefs such as "
                "zero-emission EV 100% First-Year Allowance, Annual Investment Allowance, Gift Aid, Marriage Allowance, "
                "or pension tax relief. Remember: ISA contributions are NOT deductible from salary or trading profit, "
                "and you should never spend solely to reduce tax. Open the Tax Planning tab to run a side-by-side scenario."
            )
            citations = ["https://www.gov.uk/capital-allowances/business-cars", "https://www.gov.uk/individual-savings-accounts"]
        elif role == "08_savings_coach":
            reply_text = (
                f"Your current tax reserve is £{reserve_data.get('current_reserve_gbp', '0.00')} against an "
                f"estimated annual liability of £{reserve_data.get('estimated_annual_tax_gbp', '0.00')} "
                f"({reserve_data.get('coverage_pct', 0)}% covered). Keeping monthly savings and tax reserve "
                f"allocations separate from trading expenses protects your January cash flow."
            )
            citations = ["https://www.moneyhelper.org.uk/"]
        elif role == "10_tax_return":
            reply_text = (
                "DooDoc prepares SA100/SA103/SA105/CT600/VAT and MTD quarterly summaries directly from your confirmed records. "
                "Every return goes through Prepare -> Validate -> Explicit Customer Declaration -> Lock before export or HMRC sandbox submission. "
                "Note: MTD for Income Tax applies based on gross qualifying income (>£50k Apr 2026, >£30k Apr 2027, >£20k Apr 2028)."
            )
            citations = ["https://www.gov.uk/guidance/use-making-tax-digital-for-income-tax"]
        elif role == "11_tax_refund":
            reply_text = (
                "Potential overpayment checks cover PAYE emergency tax codes (W1/M1/BR), CIS subcontractor deductions, "
                "unclaimed allowable expenses, pension higher-rate relief and Marriage Allowance. Note that PAYE refund routes "
                "do not always require Self Assessment, and HMRC makes the final determination."
            )
            citations = ["https://www.gov.uk/claim-tax-refund"]
        else:
            reply_text = (
                f"This month you have recorded £{month_data.get('income_gbp', '0.00')} income, "
                f"£{month_data.get('expenses_gbp', '0.00')} expenses, and £{month_data.get('remaining_cash_gbp', '0.00')} remaining cash "
                f"after planned savings (£{month_data.get('planned_savings_gbp', '0.00')}) and tax reserve (£{month_data.get('planned_tax_reserve_gbp', '0.00')}). "
                "Remember: transfers and loan proceeds are excluded from taxable income."
            )
            citations = ["https://www.gov.uk/expenses-if-youre-self-employed"]

    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
    return OrchestratorResult(
        trace_id=trace_id,
        agent_role=role,
        reply=reply_text,
        citations=citations,
        escalation_flag=escalation,
        compliance_note=compliance_note,
        model_name=model_name,
        latency_ms=latency_ms,
        estimated_cost_gbp=0.0 if model_name == "deterministic-governed-gateway" else 0.0012,
        deterministic_data=det_data["totals"] if det_data else None,
    )
