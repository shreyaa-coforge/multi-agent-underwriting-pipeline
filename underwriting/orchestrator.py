"""Orchestrator: runs the agents in a fixed order and owns the case record (DESIGN.md 3, 7)."""

import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from underwriting.agents.enrichment import enrichment_agent
from underwriting.agents.intake import intake_agent
from underwriting.agents.recommendation import recommendation_agent
from underwriting.agents.risk_scoring import risk_scoring_agent
from underwriting.llm.base import (
    InvalidLLMOutputError,
    LLMClient,
    LLMTimeoutError,
    LLMUnavailableError,
)
from underwriting.models import RecommendationOutput
from underwriting.store import CaseStore
from underwriting.tracing import Tracer

# Retry policy (DESIGN.md 7.1). LLMConfigError is not here: retrying can't fix it.
MAX_ATTEMPTS = 3
BACKOFF_SECONDS = [0.5, 1.0]  # wait before attempt 2, then before attempt 3
RETRYABLE_ERRORS = (LLMTimeoutError, LLMUnavailableError, InvalidLLMOutputError)

AgentCall = Callable[[LLMClient], dict[str, Any]]


def run_case(
    raw_application: dict[str, Any],
    llm: LLMClient,
    store: CaseStore,
    sources: dict[str, dict[str, Any]],
    tracer: Tracer | None = None,
    sleep: Callable[[float], None] = time.sleep,
    risk_llm: LLMClient | None = None,
) -> dict[str, Any]:
    # risk_llm is used only by the risk agent, so a fault can be injected there (DESIGN.md 7.4).
    risk_client = risk_llm if risk_llm is not None else llm
    started = time.monotonic()
    now = datetime.now(UTC).isoformat()
    # Case record shape from DESIGN.md 8; each agent's section starts empty.
    case = {
        "case_id": raw_application["application_id"],
        "status": "in_progress",
        "created_at": now,
        "updated_at": now,
        "raw_application": raw_application,
        "intake": None,
        "enrichment": None,
        "risk": None,
        "recommendation": None,
        "errors": [],
        "escalation": None,
    }

    def run_step(
        step: int, agent: str, inputs: dict[str, Any], call: AgentCall, client: LLMClient = llm
    ) -> dict[str, Any] | None:
        """Run one agent with retry and backoff; each attempt is traced (DESIGN.md 7.1, 9).

        Returns None and records the escalation when every attempt fails, or straight away on
        an error that is not retryable (DESIGN.md 7.1, 7.2).
        """
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                if tracer is None:
                    return call(client)
                return tracer.run(
                    case_id=case["case_id"], step=step, agent=agent, attempt=attempt,
                    inputs=inputs, llm=client, call=call,
                )
            # DESIGN.md 7.1: any exception ends in retry or escalation, never a crashed run.
            except Exception as error:  # noqa: BLE001
                message = f"{type(error).__name__}: {error}"
                case["errors"].append(
                    {
                        "agent": agent,
                        "attempt": attempt,
                        "error": message,
                        "timestamp": datetime.now(UTC).isoformat(),
                    }
                )
                retryable = isinstance(error, RETRYABLE_ERRORS)
                if not retryable or attempt == MAX_ATTEMPTS:
                    # Nothing is guessed: the section stays None and the case escalates.
                    why = (
                        f"failed after {MAX_ATTEMPTS} attempts"
                        if retryable
                        else "hit a non-retryable error"
                    )
                    case["escalation"] = {
                        "agent": agent,
                        "reason": f"{agent} {why}: {message}",
                        "timestamp": datetime.now(UTC).isoformat(),
                    }
                    return None
                sleep(BACKOFF_SECONDS[attempt - 1])
        raise AssertionError("unreachable: the loop returns or raises")

    # The record is saved after every step (DESIGN.md 2).
    store.save(case)
    # Intake sees only the raw application (DESIGN.md 4).
    intake_inputs = {"raw_application": case["raw_application"]}
    case["intake"] = run_step(
        1, "intake", intake_inputs,
        lambda client: intake_agent(intake_inputs["raw_application"], client),
    )
    store.save(case)
    # A failed intake or missing fields mean G2 will refer the case, so enrichment and risk
    # scoring are skipped (DESIGN.md 7.3). Recommendation still runs below.
    if case["intake"] is not None and not case["intake"]["missing_fields"]:
        # Enrichment sees only the intake section, plus the mock sources (DESIGN.md 4).
        enrichment_inputs = {"intake": case["intake"]}
        case["enrichment"] = run_step(
            2, "enrichment", enrichment_inputs,
            lambda client: enrichment_agent(enrichment_inputs["intake"], client, sources),
        )
        store.save(case)
    if case["enrichment"] is not None:
        # Risk scoring sees only the intake and enrichment sections (DESIGN.md 4).
        risk_inputs = {"intake": case["intake"], "enrichment": case["enrichment"]}
        case["risk"] = run_step(
            3, "risk_scoring", risk_inputs,
            lambda client: risk_scoring_agent(
                risk_inputs["intake"], risk_inputs["enrichment"], client
            ),
            client=risk_client,
        )
        store.save(case)
    # Recommendation always runs; its guardrails handle a missing intake or risk (DESIGN.md 5.4).
    recommendation_inputs = {"intake": case["intake"], "risk": case["risk"]}
    case["recommendation"] = run_step(
        4, "recommendation", recommendation_inputs,
        lambda client: recommendation_agent(
            recommendation_inputs["intake"], recommendation_inputs["risk"], client
        ),
    )
    if case["recommendation"] is None:
        # The recommendation agent itself failed, so the orchestrator refers (DESIGN.md 7.3).
        case["recommendation"] = RecommendationOutput(
            decision="refer",
            reasons=["recommendation agent failed"],
            guardrail_applied="recommendation_failed",
        ).model_dump()
    # complete for approve or deny, referred for refer (DESIGN.md 8).
    decision = case["recommendation"]["decision"]
    case["status"] = "referred" if decision == "refer" else "complete"
    store.save(case)
    # A referred case goes to a human underwriter through the review queue (DESIGN.md 8).
    if decision == "refer":
        reasons = case["recommendation"]["reasons"]
        store.add_to_review_queue(case["case_id"], reasons[0] if reasons else "refer")
    # One closing trace line with the case's totals (DESIGN.md 9).
    if tracer is not None:
        tracer.summary(
            case_id=case["case_id"],
            status=case["status"],
            decision=decision,
            duration_ms=round((time.monotonic() - started) * 1000),
        )
    return case
