"""Orchestrator: runs the agents in a fixed order and owns the case record (DESIGN.md 3, 7)."""

from datetime import UTC, datetime
from typing import Any

from underwriting.agents.enrichment import enrichment_agent
from underwriting.agents.intake import intake_agent
from underwriting.llm.base import LLMClient
from underwriting.store import CaseStore


def run_case(
    raw_application: dict[str, Any],
    llm: LLMClient,
    store: CaseStore,
    sources: dict[str, dict[str, Any]],
) -> dict[str, Any]:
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
    case["intake"] = intake_agent(case["raw_application"], llm)
    store.save(case)
    # Missing fields mean G2 will refer the case, so enrichment is skipped (DESIGN.md 7.3).
    if case["intake"]["missing_fields"]:
        return case
    # Enrichment sees only the intake section, plus the mock sources (DESIGN.md 4).
    case["enrichment"] = enrichment_agent(case["intake"], llm, sources)
    store.save(case)
    return case
