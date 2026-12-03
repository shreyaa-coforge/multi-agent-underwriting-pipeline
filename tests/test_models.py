import pytest
from pydantic import ValidationError

from underwriting.models import RiskOutput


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
