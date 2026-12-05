import pytest

from scripts.analyze_costs import summarize_case, within_real_time_target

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


# ---------- real-time target ----------
def test_within_real_time_target_false_above_ten_seconds():
    # Real-time use needs under 10 seconds per case (DESIGN.md 10).
    assert within_real_time_target(10_500) is False
