import copy
import json

import pytest

from tests.conftest import FakeLLM
from underwriting.llm.base import LLMConfigError, LLMTimeoutError
from underwriting.mock_data import mock_sources, sample_applications
from underwriting.orchestrator import run_case
from underwriting.store import CaseStore
from underwriting.tracing import Tracer

# Scenario 1 from the synthetic sample set: a complete homeowners application (DESIGN.md 11).
RAW_APP = next(s["application"] for s in sample_applications() if s["scenario"] == 1)

SOURCES = mock_sources()

# What a correct intake answer for RAW_APP's text looks like (DESIGN.md 5.1). "Brick" is
# masonry. Occupancy is null: "my ... house" does not state it, and intake never guesses.
VALID_INTAKE_JSON = json.dumps(
    {
        "full_name": "Daniel Okafor",
        "property_address": "18 Maple Court",
        "coverage_type": "homeowners",
        "property_type": "single_family",
        "year_built": 2015,
        "construction_type": "masonry",
        "dwelling_coverage_amount": 350000,
        "square_feet": 2100,
        "roof_age_years": 9,
        "occupancy": None,
        "self_reported_claims": [],
    }
)

SUMMARY_JSON = '{"summary": "Low risk."}'

# A valid risk answer (DESIGN.md 5.3). No risk_level: code sets it from the score (0.2 is low).
VALID_RISK_JSON = (
    '{"risk_score": 0.2, "risk_factors": [], "mitigating_factors": ["masonry", "no claims"], '
    '"rationale": "Newer masonry home with no claims and excellent credit."}'
)

VALID_RECOMMENDATION_JSON = '{"decision": "approve", "reasons": ["Low risk"]}'

# VALID_INTAKE_JSON with year_built (a required field) null, so intake lists it in
# missing_fields and enrichment must be skipped (DESIGN.md 7.3).
MISSING_YEAR_INTAKE_JSON = json.dumps({**json.loads(VALID_INTAKE_JSON), "year_built": None})


@pytest.fixture
def store(tmp_path):
    return CaseStore(tmp_path)


# ---------- case record ----------
def test_run_case_uses_application_id_as_case_id(store):
    llm = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, VALID_RISK_JSON, VALID_RECOMMENDATION_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES)

    assert case["case_id"] == RAW_APP["application_id"]


def test_run_case_keeps_raw_application_unchanged_in_case(store):
    # A separate copy goes in, so a change made during the run can't also change RAW_APP.
    llm = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, VALID_RISK_JSON, VALID_RECOMMENDATION_JSON])

    case = run_case(copy.deepcopy(RAW_APP), llm=llm, store=store, sources=SOURCES)

    assert case["raw_application"] == RAW_APP


# ---------- agent sections ----------
def test_run_case_writes_intake_section(store):
    llm = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, VALID_RISK_JSON, VALID_RECOMMENDATION_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES)

    assert case["intake"]["applicant_id"] == RAW_APP["applicant_id"]


def test_run_case_writes_enrichment_section(store):
    llm = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, VALID_RISK_JSON, VALID_RECOMMENDATION_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES)

    assert case["enrichment"]["summary"] == "Low risk."


def test_run_case_writes_risk_section(store):
    llm = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, VALID_RISK_JSON, VALID_RECOMMENDATION_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES)

    assert case["risk"]["risk_level"] == "low"


def test_run_case_writes_recommendation_section(store):
    llm = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, VALID_RISK_JSON, VALID_RECOMMENDATION_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES)

    assert case["recommendation"]["decision"] == "approve"


# ---------- case status ----------
def test_run_case_approve_sets_status_complete(store):
    llm = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, VALID_RISK_JSON, VALID_RECOMMENDATION_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES)

    assert case["status"] == "complete"


