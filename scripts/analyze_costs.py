"""Cost and latency summary from trace files (DESIGN.md 10).

    python scripts/analyze_costs.py                            # APP-001 APP-002 APP-003
    python scripts/analyze_costs.py APP-001 APP-007 --volume 50000
"""

import argparse
import json
from pathlib import Path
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


def main() -> None:
    args = _parse_args()
    summaries = []
    for case_id in args.case_ids:
        path = args.out / "traces" / f"{case_id}.jsonl"
        if not path.exists():
            print(f"{case_id}: no trace at {path}, skipped")
            continue
        lines = [json.loads(text) for text in path.read_text().splitlines() if text.strip()]
        summaries.append(summarize_case(lines))
    if not summaries:
        print("No traces found; run scripts/run_pipeline.py first.")
        return

    _print_cases(summaries)
    _print_agent_averages(summaries)
    _print_totals(summaries, args.volume)


def _print_cases(summaries: list[dict[str, Any]]) -> None:
    print("Per case")
    header = ["case_id", "duration_ms", "real-time", "attempts", "model_calls",
              "in_tokens", "out_tokens", "cost_usd"]
    rows = [
        [
            s["case_id"],
            _blank(s["duration_ms"]),
            _yes_no(s["duration_ms"]),
            s["agent_attempts"],
            s["model_calls"],
            _blank(s["input_tokens"]),
            _blank(s["output_tokens"]),
            _money(s["cost_usd"]),
        ]
        for s in summaries
    ]
    _print_table(header, rows)


def _print_agent_averages(summaries: list[dict[str, Any]]) -> None:
    # Average over the cases where the agent ran; retries count toward its time.
    durations: dict[str, list[int]] = {}
    for s in summaries:
        for agent, ms in s["agent_duration_ms"].items():
            durations.setdefault(agent, []).append(ms)
    averages = {agent: sum(ms) / len(ms) for agent, ms in durations.items()}
    print("\nAverage duration per agent (slowest first)")
    rows = [
        [agent, f"{avg:.0f}", len(durations[agent])]
        for agent, avg in sorted(averages.items(), key=lambda item: item[1], reverse=True)
    ]
    _print_table(["agent", "avg_ms", "cases"], rows)


def _print_totals(summaries: list[dict[str, Any]], volume: int) -> None:
    durations = [s["duration_ms"] for s in summaries if s["duration_ms"] is not None]
    costs = [s["cost_usd"] for s in summaries]
    print("\nTotals")
    if durations:
        print(f"  cases:                  {len(summaries)}")
        print(f"  average duration:       {sum(durations) / len(durations):.0f} ms")
        print(f"  maximum duration:       {max(durations)} ms "
              f"(real-time target {REAL_TIME_TARGET_MS} ms)")
    if any(cost is None for cost in costs):
        # Never guess a price: an unknown cost makes the average and projection unknown.
        print("  average cost per case:  unknown (a model in the trace has no price in "
              "pricing.py)")
        print(f"  projected monthly cost: unknown at {volume:,} applications per month")
        return
    average_cost = sum(costs) / len(costs)
    print(f"  average cost per case:  ${average_cost:.6f}")
    print(f"  projected monthly cost: ${average_cost * volume:,.2f} "
          f"at {volume:,} applications per month")


def _print_table(header: list[str], rows: list[list[Any]]) -> None:
    widths = [
        max(len(str(value)) for value in [name, *(row[i] for row in rows)])
        for i, name in enumerate(header)
    ]
    print("  ".join(f"{name:<{width}}" for name, width in zip(header, widths, strict=True)))
    print("  ".join("-" * width for width in widths))
    for row in rows:
        print("  ".join(f"{value!s:<{width}}" for value, width in zip(row, widths, strict=True)))


def _yes_no(duration_ms: int | None) -> str:
    if duration_ms is None:
        return "-"
    return "yes" if within_real_time_target(duration_ms) else "no"


def _blank(value: Any) -> str:
    # null prints as "-" so an unknown value never looks like 0.
    return "-" if value is None else str(value)


def _money(value: float | None) -> str:
    return "-" if value is None else f"{value:.6f}"


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Cost and latency summary from traces.")
    parser.add_argument(
        "case_ids", nargs="*", default=["APP-001", "APP-002", "APP-003"],
        help="case ids to summarize (default: APP-001 APP-002 APP-003)",
    )
    parser.add_argument(
        "--out", type=Path, default=Path("data/runs"),
        help="output folder used by run_pipeline.py (default: data/runs)",
    )
    parser.add_argument(
        "--volume", type=int, default=10_000,
        help="applications per month for the cost projection (default: 10000)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
