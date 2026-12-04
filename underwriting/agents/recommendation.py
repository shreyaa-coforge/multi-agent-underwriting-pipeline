"""Recommendation agent: approve, deny, or refer, with guardrails in code (DESIGN.md 5.4)."""

from typing import Any

from underwriting.llm.base import LLMClient


def recommendation_agent(
    intake: dict[str, Any] | None, risk: dict[str, Any] | None, llm: LLMClient
) -> dict[str, Any]:
    raise NotImplementedError
