import pytest

from scripts.analyze_costs import summarize_case

# One case's trace: two priced agent attempts, then the closing summary line (DESIGN.md 9).
CASE_LINES = [
    {"event": "agent_attempt", "case_id": "APP-001", "agent": "intake", "cost_usd": 0.01},
    {"event": "agent_attempt", "case_id": "APP-001", "agent": "enrichment", "cost_usd": 0.02},
    {"event": "case_summary", "case_id": "APP-001", "duration_ms": 5000},
]


# ---------- summarize_case ----------
def test_summarize_case_totals_cost_from_trace_lines():
    summary = summarize_case(CASE_LINES)

    assert summary["cost_usd"] == pytest.approx(0.03)
