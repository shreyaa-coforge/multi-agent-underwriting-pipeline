"""Tracer: records every agent attempt as one JSON line per case (DESIGN.md 9)."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from underwriting.llm.base import LLMClient, LLMResponse


class _RecordingLLM:
    """Wraps the agent's client and keeps every response it returns (DESIGN.md 9)."""

    def __init__(self, llm: LLMClient) -> None:
        self._llm = llm
        self.responses: list[LLMResponse] = []

    def complete(self, system: str, user: str) -> LLMResponse:
        response = self._llm.complete(system, user)
        self.responses.append(response)
        return response


class Tracer:
    def __init__(self, trace_dir: Path, prices: dict[str, Any] | None = None) -> None:
        self.trace_dir = Path(trace_dir)
        self.prices = prices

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
        recorder = _RecordingLLM(llm)
        output = call(recorder)
        line = {
            "case_id": case_id,
            "step": step,
            "agent": agent,
            "attempt": attempt,
            "input": inputs,
            "output": output,
        }
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        with (self.trace_dir / f"{case_id}.jsonl").open("a") as trace_file:
            trace_file.write(json.dumps(line) + "\n")
        return output
