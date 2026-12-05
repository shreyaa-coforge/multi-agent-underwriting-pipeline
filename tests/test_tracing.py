import json

import pytest

from tests.conftest import FakeLLM
from underwriting.llm.base import LLMResponse, LLMTimeoutError
from underwriting.tracing import Tracer

# Every key a trace line must have (DESIGN.md 9).
TRACE_FIELDS = [
    "case_id",
    "step",
    "agent",
    "attempt",
    "status",
    "input",
    "output",
    "error",
    "provider",
    "model",
    "fallback_used",
    "input_tokens",
    "output_tokens",
    "cost_usd",
    "duration_ms",
    "timestamp",
]


class _NoUsageLLM:
    """A client whose vendor returned no usage data, so both token counts are None."""

    def complete(self, system: str, user: str) -> LLMResponse:
        return LLMResponse(
            text="hi", input_tokens=None, output_tokens=None, provider="fake", model="fake-model"
        )


_no_usage_llm = _NoUsageLLM()


def _first_trace_line(tmp_path) -> dict:
    """Run one traced intake attempt for APP-001 and return the line it wrote."""
    Tracer(tmp_path).run(
        case_id="APP-001",
        step=1,
        agent="intake",
        attempt=1,
        inputs={"x": 1},
        llm=FakeLLM(["hi"]),
        call=lambda llm: {"text": llm.complete("s", "u").text},
    )
    return json.loads((tmp_path / "APP-001.jsonl").read_text().splitlines()[0])


# ---------- trace file ----------
def test_tracer_writes_one_line_per_run(tmp_path):
    tracer = Tracer(tmp_path)

    tracer.run(
        case_id="APP-001",
        step=1,
        agent="intake",
        attempt=1,
        inputs={"x": 1},
        llm=FakeLLM(["hi"]),
        call=lambda llm: {"text": llm.complete("s", "u").text},
    )

    assert len((tmp_path / "APP-001.jsonl").read_text().splitlines()) == 1


def test_tracer_returns_agent_output_unchanged(tmp_path):
    tracer = Tracer(tmp_path)

    result = tracer.run(
        case_id="APP-001",
        step=1,
        agent="intake",
        attempt=1,
        inputs={"x": 1},
        llm=FakeLLM([]),
        call=lambda llm: {"value": 42},
    )

    assert result == {"value": 42}


# ---------- trace line fields ----------
@pytest.mark.parametrize("field", TRACE_FIELDS, ids=TRACE_FIELDS)
def test_tracer_line_has_required_field(tmp_path, field):
    line = _first_trace_line(tmp_path)

    assert field in line


def test_tracer_records_input_tokens_from_llm_response(tmp_path):
    # FakeLLM reports input_tokens=10 on every response.
    line = _first_trace_line(tmp_path)

    assert line["input_tokens"] == 10


def test_tracer_missing_usage_is_null_not_zero(tmp_path):
    Tracer(tmp_path).run(
        case_id="APP-001",
        step=1,
        agent="intake",
        attempt=1,
        inputs={"x": 1},
        llm=_no_usage_llm,
        call=lambda llm: {"text": llm.complete("s", "u").text},
    )

    line = json.loads((tmp_path / "APP-001.jsonl").read_text().splitlines()[0])

    assert line["input_tokens"] is None


def test_tracer_step_without_llm_call_logs_zero_tokens(tmp_path):
    # A guardrail step decides in code and never calls the LLM (DESIGN.md 9).
    Tracer(tmp_path).run(
        case_id="APP-001",
        step=4,
        agent="recommendation",
        attempt=1,
        inputs={"x": 1},
        llm=FakeLLM([]),
        call=lambda llm: {"decision": "refer"},
    )

    line = json.loads((tmp_path / "APP-001.jsonl").read_text().splitlines()[0])

    assert (line["input_tokens"], line["output_tokens"], line["model"]) == (0, 0, None)


def test_tracer_step_without_llm_call_logs_zero_cost(tmp_path):
    # No LLM call costs nothing: 0, not unknown (null).
    Tracer(tmp_path).run(
        case_id="APP-001",
        step=4,
        agent="recommendation",
        attempt=1,
        inputs={"x": 1},
        llm=FakeLLM([]),
        call=lambda llm: {"decision": "refer"},
    )

    line = json.loads((tmp_path / "APP-001.jsonl").read_text().splitlines()[0])

    assert line["cost_usd"] == 0


# ---------- cost ----------
def test_tracer_cost_is_tokens_times_prices(tmp_path):
    # USD per token. FakeLLM reports 10 input and 5 output tokens: 10 * 0.001 + 5 * 0.002.
    tracer = Tracer(tmp_path, prices={"fake-model": {"input": 0.001, "output": 0.002}})

    tracer.run(
        case_id="APP-001",
        step=1,
        agent="intake",
        attempt=1,
        inputs={"x": 1},
        llm=FakeLLM(["hi"]),
        call=lambda llm: {"text": llm.complete("s", "u").text},
    )

    line = json.loads((tmp_path / "APP-001.jsonl").read_text().splitlines()[0])

    assert line["cost_usd"] == pytest.approx(0.02)


# ---------- case summary ----------
def test_tracer_summary_line_records_case_event(tmp_path):
    tracer = Tracer(tmp_path)
    tracer.run(
        case_id="APP-001",
        step=1,
        agent="intake",
        attempt=1,
        inputs={"x": 1},
        llm=FakeLLM(["hi"]),
        call=lambda llm: {"text": llm.complete("s", "u").text},
    )

    tracer.summary(case_id="APP-001", status="complete", decision="approve", duration_ms=1234)

    last_line = json.loads((tmp_path / "APP-001.jsonl").read_text().splitlines()[-1])

    assert last_line["event"] == "case_summary"


# ---------- failed attempts ----------
def test_tracer_failed_attempt_logs_error_status(tmp_path):
    tracer = Tracer(tmp_path)

    with pytest.raises(LLMTimeoutError):
        tracer.run(
            case_id="APP-001",
            step=1,
            agent="intake",
            attempt=1,
            inputs={"x": 1},
            llm=FakeLLM([LLMTimeoutError()]),
            call=lambda llm: llm.complete("s", "u"),
        )

    line = json.loads((tmp_path / "APP-001.jsonl").read_text().splitlines()[0])

    assert line["status"] == "error"
