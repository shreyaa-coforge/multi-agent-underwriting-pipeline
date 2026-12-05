"""Cost and latency summary from trace files (DESIGN.md 10)."""

from typing import Any


def summarize_case(lines: list[dict[str, Any]]) -> dict[str, Any]:
    raise NotImplementedError
