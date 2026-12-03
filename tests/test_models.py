import pytest
from pydantic import ValidationError

from underwriting.models import IntakeOutput, RecommendationOutput, RiskOutput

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


# ---------- RecommendationOutput ----------
def test_recommendation_output_unknown_decision_raises_validation_error():
    with pytest.raises(ValidationError):
        RecommendationOutput(decision="maybe", reasons=["Synthetic."], guardrail_applied=None)


# ---------- IntakeOutput ----------
def test_intake_output_valid_data_builds():
    assert IntakeOutput(**VALID_INTAKE).year_built == 2015


def test_intake_output_property_type_outside_allowed_values_raises_validation_error():
    with pytest.raises(ValidationError):
        IntakeOutput(**{**VALID_INTAKE, "property_type": "castle"})


def test_intake_output_construction_type_outside_allowed_values_raises_validation_error():
    with pytest.raises(ValidationError):
        IntakeOutput(**{**VALID_INTAKE, "construction_type": "straw"})
