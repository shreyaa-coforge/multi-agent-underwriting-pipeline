"""Pydantic schemas for each case record section."""

from pydantic import BaseModel, Field


class RiskOutput(BaseModel):
    risk_score: float = Field(le=1)
    risk_level: str
    risk_factors: list[str]
    mitigating_factors: list[str]
    rationale: str
