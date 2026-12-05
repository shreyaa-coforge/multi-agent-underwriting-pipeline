"""Cost and latency summary from trace files (DESIGN.md 10)."""

from typing import Any

# Real-time use needs under 10 seconds per case (DESIGN.md section 10).
REAL_TIME_TARGET_MS = 10_000


def summarize_case(lines: list[dict[str, Any]]) -> dict[str, Any]:
    """Totals for one case from its trace lines (DESIGN.md 9, 10).

    A value is None (unknown) when any real model call left it unknown; a step with no model
    call counts as 0.
    """
    attempts = [line for line in lines if line.get("event") == "agent_attempt"]
    summary = next((line for line in lines if line.get("event") == "case_summary"), {})
    model_calls = [line for line in attempts if line.get("model")]

    per_agent_ms: dict[str, int] = {}
    for line in attempts:
        agent = line.get("agent", "unknown")
        per_agent_ms[agent] = per_agent_ms.get(agent, 0) + (line.get("duration_ms") or 0)

    return {
        "case_id": (summary or (attempts[0] if attempts else {})).get("case_id"),
        "duration_ms": summary.get("duration_ms"),
        "agent_attempts": len(attempts),
        "model_calls": len(model_calls),
        "input_tokens": _sum_known(attempts, "input_tokens"),
        "output_tokens": _sum_known(attempts, "output_tokens"),
        "cost_usd": _sum_known(attempts, "cost_usd"),
        "agent_duration_ms": per_agent_ms,
    }


def _sum_known(attempts: list[dict[str, Any]], key: str) -> float | None:
    """Sum key over attempts; None if a real model call has it unknown, 0 for no-call steps."""
    total = 0
    for line in attempts:
        value = line.get(key)
        if value is None:
            if line.get("model"):
                return None
            continue
        total += value
    return total


def within_real_time_target(duration_ms: int) -> bool:
    """True when one case finishes in under the real-time target (DESIGN.md 10)."""
    return duration_ms < REAL_TIME_TARGET_MS
