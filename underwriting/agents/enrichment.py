"""Enrichment agent: looks the applicant up in the mock sources (DESIGN.md 5.2)."""

import json
from typing import Any

from underwriting.llm.base import LLMClient
from underwriting.models import EnrichmentOutput

# Inspection reports are not here: most homes have none, so a missing one is not a gap.
GAP_SOURCES = ["credit_bureau", "claims_history", "property_records", "hazard_data"]

SYSTEM_PROMPT = """You review external records gathered for a property insurance application.

Write a short summary (two or three sentences) of the findings that matter for risk:
claims, roof age, construction, hazards, credit, inspection findings, data gaps, and any
disagreement between the application and the records. Use only the findings given.

Return JSON only: {"summary": "..."}"""


def enrichment_agent(
    intake: dict[str, Any], llm: LLMClient, sources: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    applicant_id = intake["applicant_id"]
    findings = {
        "credit_band": sources["credit_bureau"].get(applicant_id),
        "claims_history": sources["claims_history"].get(applicant_id),
        "property_records": sources["property_records"].get(applicant_id),
        "hazards": sources["hazard_data"].get(applicant_id),
        "inspection": sources["inspection_reports"].get(applicant_id),
        # A missing entry is a gap; an empty claims list is "confirmed no claims", not a gap.
        "data_gaps": [name for name in GAP_SOURCES if applicant_id not in sources[name]],
    }
    findings["discrepancies"] = _discrepancies(intake, findings["claims_history"])
    user = f"<findings>\n{json.dumps(findings, indent=2)}\n</findings>"
    response = llm.complete(SYSTEM_PROMPT, user)
    summary = json.loads(response.text)["summary"]
    return EnrichmentOutput(**findings, summary=summary).model_dump()


def _discrepancies(
    intake: dict[str, Any], claims_history: list[dict[str, Any]] | None
) -> list[dict[str, Any]]:
    """Where the application and the records disagree (DESIGN.md 5.2)."""
    found = []
    reported = intake.get("self_reported_claims")
    # Skip when the applicant didn't state claims (null) or the history wasn't found (a gap).
    if reported is not None and claims_history is not None and len(reported) != len(claims_history):
        found.append(
            {
                "field": "self_reported_claims",
                "applicant_value": len(reported),
                "record_value": len(claims_history),
            }
        )
    return found
