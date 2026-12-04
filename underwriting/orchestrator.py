"""Orchestrator: runs the agents in a fixed order and owns the case record (DESIGN.md 3, 7)."""

from typing import Any

from underwriting.llm.base import LLMClient
from underwriting.store import CaseStore


def run_case(
    raw_application: dict[str, Any],
    llm: LLMClient,
    store: CaseStore,
    sources: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    raise NotImplementedError
