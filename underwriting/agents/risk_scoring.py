"""Risk scoring agent: scores the application from intake and enrichment (DESIGN.md 5.3)."""

from typing import Any

from underwriting.llm.base import LLMClient


def risk_scoring_agent(
    intake: dict[str, Any], enrichment: dict[str, Any], llm: LLMClient
) -> dict[str, Any]:
    raise NotImplementedError
