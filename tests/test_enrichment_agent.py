import copy

import pytest

from tests.conftest import FakeLLM
from underwriting.agents.enrichment import enrichment_agent
from underwriting.llm.base import InvalidLLMOutputError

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

# Sources where a missing applicant is a data gap. Inspection reports are left out on
# purpose: most homes have none, so a missing report is not a gap (DESIGN.md 5.2).
GAP_SOURCES = ["credit_bureau", "claims_history", "property_records", "hazard_data"]


# INTAKE says no claims, but the claims history has two: enrichment must flag the mismatch.
SOURCES_WITH_UNREPORTED_CLAIMS = {
    **SOURCES,
    "claims_history": {
        "CUST-1001": [
            {"year": 2019, "type": "wind", "payout": 4200.0},
            {"year": 2021, "type": "water", "payout": 15000.0},
        ]
    },
}


# INTAKE says the roof is 9 years old; records say 14. Exactly 5 years apart, which is the
# DESIGN.md 5.2 threshold ("5 years or more apart"), so it must be flagged.
SOURCES_WITH_OLDER_ROOF = {
    **SOURCES,
    "property_records": {
        "CUST-1001": {"year_built": 2015, "roof_age_years": 14, "construction_type": "masonry"}
    },
}


# INTAKE says built 2015; records say 2011. Only 4 years apart, below the DESIGN.md 5.2
# threshold ("5 years or more apart"), so it must not be flagged.
SOURCES_WITH_YEAR_BUILT_FOUR_OFF = {
    **SOURCES,
    "property_records": {
        "CUST-1001": {"year_built": 2011, "roof_age_years": 9, "construction_type": "masonry"}
    },
}


def _sources_without_applicant(source: str) -> dict:
    """A copy of SOURCES with CUST-1001 removed from one source only."""
    return {
        name: {key: value for key, value in records.items() if name != source or key != "CUST-1001"}
        for name, records in SOURCES.items()
    }


# ---------- happy path ----------
def test_enrichment_agent_returns_credit_band_from_credit_bureau():
    result = enrichment_agent(INTAKE, llm=FakeLLM([SUMMARY_JSON]), sources=SOURCES)

    assert result["credit_band"] == "excellent"


def test_enrichment_agent_returns_llm_summary():
    result = enrichment_agent(INTAKE, llm=FakeLLM([SUMMARY_JSON]), sources=SOURCES)

    assert result["summary"] == "Low-risk newer home."


# ---------- data gaps ----------
@pytest.mark.parametrize("source", GAP_SOURCES, ids=GAP_SOURCES)
def test_enrichment_agent_missing_source_entry_is_in_data_gaps(source):
    sources = _sources_without_applicant(source)

    result = enrichment_agent(INTAKE, llm=FakeLLM([SUMMARY_JSON]), sources=sources)

    assert source in result["data_gaps"]


def test_enrichment_agent_no_inspection_report_is_not_a_data_gap():
    # SOURCES has no inspection report for CUST-1001, which is normal (DESIGN.md 5.2).
    result = enrichment_agent(INTAKE, llm=FakeLLM([SUMMARY_JSON]), sources=SOURCES)

    assert "inspection_reports" not in result["data_gaps"]


# ---------- discrepancies ----------
def test_enrichment_agent_unreported_claim_appears_in_discrepancies():
    result = enrichment_agent(
        INTAKE, llm=FakeLLM([SUMMARY_JSON]), sources=SOURCES_WITH_UNREPORTED_CLAIMS
    )

    assert [d["field"] for d in result["discrepancies"]] == ["self_reported_claims"]


def test_enrichment_agent_roof_age_five_years_off_appears_in_discrepancies():
    result = enrichment_agent(INTAKE, llm=FakeLLM([SUMMARY_JSON]), sources=SOURCES_WITH_OLDER_ROOF)

    assert "roof_age_years" in [d["field"] for d in result["discrepancies"]]


def test_enrichment_agent_year_built_four_years_off_is_not_a_discrepancy():
    result = enrichment_agent(
        INTAKE, llm=FakeLLM([SUMMARY_JSON]), sources=SOURCES_WITH_YEAR_BUILT_FOUR_OFF
    )

    assert result["discrepancies"] == []


# ---------- invalid LLM output ----------
def test_enrichment_agent_malformed_json_raises_invalid_llm_output_error():
    llm = FakeLLM(["not json"])

    with pytest.raises(InvalidLLMOutputError):
        enrichment_agent(INTAKE, llm=llm, sources=SOURCES)


# ---------- inputs ----------
def test_enrichment_agent_does_not_mutate_intake():
    intake = copy.deepcopy(INTAKE)

    enrichment_agent(intake, llm=FakeLLM([SUMMARY_JSON]), sources=SOURCES)

    assert intake == INTAKE
