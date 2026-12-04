"""Tracer: records every agent attempt as one JSON line per case (DESIGN.md 9)."""

import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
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


def _total(counts: list[int | None]) -> int | None:
    """Sum of token counts; None if any is unknown, 0 if there was no call (DESIGN.md 9)."""
    if any(count is None for count in counts):
        return None
    return sum(counts)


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
        started = time.monotonic()

        def write(output: dict[str, Any] | None, error: Exception | None) -> None:
            # A step with no LLM call (a guardrail) logs 0 tokens and no model (DESIGN.md 9).
            response = recorder.responses[-1] if recorder.responses else None
            line = {
                "case_id": case_id,
                "step": step,
                "agent": agent,
                "attempt": attempt,
                "status": "error" if error else "ok",
                "input": inputs,
                "output": output,
                "error": f"{type(error).__name__}: {error}" if error else None,
                "provider": response.provider if response else None,
                "model": response.model if response else None,
                "fallback_used": response.fallback_used if response else False,
                "input_tokens": _total([r.input_tokens for r in recorder.responses]),
                "output_tokens": _total([r.output_tokens for r in recorder.responses]),
                "cost_usd": None,
                "duration_ms": round((time.monotonic() - started) * 1000),
                "timestamp": datetime.now(UTC).isoformat(),
            }
            self.trace_dir.mkdir(parents=True, exist_ok=True)
            with (self.trace_dir / f"{case_id}.jsonl").open("a") as trace_file:
                trace_file.write(json.dumps(line) + "\n")

        try:
            output = call(recorder)
        except Exception as error:
            # Failed attempts are traced too, then the error goes on to the orchestrator.
            write(None, error)
            raise
        write(output, None)
        return output
