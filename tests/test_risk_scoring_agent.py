import pytest

from tests.conftest import FakeLLM
from underwriting.agents.risk_scoring import risk_scoring_agent

# Synthetic intake output for a complete, supported application (DESIGN.md 5.1).
INTAKE = {
    "applicant_id": "CUST-1001",
    "full_name": "Daniel Okafor",
    "property_address": "18 Maple Court",
    "coverage_type": "homeowners",
    "property_type": "single_family",
    "year_built": 2015,
    "construction_type": "masonry",
    "dwelling_coverage_amount": 350000,
    "square_feet": 2100,
    "roof_age_years": 9,
    "occupancy": "owner",
    "self_reported_claims": [],
    "missing_fields": [],
}

# Synthetic enrichment output that agrees with INTAKE: no data gaps, no discrepancies
# (DESIGN.md 5.2).
ENRICHMENT = {
    "credit_band": "excellent",
    "claims_history": [],
    "property_records": {"year_built": 2015, "roof_age_years": 9, "construction_type": "masonry"},
    "hazards": {"flood_zone": False, "wildfire_risk": "low", "fire_station_miles": 1.2},
    "inspection": None,
    "data_gaps": [],
    "discrepancies": [],
    "summary": "Low-risk newer masonry home with no claims.",
}

# What the LLM returns (DESIGN.md 5.3). risk_level is not here: code sets it from the score.
VALID_RISK_JSON = (
    '{"risk_score": 0.2, "risk_factors": [], "mitigating_factors": ["masonry"], '
    '"rationale": "Newer masonry home, clean history."}'
)


# ---------- happy path ----------
def test_risk_scoring_agent_returns_llm_risk_score():
    result = risk_scoring_agent(INTAKE, ENRICHMENT, llm=FakeLLM([VALID_RISK_JSON]))

    assert result["risk_score"] == pytest.approx(0.2)
