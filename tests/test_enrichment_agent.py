from tests.conftest import FakeLLM
from underwriting.agents.enrichment import enrichment_agent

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

# Synthetic mock sources (DESIGN.md 5.2). CUST-1001 is in every source except inspection
# reports, which is normal (most homes have none). Records agree with INTAKE, so there
# are no discrepancies.
SOURCES = {
    "credit_bureau": {"CUST-1001": "excellent"},
    "claims_history": {"CUST-1001": []},
    "property_records": {
        "CUST-1001": {"year_built": 2015, "roof_age_years": 9, "construction_type": "masonry"}
    },
    "hazard_data": {
        "CUST-1001": {"flood_zone": False, "wildfire_risk": "low", "fire_station_miles": 1.2}
    },
    "inspection_reports": {},
}

SUMMARY_JSON = '{"summary": "Low-risk newer home."}'


# ---------- happy path ----------
def test_enrichment_agent_returns_credit_band_from_credit_bureau():
    result = enrichment_agent(INTAKE, llm=FakeLLM([SUMMARY_JSON]), sources=SOURCES)

    assert result["credit_band"] == "excellent"


def test_enrichment_agent_returns_llm_summary():
    result = enrichment_agent(INTAKE, llm=FakeLLM([SUMMARY_JSON]), sources=SOURCES)

    assert result["summary"] == "Low-risk newer home."
