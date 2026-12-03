import json

from tests.conftest import FakeLLM
from underwriting.agents.intake import intake_agent

# Synthetic application.
RAW_APP = {
    "application_id": "APP-001",
    "applicant_id": "CUST-1001",
    "text": (
        "Daniel Okafor. Homeowners insurance for my single-family brick house at "
        "18 Maple Court, built 2015. Coverage $350,000. No claims."
    ),
    "submitted_at": "2026-12-03T14:21:58Z",
}

# What a correct LLM extraction of RAW_APP looks like. square_feet, roof_age_years, and
# occupancy are null because the text doesn't state them (DESIGN.md 5.1: never guess).
VALID_INTAKE_JSON = json.dumps(
    {
        "full_name": "Daniel Okafor",
        "property_address": "18 Maple Court",
        "coverage_type": "homeowners",
        "property_type": "single_family",
        "year_built": 2015,
        "construction_type": "masonry",
        "dwelling_coverage_amount": 350000,
        "square_feet": None,
        "roof_age_years": None,
        "occupancy": None,
        "self_reported_claims": [],
    }
)


# The LLM wrongly returns an applicant_id. The agent must ignore it and copy the one from
# the submission system (DESIGN.md 5.1).
WRONG_ID_INTAKE_JSON = json.dumps({**json.loads(VALID_INTAKE_JSON), "applicant_id": "WRONG-ID"})


# ---------- happy path ----------
def test_intake_agent_extracts_year_built():
    assert intake_agent(RAW_APP, llm=FakeLLM([VALID_INTAKE_JSON]))["year_built"] == 2015


def test_intake_agent_copies_applicant_id_from_raw_application():
    result = intake_agent(RAW_APP, llm=FakeLLM([WRONG_ID_INTAKE_JSON]))

    assert result["applicant_id"] == "CUST-1001"


def test_intake_agent_complete_application_has_no_missing_fields():
    assert intake_agent(RAW_APP, llm=FakeLLM([VALID_INTAKE_JSON]))["missing_fields"] == []
