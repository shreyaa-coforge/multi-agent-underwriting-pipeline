import pytest
from pydantic import ValidationError

from underwriting.models import EnrichmentOutput, IntakeOutput, RecommendationOutput, RiskOutput

# Synthetic applicant. Matches the DESIGN.md section 5.1 field list.
VALID_INTAKE = {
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
    "occupancy": None,
    "self_reported_claims": [],
    "missing_fields": [],
}

VALID_RISK = {
    "risk_score": 0.2,
    "risk_level": "low",
    "risk_factors": ["roof_age"],
    "mitigating_factors": [],
    "rationale": "Synthetic example.",
}

# Synthetic records for the same applicant. Matches the DESIGN.md section 5.2 field list.
VALID_ENRICHMENT = {
    "credit_band": "excellent",
    "claims_history": [],
    "property_records": {"year_built": 2015, "roof_age_years": 9, "construction_type": "masonry"},
    "hazards": {"flood_zone": False, "wildfire_risk": "low", "fire_station_miles": 1.2},
    "inspection": None,
    "data_gaps": [],
    "discrepancies": [],
    "summary": "Synthetic summary: newer masonry home, no claims, low hazards.",
}

VALID_RECOMMENDATION = {
    "decision": "approve",
    "reasons": ["Synthetic reason: low risk score."],
    "guardrail_applied": None,
}

# risk_level is left out: code computes it from risk_score, the LLM never supplies it.
RISK_LLM_FIELDS = ["risk_score", "risk_factors", "mitigating_factors", "rationale"]


# ---------- RiskOutput ----------
def test_risk_output_score_above_one_raises_validation_error():
    with pytest.raises(ValidationError):
        RiskOutput(
            risk_score=1.4,
            risk_level="high",
            risk_factors=["roof_age"],
            mitigating_factors=[],
            rationale="Synthetic example.",
        )


def test_risk_output_score_below_zero_raises_validation_error():
    with pytest.raises(ValidationError):
        RiskOutput(**{**VALID_RISK, "risk_score": -0.1})


def test_risk_output_valid_data_builds():
    assert RiskOutput(**VALID_RISK).risk_score == pytest.approx(0.2)


@pytest.mark.parametrize("field", RISK_LLM_FIELDS, ids=RISK_LLM_FIELDS)
def test_risk_output_missing_required_field_raises_validation_error(field):
    data = {k: v for k, v in VALID_RISK.items() if k != field}

    with pytest.raises(ValidationError):
        RiskOutput(**data)


# ---------- EnrichmentOutput ----------
def test_enrichment_output_valid_data_builds():
    assert EnrichmentOutput(**VALID_ENRICHMENT).credit_band == "excellent"


# ---------- RecommendationOutput ----------
def test_recommendation_output_unknown_decision_raises_validation_error():
    with pytest.raises(ValidationError):
        RecommendationOutput(decision="maybe", reasons=["Synthetic."], guardrail_applied=None)


def test_recommendation_output_valid_data_builds():
    assert RecommendationOutput(**VALID_RECOMMENDATION).decision == "approve"


def test_recommendation_output_missing_decision_raises_validation_error():
    data = {k: v for k, v in VALID_RECOMMENDATION.items() if k != "decision"}

    with pytest.raises(ValidationError):
        RecommendationOutput(**data)


# ---------- IntakeOutput ----------
def test_intake_output_valid_data_builds():
    assert IntakeOutput(**VALID_INTAKE).year_built == 2015


def test_intake_output_property_type_outside_allowed_values_raises_validation_error():
    with pytest.raises(ValidationError):
        IntakeOutput(**{**VALID_INTAKE, "property_type": "castle"})


def test_intake_output_construction_type_outside_allowed_values_raises_validation_error():
    with pytest.raises(ValidationError):
        IntakeOutput(**{**VALID_INTAKE, "construction_type": "straw"})