def test_run_case_missing_fields_sets_status_referred(store):
    # One response only: G2 refers the case without an LLM call (DESIGN.md 5.4).
    llm = FakeLLM([MISSING_YEAR_INTAKE_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES)

    assert case["status"] == "referred"


# ---------- review queue ----------
def test_run_case_referred_case_is_in_review_queue(store):
    # Missing year_built: G2 refers the case, which must land in the review queue (DESIGN.md 8).
    llm = FakeLLM([MISSING_YEAR_INTAKE_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES)

    assert [entry["case_id"] for entry in store.review_queue()] == [case["case_id"]]


# ---------- retry ----------
def test_run_case_two_risk_timeouts_then_success_completes(store, recorded_sleeps):
    # Scenario 8: risk scoring times out twice, the third attempt succeeds (DESIGN.md 7).
    llm = FakeLLM(
        [
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            LLMTimeoutError(),
            LLMTimeoutError(),
            VALID_RISK_JSON,
            VALID_RECOMMENDATION_JSON,
        ]
    )

    case = run_case(
        RAW_APP, llm=llm, store=store, sources=SOURCES, sleep=recorded_sleeps.append
    )

    assert case["status"] == "complete"


def test_run_case_backoff_waits_are_half_then_one_second(store, recorded_sleeps):
    # Two risk timeouts: wait 0.5 s before attempt 2 and 1.0 s before attempt 3 (DESIGN.md 7.1).
    llm = FakeLLM(
        [
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            LLMTimeoutError(),
            LLMTimeoutError(),
            VALID_RISK_JSON,
            VALID_RECOMMENDATION_JSON,
        ]
    )

    run_case(RAW_APP, llm=llm, store=store, sources=SOURCES, sleep=recorded_sleeps.append)

    assert recorded_sleeps == [0.5, 1.0]


def test_run_case_each_risk_attempt_is_traced(store, recorded_sleeps, tmp_path):
    # Two risk timeouts then success: every attempt, failed or not, gets a trace line.
    llm = FakeLLM(
        [
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            LLMTimeoutError(),
            LLMTimeoutError(),
            VALID_RISK_JSON,
            VALID_RECOMMENDATION_JSON,
        ]
    )
    tracer = Tracer(tmp_path / "traces")

    case = run_case(
        RAW_APP, llm=llm, store=store, sources=SOURCES, tracer=tracer,
        sleep=recorded_sleeps.append,
    )

    lines = (tmp_path / "traces" / f"{case['case_id']}.jsonl").read_text().splitlines()
    attempts = [
        line["attempt"]
        for line in map(json.loads, lines)
        if line["event"] == "agent_attempt" and line["agent"] == "risk_scoring"
    ]
    assert attempts == [1, 2, 3]


def test_run_case_failed_attempts_recorded_in_errors(store, recorded_sleeps):
    # Two risk timeouts then success: only the two failed attempts are errors (DESIGN.md 7.2).
    llm = FakeLLM(
        [
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            LLMTimeoutError(),
            LLMTimeoutError(),
            VALID_RISK_JSON,
            VALID_RECOMMENDATION_JSON,
        ]
    )

    case = run_case(
        RAW_APP, llm=llm, store=store, sources=SOURCES, sleep=recorded_sleeps.append
    )

    assert [e["attempt"] for e in case["errors"]] == [1, 2]


def test_run_case_invalid_intake_output_is_retried(store, recorded_sleeps):
    # Intake's first answer is not JSON (InvalidLLMOutputError), which is retried (DESIGN.md 7.1).
    llm = FakeLLM(
        [
            "not json",
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            VALID_RISK_JSON,
            VALID_RECOMMENDATION_JSON,
        ]
    )

    case = run_case(
        RAW_APP, llm=llm, store=store, sources=SOURCES, sleep=recorded_sleeps.append
    )

    assert case["status"] == "complete"


# ---------- escalation ----------
def test_run_case_timeout_on_every_attempt_marks_case_referred(store, recorded_sleeps):
    # Scenario 7: risk scoring times out on all 3 attempts. No recommendation response is
    # queued, because G1 must refer the case without an LLM call (DESIGN.md 7.2).
    llm = FakeLLM(
        [
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            LLMTimeoutError(),
            LLMTimeoutError(),
            LLMTimeoutError(),
        ]
    )

    case = run_case(
        RAW_APP, llm=llm, store=store, sources=SOURCES, sleep=recorded_sleeps.append
    )

    assert case["status"] == "referred"


def test_run_case_timeout_on_every_attempt_leaves_risk_none(store, recorded_sleeps):
    # Scenario 7: risk scoring never succeeds, so its section stays empty; nothing is guessed.
    llm = FakeLLM(
        [
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            LLMTimeoutError(),
            LLMTimeoutError(),
            LLMTimeoutError(),
        ]
    )

    case = run_case(
        RAW_APP, llm=llm, store=store, sources=SOURCES, sleep=recorded_sleeps.append
    )

    assert case["risk"] is None


def test_run_case_timeout_on_every_attempt_refers_through_g1(store, recorded_sleeps):
    # Scenario 7: with no risk section, the recommendation's G1 refers the case (DESIGN.md 7.3).
    llm = FakeLLM(
        [
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            LLMTimeoutError(),
            LLMTimeoutError(),
            LLMTimeoutError(),
        ]
    )

    case = run_case(
        RAW_APP, llm=llm, store=store, sources=SOURCES, sleep=recorded_sleeps.append
    )

    decision = {key: case["recommendation"][key] for key in ("decision", "guardrail_applied")}
    assert decision == {"decision": "refer", "guardrail_applied": "G1"}


def test_run_case_timeout_on_every_attempt_records_escalation_agent(store, recorded_sleeps):
    # Scenario 7: escalation names the agent whose retries ran out (DESIGN.md 7.2).
    llm = FakeLLM(
        [
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            LLMTimeoutError(),
            LLMTimeoutError(),
            LLMTimeoutError(),
        ]
    )

    case = run_case(
        RAW_APP, llm=llm, store=store, sources=SOURCES, sleep=recorded_sleeps.append
    )

    assert case["escalation"]["agent"] == "risk_scoring"


def test_run_case_config_error_is_not_retried(store, recorded_sleeps):
    # A config error (such as a bad API key) can't be fixed by retrying (DESIGN.md 7.1).
    llm = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, LLMConfigError("bad key")])

    run_case(RAW_APP, llm=llm, store=store, sources=SOURCES, sleep=recorded_sleeps.append)

    assert recorded_sleeps == []


