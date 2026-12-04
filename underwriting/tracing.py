"""Tracer: records every agent attempt as one JSON line per case (DESIGN.md 9)."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from underwriting.llm.base import LLMClient


class Tracer:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def run(
        self,
        case_id: str,
        step: int,
        agent: str,
        attempt: int,
        inputs: dict[str, Any],
        llm: LLMClient,
        call: Callable[[LLMClient], dict[str, Any]],
    ) -> dict[str, Any]:
        raise NotImplementedError
