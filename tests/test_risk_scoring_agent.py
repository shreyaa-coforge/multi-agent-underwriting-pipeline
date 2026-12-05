import copy
import json

import pytest

from tests.conftest import FakeLLM
from underwriting.agents.risk_scoring import risk_scoring_agent
from underwriting.llm.base import InvalidLLMOutputError, LLMTimeoutError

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

# Score -> level at and around the DESIGN.md 5.3 boundaries (below 0.4 low, 0.4 to 0.7
# medium, above 0.7 high).
LEVEL_CASES = [(0.39, "low"), (0.4, "medium"), (0.7, "medium"), (0.71, "high")]
LEVEL_IDS = ["0.39-low", "0.4-medium", "0.7-medium", "0.71-high"]


# A data gap (DESIGN.md 5.2) with a name that appears nowhere else in the inputs, so the
# test fails if data_gaps is not sent ("claims_history" is also a field name).
SENTINEL_GAP = "SENTINEL_GAP_SOURCE"
ENRICHMENT_WITH_SENTINEL_GAP = {**ENRICHMENT, "data_gaps": [SENTINEL_GAP]}

# The LLM sends a level that contradicts its own score; code must set the level from the score.
HIGH_SCORE_LOW_LEVEL_JSON = json.dumps(
    {**json.loads(VALID_RISK_JSON), "risk_score": 0.9, "risk_level": "low"}
)


def _risk_json_with_score(score: float) -> str:
    """VALID_RISK_JSON with risk_score replaced."""
    return json.dumps({**json.loads(VALID_RISK_JSON), "risk_score": score})


# ---------- happy path ----------
def test_risk_scoring_agent_returns_llm_risk_score():
    result = risk_scoring_agent(INTAKE, ENRICHMENT, llm=FakeLLM([VALID_RISK_JSON]))

    assert result["risk_score"] == pytest.approx(0.2)


# ---------- what the LLM sees ----------
def test_risk_scoring_agent_sends_data_gaps_to_llm():
    llm = FakeLLM([VALID_RISK_JSON])

    risk_scoring_agent(INTAKE, ENRICHMENT_WITH_SENTINEL_GAP, llm=llm)

    _system, user = llm.calls[0]
    assert SENTINEL_GAP in user


# ---------- inputs ----------
def test_risk_scoring_agent_does_not_mutate_enrichment():
    enrichment = copy.deepcopy(ENRICHMENT)

    risk_scoring_agent(INTAKE, enrichment, llm=FakeLLM([VALID_RISK_JSON]))

    assert enrichment == ENRICHMENT


# ---------- risk level ----------
@pytest.mark.parametrize(("score", "level"), LEVEL_CASES, ids=LEVEL_IDS)
def test_risk_scoring_agent_risk_level_from_score(score, level):
    llm = FakeLLM([_risk_json_with_score(score)])

    result = risk_scoring_agent(INTAKE, ENRICHMENT, llm=llm)

    assert result["risk_level"] == level


def test_risk_scoring_agent_ignores_risk_level_from_llm():
    llm = FakeLLM([HIGH_SCORE_LOW_LEVEL_JSON])

    result = risk_scoring_agent(INTAKE, ENRICHMENT, llm=llm)

    assert result["risk_level"] == "high"


# ---------- invalid LLM output ----------
def test_risk_scoring_agent_score_above_one_raises_invalid_llm_output_error():
    # risk_score must be 0 to 1 (DESIGN.md 5.3).
    llm = FakeLLM([_risk_json_with_score(1.4)])

    with pytest.raises(InvalidLLMOutputError):
        risk_scoring_agent(INTAKE, ENRICHMENT, llm=llm)


def test_risk_scoring_agent_malformed_json_raises_invalid_llm_output_error():
    llm = FakeLLM(["not json"])

    with pytest.raises(InvalidLLMOutputError):
        risk_scoring_agent(INTAKE, ENRICHMENT, llm=llm)


# ---------- LLM errors ----------
def test_risk_scoring_agent_timeout_propagates():
    # The agent must not catch or retry a timeout; retry is the orchestrator's job (DESIGN.md 7).
    llm = FakeLLM([LLMTimeoutError()])

    with pytest.raises(LLMTimeoutError):
        risk_scoring_agent(INTAKE, ENRICHMENT, llm=llm)
