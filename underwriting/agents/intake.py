"""Intake agent: turns the raw application text into structured fields (DESIGN.md 5.1)."""

from typing import Any

from underwriting.llm.base import LLMClient


def intake_agent(raw_application: dict[str, Any], llm: LLMClient) -> dict[str, Any]:
    raise NotImplementedError
