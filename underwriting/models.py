"""Pydantic schemas for each case record section."""

from pydantic import BaseModel


class RiskOutput(BaseModel):
    risk_score: float
    risk_level: str
    risk_factors: list[str]
    mitigating_factors: list[str]
    rationale: str