def test_run_case_recommendation_failure_orchestrator_writes_refer(store, recorded_sleeps):
    # The recommendation agent fails all 3 attempts, so the orchestrator refers (DESIGN.md 7.3).
    llm = FakeLLM(
        [
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            VALID_RISK_JSON,
            "not json",
            "not json",
            "not json",
        ]
    )

    case = run_case(
        RAW_APP, llm=llm, store=store, sources=SOURCES, sleep=recorded_sleeps.append
    )

    decision = {key: case["recommendation"][key] for key in ("decision", "guardrail_applied")}
    assert decision == {"decision": "refer", "guardrail_applied": "recommendation_failed"}


# ---------- context bleed ----------
def test_run_case_second_case_has_no_errors_from_first(store, recorded_sleeps, tmp_path):
    # Case A escalates with 3 errors; case B, run next with the same store, tracer, and
    # sleep, must start clean (DESIGN.md 3: a new case record per application).
    tracer = Tracer(tmp_path / "traces")
    llm_a = FakeLLM(
        [
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            LLMTimeoutError(),
            LLMTimeoutError(),
            LLMTimeoutError(),
        ]
    )
    run_case(
        RAW_APP, llm=llm_a, store=store, sources=SOURCES, tracer=tracer,
        sleep=recorded_sleeps.append,
    )
    app_b = {**RAW_APP, "application_id": "APP-BLEED"}
    llm_b = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, VALID_RISK_JSON, VALID_RECOMMENDATION_JSON])

    case_b = run_case(
        app_b, llm=llm_b, store=store, sources=SOURCES, tracer=tracer,
        sleep=recorded_sleeps.append,
    )

    assert case_b["errors"] == []


# ---------- risk_llm ----------
def test_run_case_risk_llm_is_used_for_risk_scoring(store):
    # Only the risk agent uses risk_llm; the others use llm (DESIGN.md 7.4).
    llm = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, VALID_RECOMMENDATION_JSON])
    risk_llm = FakeLLM([VALID_RISK_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES, risk_llm=risk_llm)

    assert case["risk"]["risk_level"] == "low"


def test_run_case_timeout_on_every_attempt_adds_case_to_review_queue(store, recorded_sleeps):
    # Scenario 7: an escalated case goes to a human underwriter (DESIGN.md 7.2).
    llm = FakeLLM(
        [
            VALID_INTAKE_JSON,
            SUMMARY_JSON,
            LLMTimeoutError(),
            LLMTimeoutError(),
            LLMTimeoutError(),
        ]
    )

    case = run_case(
        RAW_APP, llm=llm, store=store, sources=SOURCES, sleep=recorded_sleeps.append
    )

    assert [entry["case_id"] for entry in store.review_queue()] == [case["case_id"]]


def test_run_case_intake_with_missing_fields_skips_enrichment(store):
    # One response only: an enrichment call would make FakeLLM raise.
    llm = FakeLLM([MISSING_YEAR_INTAKE_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES)

    assert case["enrichment"] is None


def test_run_case_intake_with_missing_fields_skips_risk_scoring(store):
    # One response only: a risk scoring call would make FakeLLM raise.
    llm = FakeLLM([MISSING_YEAR_INTAKE_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES)

    assert case["risk"] is None


# ---------- saving ----------
def test_run_case_saved_case_matches_returned_case(store):
    llm = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, VALID_RISK_JSON, VALID_RECOMMENDATION_JSON])

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES)

    assert store.load(case["case_id"]) == case


# ---------- tracing ----------
def test_run_case_traces_agents_in_pipeline_order(store, tmp_path):
    llm = FakeLLM([VALID_INTAKE_JSON, SUMMARY_JSON, VALID_RISK_JSON, VALID_RECOMMENDATION_JSON])
    tracer = Tracer(tmp_path / "traces")

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES, tracer=tracer)

    lines = (tmp_path / "traces" / f"{case['case_id']}.jsonl").read_text().splitlines()
    agents = [
        line["agent"] for line in map(json.loads, lines) if line["event"] == "agent_attempt"
    ]

    assert agents == ["intake", "enrichment", "risk_scoring", "recommendation"]


def test_run_case_writes_case_summary_last(store, tmp_path):
    # Missing year_built: G2 refers the case; the trace must still end with a summary line.
    llm = FakeLLM([MISSING_YEAR_INTAKE_JSON])
    tracer = Tracer(tmp_path / "traces")

    case = run_case(RAW_APP, llm=llm, store=store, sources=SOURCES, tracer=tracer)

    lines = (tmp_path / "traces" / f"{case['case_id']}.jsonl").read_text().splitlines()
    assert json.loads(lines[-1])["event"] == "case_summary"
