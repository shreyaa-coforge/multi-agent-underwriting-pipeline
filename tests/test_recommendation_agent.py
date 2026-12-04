from tests.conftest import FakeLLM
from underwriting.agents.recommendation import recommendation_agent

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

# Synthetic risk output for a low-risk case (DESIGN.md 5.3).
RISK = {
    "risk_score": 0.2,
    "risk_level": "low",
    "risk_factors": [],
    "mitigating_factors": ["masonry", "no claims"],
    "rationale": "Newer masonry home with no claims and excellent credit.",
}

VALID_RECOMMENDATION_JSON = '{"decision": "approve", "reasons": ["Low risk"]}'

# A required field is missing, so G2 must refer the case without an LLM call (DESIGN.md 5.4).
INTAKE_MISSING_YEAR = {**INTAKE, "year_built": None, "missing_fields": ["year_built"]}


class _ExplodingLLM:
    def complete(self, system: str, user: str):
        raise AssertionError("LLM should not be called when a guardrail applies")


_exploding_llm = _ExplodingLLM()


# ---------- happy path ----------
def test_recommendation_agent_returns_llm_decision():
    result = recommendation_agent(INTAKE, RISK, llm=FakeLLM([VALID_RECOMMENDATION_JSON]))

    assert result["decision"] == "approve"


# ---------- guardrails ----------
def test_recommendation_agent_missing_fields_returns_refer():
    result = recommendation_agent(INTAKE_MISSING_YEAR, RISK, llm=_exploding_llm)

    decision = {key: result[key] for key in ("decision", "guardrail_applied")}
    assert decision == {"decision": "refer", "guardrail_applied": "G2"}


def test_recommendation_agent_intake_none_returns_refer():
    # Intake failed, so there is no intake section (DESIGN.md 7.3); G2 still applies.
    result = recommendation_agent(None, RISK, llm=_exploding_llm)

    assert result["decision"] == "refer"


def test_recommendation_agent_missing_risk_returns_refer():
    # Risk scoring failed, so there is no risk section; G1 refers without an LLM call.
    result = recommendation_agent(INTAKE, None, llm=_exploding_llm)

    decision = {key: result[key] for key in ("decision", "guardrail_applied")}
    assert decision == {"decision": "refer", "guardrail_applied": "G1"}


def test_recommendation_agent_missing_fields_and_risk_applies_g2():
    # Both G2 and G1 apply; G2 is checked first (DESIGN.md 5.4).
    result = recommendation_agent(INTAKE_MISSING_YEAR, None, llm=_exploding_llm)

    assert result["guardrail_applied"] == "G2"
