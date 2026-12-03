"""Pydantic schemas for each case record section."""

from typing import Literal

from pydantic import BaseModel, Field


class IntakeOutput(BaseModel):
    applicant_id: str
    full_name: str | None = None
    property_address: str | None = None
    coverage_type: str | None = None
    property_type: Literal["single_family", "condo", "townhouse", "multi_family"] | None = None
    year_built: int | None = None
    construction_type: Literal["frame", "masonry", "fire_resistive"] | None = None
    dwelling_coverage_amount: float | None = None
    square_feet: int | None = None
    roof_age_years: int | None = None
    occupancy: str | None = None
    self_reported_claims: list | None = None
    missing_fields: list[str]


class EnrichmentOutput(BaseModel):
    credit_band: str | None
    claims_history: list | None
    property_records: dict | None
    hazards: dict | None
    inspection: dict | None
    data_gaps: list[str]
    discrepancies: list
    summary: str


class RiskOutput(BaseModel):
    risk_score: float = Field(ge=0, le=1)
    risk_level: str
    risk_factors: list[str]
    mitigating_factors: list[str]
    rationale: str


class RecommendationOutput(BaseModel):
    decision: Literal["approve", "deny", "refer"]
    reasons: list[str]
    guardrail_applied: str | None
