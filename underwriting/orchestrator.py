"""Orchestrator: runs the agents in a fixed order and owns the case record (DESIGN.md 3, 7)."""

import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from underwriting.agents.enrichment import enrichment_agent
from underwriting.agents.intake import intake_agent
from underwriting.agents.recommendation import recommendation_agent
from underwriting.agents.risk_scoring import risk_scoring_agent
from underwriting.llm.base import LLMClient
from underwriting.store import CaseStore
from underwriting.tracing import Tracer


def run_case(
    raw_application: dict[str, Any],
    llm: LLMClient,
    store: CaseStore,
    sources: dict[str, dict[str, Any]],
    tracer: Tracer | None = None,
) -> dict[str, Any]:
    started = time.monotonic()
    now = datetime.now(UTC).isoformat()
    # Case record shape from DESIGN.md 8; each agent's section starts empty.
    case = {
        "case_id": raw_application["application_id"],
        "status": "in_progress",
        "created_at": now,
        "updated_at": now,
        "raw_application": raw_application,
        "intake": None,
        "enrichment": None,
        "risk": None,
        "recommendation": None,
        "errors": [],
        "escalation": None,
    }
    # The record is saved after every step (DESIGN.md 2).
    store.save(case)
    # Intake sees only the raw application (DESIGN.md 4).
    intake_inputs = {"raw_application": case["raw_application"]}
    case["intake"] = _run_agent(
        tracer, case["case_id"], 1, "intake", intake_inputs, llm,
        lambda client: intake_agent(intake_inputs["raw_application"], client),
    )
    store.save(case)
    # Missing fields mean G2 will refer the case, so enrichment and risk scoring are skipped
    # (DESIGN.md 7.3). Recommendation still runs below.
    if not case["intake"]["missing_fields"]:
        # Enrichment sees only the intake section, plus the mock sources (DESIGN.md 4).
        enrichment_inputs = {"intake": case["intake"]}
        case["enrichment"] = _run_agent(
            tracer, case["case_id"], 2, "enrichment", enrichment_inputs, llm,
            lambda client: enrichment_agent(enrichment_inputs["intake"], client, sources),
        )
        store.save(case)
    if case["enrichment"] is not None:
        # Risk scoring sees only the intake and enrichment sections (DESIGN.md 4).
        risk_inputs = {"intake": case["intake"], "enrichment": case["enrichment"]}
        case["risk"] = _run_agent(
            tracer, case["case_id"], 3, "risk_scoring", risk_inputs, llm,
            lambda client: risk_scoring_agent(
                risk_inputs["intake"], risk_inputs["enrichment"], client
            ),
        )
        store.save(case)
    # Recommendation always runs; its guardrails handle a missing intake or risk (DESIGN.md 5.4).
    recommendation_inputs = {"intake": case["intake"], "risk": case["risk"]}
    case["recommendation"] = _run_agent(
        tracer, case["case_id"], 4, "recommendation", recommendation_inputs, llm,
        lambda client: recommendation_agent(
            recommendation_inputs["intake"], recommendation_inputs["risk"], client
        ),
    )
    # complete for approve or deny, referred for refer (DESIGN.md 8).
    decision = case["recommendation"]["decision"]
    case["status"] = "referred" if decision == "refer" else "complete"
    store.save(case)
    # A referred case goes to a human underwriter through the review queue (DESIGN.md 8).
    if decision == "refer":
        reasons = case["recommendation"]["reasons"]
        store.add_to_review_queue(case["case_id"], reasons[0] if reasons else "refer")
    # One closing trace line with the case's totals (DESIGN.md 9).
    if tracer is not None:
        tracer.summary(
            case_id=case["case_id"],
            status=case["status"],
            decision=decision,
            duration_ms=round((time.monotonic() - started) * 1000),
        )
    return case


def _run_agent(
    tracer: Tracer | None,
    case_id: str,
    step: int,
    agent: str,
    inputs: dict[str, Any],
    llm: LLMClient,
    call: Callable[[LLMClient], dict[str, Any]],
) -> dict[str, Any]:
    """Run one agent attempt, through the tracer when there is one."""
    if tracer is None:
        return call(llm)
    return tracer.run(
        case_id=case_id, step=step, agent=agent, attempt=1, inputs=inputs, llm=llm, call=call
    )
