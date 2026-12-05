"""Print one case's trace as a readable table (DESIGN.md 9).

    python scripts/print_trace.py APP-001
    python scripts/print_trace.py APP-007 --out data/runs
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ERROR_WIDTH = 40

# (header, width, how to read the value from an agent_attempt line)
COLUMNS: list[tuple[str, int, Any]] = [
    ("step", 4, lambda line: line["step"]),
    ("agent", 14, lambda line: line["agent"]),
    ("try", 3, lambda line: line["attempt"]),
    ("status", 6, lambda line: line["status"]),
    ("provider", 17, lambda line: line["provider"]),
    ("model", 22, lambda line: line["model"]),
    ("in_tok", 6, lambda line: line["input_tokens"]),
    ("out_tok", 7, lambda line: line["output_tokens"]),
    ("cost_usd", 9, lambda line: _money(line["cost_usd"])),
    ("ms", 7, lambda line: line["duration_ms"]),
    ("error", ERROR_WIDTH, lambda line: _shorten(line["error"])),
]


def main() -> None:
    args = _parse_args()
    path = args.out / "traces" / f"{args.case_id}.jsonl"
    if not path.exists():
        sys.exit(f"No trace for {args.case_id} at {path}")
    lines = [json.loads(text) for text in path.read_text().splitlines() if text.strip()]

    print(f"Trace for {args.case_id}  ({path})\n")
    print(_row([header for header, _, _ in COLUMNS]))
    print(_row(["-" * width for _, width, _ in COLUMNS]))
    for line in lines:
        if line.get("event") == "agent_attempt":
            print(_row([read(line) for _, _, read in COLUMNS]))

    for line in lines:
        if line.get("event") == "case_summary":
            print(
                f"\nSummary: status={line['status']}  decision={line['decision']}  "
                f"duration={line['duration_ms']} ms  "
                f"tokens in={_blank(line['input_tokens'])} out={_blank(line['output_tokens'])}  "
                f"cost_usd={_money(line['cost_usd'])}"
            )


def _row(values: list[Any]) -> str:
    return "  ".join(
        f"{_blank(value):<{width}}" for value, (_, width, _) in zip(values, COLUMNS, strict=True)
    )


def _blank(value: Any) -> str:
    # null prints as "-" so an unknown value never looks like 0.
    return "-" if value is None else str(value)


def _money(value: float | None) -> str:
    return "-" if value is None else f"{value:.6f}"


def _shorten(error: str | None) -> str:
    if error is None:
        return "-"
    return error if len(error) <= ERROR_WIDTH else error[: ERROR_WIDTH - 3] + "..."


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Print one case's trace as a table.")
    parser.add_argument("case_id", help="for example APP-001")
    parser.add_argument(
        "--out", type=Path, default=Path("data/runs"),
        help="output folder used by run_pipeline.py (default: data/runs)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
