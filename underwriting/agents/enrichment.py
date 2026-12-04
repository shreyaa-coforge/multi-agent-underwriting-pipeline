"""Enrichment agent: looks the applicant up in the mock sources (DESIGN.md 5.2)."""

import json
from typing import Any

from pydantic import ValidationError

from underwriting.llm.base import InvalidLLMOutputError, LLMClient
from underwriting.models import EnrichmentOutput

# Inspection reports are not here: most homes have none, so a missing one is not a gap.
GAP_SOURCES = ["credit_bureau", "claims_history", "property_records", "hazard_data"]

# Compared with property records; flagged when 5 or more years apart (DESIGN.md 5.2).
YEAR_FIELDS = ["roof_age_years", "year_built"]
YEAR_TOLERANCE = 5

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
    findings["discrepancies"] = _discrepancies(
        intake, findings["claims_history"], findings["property_records"]
    )
    user = f"<findings>\n{json.dumps(findings, indent=2)}\n</findings>"
    response = llm.complete(SYSTEM_PROMPT, user)
    try:
        answer = json.loads(response.text)
    except json.JSONDecodeError as error:
        raise InvalidLLMOutputError(f"Enrichment answer is not valid JSON: {error}") from error
    if not isinstance(answer, dict) or "summary" not in answer:
        raise InvalidLLMOutputError("Enrichment answer is not a JSON object with a summary")
    try:
        output = EnrichmentOutput(**findings, summary=answer["summary"])
    except ValidationError as error:
        raise InvalidLLMOutputError(f"Enrichment answer failed validation: {error}") from error
    return output.model_dump()


def _discrepancies(
    intake: dict[str, Any],
    claims_history: list[dict[str, Any]] | None,
    property_records: dict[str, Any] | None,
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
    # Skip when the property records weren't found (a gap) or the applicant didn't state a value.
    for field in YEAR_FIELDS:
        stated = intake.get(field)
        recorded = (property_records or {}).get(field)
        if stated is not None and recorded is not None and abs(stated - recorded) >= YEAR_TOLERANCE:
            found.append({"field": field, "applicant_value": stated, "record_value": recorded})
    return found
