"""Enrichment agent: looks the applicant up in the mock sources (DESIGN.md 5.2)."""

from typing import Any

from underwriting.llm.base import LLMClient


def enrichment_agent(
    intake: dict[str, Any], llm: LLMClient, sources: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    raise NotImplementedError
