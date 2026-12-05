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


def _total(counts: list[Any]) -> Any:
    """Sum of tokens or costs; None if any is unknown, 0 if there were none (DESIGN.md 9)."""
    if any(count is None for count in counts):
        return None
    return sum(counts)


def _cost(
    prices: dict[str, dict[str, float]] | None,
    model: str | None,
    input_tokens: int | None,
    output_tokens: int | None,
) -> float | None:
    """Tokens times USD-per-token prices; None if the price or tokens are unknown (DESIGN.md 9)."""
    price = (prices or {}).get(model) if model else None
    if price is None or input_tokens is None or output_tokens is None:
        return None
    return input_tokens * price["input"] + output_tokens * price["output"]


class Tracer:
    def __init__(
        self, trace_dir: Path, prices: dict[str, dict[str, float]] | None = None
    ) -> None:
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
            model = response.model if response else None
            input_tokens = _total([r.input_tokens for r in recorder.responses])
            output_tokens = _total([r.output_tokens for r in recorder.responses])
            line = {
                "event": "agent_attempt",
                "case_id": case_id,
                "step": step,
                "agent": agent,
                "attempt": attempt,
                "status": "error" if error else "ok",
                "input": inputs,
                "output": output,
                "error": f"{type(error).__name__}: {error}" if error else None,
                "provider": response.provider if response else None,
                "model": model,
                "fallback_used": response.fallback_used if response else False,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                # No LLM call costs nothing (0); a real call with unknown price stays None.
                "cost_usd": (
                    _cost(self.prices, model, input_tokens, output_tokens)
                    if recorder.responses
                    else 0
                ),
                "duration_ms": round((time.monotonic() - started) * 1000),
                "timestamp": datetime.now(UTC).isoformat(),
            }
            self._append(case_id, line)

        try:
            output = call(recorder)
        except Exception as error:
            # Failed attempts are traced too, then the error goes on to the orchestrator.
            write(None, error)
            raise
        write(output, None)
        return output

    def summary(self, case_id: str, status: str, decision: str | None, duration_ms: int) -> None:
        """One closing line per case with totals over its attempt lines (DESIGN.md 9)."""
        attempts = [line for line in self._lines(case_id) if line["event"] == "agent_attempt"]
        self._append(
            case_id,
            {
                "event": "case_summary",
                "case_id": case_id,
                "status": status,
                "decision": decision,
                "duration_ms": duration_ms,
                "input_tokens": _total([line["input_tokens"] for line in attempts]),
                "output_tokens": _total([line["output_tokens"] for line in attempts]),
                "cost_usd": _total([line["cost_usd"] for line in attempts]),
            },
        )

    def _path(self, case_id: str) -> Path:
        return self.trace_dir / f"{case_id}.jsonl"

    def _lines(self, case_id: str) -> list[dict[str, Any]]:
        if not self._path(case_id).exists():
            return []
        return [json.loads(line) for line in self._path(case_id).read_text().splitlines()]

    def _append(self, case_id: str, line: dict[str, Any]) -> None:
        self.trace_dir.mkdir(parents=True, exist_ok=True)
        with self._path(case_id).open("a") as trace_file:
            trace_file.write(json.dumps(line) + "\n")
