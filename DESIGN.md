# Design: Multi-Agent Property Underwriting Pipeline

This document records the design decisions, written before implementation. It is the source
of truth for the code, the tests, and CLAUDE.md. If the code needs a decision that isn't
here, it gets added here first.

All applicants, mock data, and example values in this document are made up for the lab.

## 1. Problem

An applicant submits a property (homeowners) insurance application. The pipeline:

1. **Intake:** turns the application text into structured fields.
2. **Enrichment:** looks up external data about the applicant and the property.
3. **Risk scoring:** produces a risk score.
4. **Recommendation:** decides approve, deny, or refer to a human underwriter.

Every step is traced (input, output, duration, tokens). A failure never crashes the run and
never produces a silent wrong answer: when the system can't decide safely, it refers the case.

## 2. Architecture

A **fixed workflow**: every application goes through the same four agents in the same order.
The order is set in code, because underwriting always follows the same sequence and a fixed
order is predictable, easy to trace, and easy to test.

```
raw application
      │
      ▼
 Intake ──▶ Enrichment ──▶ Risk scoring ──▶ Recommendation
      │          │               │                │
      └──────────┴───────┬───────┴────────────────┘
                         ▼
          Case record (one JSON file per application)
                         │
              ┌──────────┴──────────┐
              ▼                     ▼
       Trace log (JSONL)    Human review queue
```

- **Agent:** a function with one job, its own prompt, scoped inputs, one LLM call, and a
  validated output (a Pydantic model).
- **Orchestrator:** plain Python, no LLM calls. It creates the case record, calls the agents
  in order, gives each agent only the data it may read, saves the record after every step,
  traces every call, and handles retry and escalation.

## 3. State and memory decision

### Decision: one shared case record per application, with scoped access

All state for one application lives in a **case record**, saved as `data/cases/<case_id>.json`.
Only the orchestrator reads or writes it. Each agent receives only the sections it is allowed
to read, and the orchestrator writes the agent's output into that agent's own section.

### Alternatives considered

| Option | Why not chosen |
|---|---|
| Shared store, every agent reads and writes directly | Nothing stops an agent from reading data it shouldn't use or overwriting another agent's section. |
| Message passing, each agent hands its output to the next | The case's state is spread across messages, so there is no single record to audit, and if a step fails the earlier results are not kept in one place. |
| **Shared record, scoped by the orchestrator (chosen)** | One file shows the whole case, access rules are enforced in one place, and results are on disk after every step. |

### Short-term vs long-term memory

- **Short-term:** each agent's prompt and LLM response exist only for that call. Nothing
  carries over between calls or between applications.
- **Long-term:** the case record on disk, kept after the run for review.

### Preventing memory bugs

| Risk | Prevention |
|---|---|
| Context bleed (one applicant's data in another's case) | A new case record and `case_id` per application; no global state. A test runs two applications back to back and checks the second record holds nothing from the first. |
| An agent running on missing upstream data | The orchestrator runs agents in a fixed order and skips an agent whose input section is missing (section 7.3). |
| Two cases overwriting each other | One file per `case_id`, written to a temp file and then renamed. |

## 4. Read and write access

| Component | Reads | Writes |
|---|---|---|
| Orchestrator | everything | `case_id`, `status`, timestamps, `raw_application`, `errors`, `escalation`; `recommendation` only if the recommendation agent itself fails |
| Intake | `raw_application` | `intake` |
| Enrichment | `intake` | `enrichment` |
| Risk scoring | `intake`, `enrichment` | `risk` |
| Recommendation | `intake`, `risk` | `recommendation` |

Agents never touch the store and never change their inputs.

## 5. Agents

### 5.1 Intake

- **Input:** `raw_application` = `{application_id, applicant_id, text, submitted_at}`.
  `applicant_id` comes from the submission system and is copied through unchanged.
- **Before the LLM:** if the text is empty, skip the LLM and return every field as `null`.
- **LLM:** extracts the fields below as JSON. The prompt says: if a value is not stated or is
  ambiguous, return `null`; never guess. ("350k" becomes 350000; "built in the 90s" stays `null`.)
- **Normalization:** stating a fact in other words is not guessing. Code maps common words to
  the allowed values:
  - `construction_type`: brick, stone, block, concrete block, stucco -> `masonry`; wood,
    timber, wood-frame -> `frame`; steel, reinforced concrete -> `fire_resistive`.
  - `property_type`: house, detached, single-family -> `single_family`; apartment, flat,
    condo -> `condo`; townhouse, row house -> `townhouse`; duplex, triplex -> `multi_family`.
  - A roof described as new or brand new has `roof_age_years` 0.
  - Vague values ("built in the 90s", "older roof") stay `null`.
- **After the LLM, in code:** `missing_fields` lists every required field that is `null`. If
  `coverage_type` is anything other than `homeowners`, it is also added to `missing_fields`
  as unsupported.
- **Required fields:** `full_name`, `property_address`, `coverage_type`, `property_type`
  (`single_family`, `condo`, `townhouse`, `multi_family`), `year_built`, `construction_type`
  (`frame`, `masonry`, `fire_resistive`), `dwelling_coverage_amount`
- **Optional fields:** `square_feet`, `roof_age_years`, `occupancy`, `self_reported_claims`
- **Output model:** `IntakeOutput`

### 5.2 Enrichment

- **Input:** `intake`
- **Before the LLM, in code:** look up the applicant in five mock sources:

| Source | Provides |
|---|---|
| Credit bureau | Credit band: `excellent`, `good`, `fair`, `poor` |
| Claims history | Past claims: year, type, payout |
| Property records | Year built, roof age, construction type |
| Hazard data | Flood zone, wildfire risk, distance to a fire station |
| Inspection reports | Findings and whether each was repaired (most homes have none) |

  - A source with no entry for the applicant goes into `data_gaps` (a missing inspection
    report is normal and is not a gap).
  - `discrepancies` lists where the application and the records disagree: number of claims,
    roof age (5 years or more apart), year built (5 years or more apart).
- **LLM:** writes a short `summary` of what matters for risk.
- **Output model:** `EnrichmentOutput`: `credit_band`, `claims_history`, `property_records`,
  `hazards`, `inspection`, `data_gaps`, `discrepancies`, `summary`

### 5.3 Risk scoring

- **Input:** `intake`, `enrichment`. No external calls; its only dependency is the LLM.
- **LLM:** returns `risk_score` (0 to 1), `risk_factors`, `mitigating_factors`, `rationale`.
  The prompt tells it to weigh claims, roof age, construction, hazards, credit, unrepaired
  damage, data gaps, and discrepancies.
- **Score anchors in the prompt:** about 0.1 to 0.3 for a newer masonry home with no claims,
  good credit and no hazards; 0.4 to 0.7 for mixed signals; 0.75 and up for several serious
  factors.
- **After the LLM, in code:** `risk_level` from the score:

| Score | Level |
|---|---|
| below 0.4 | `low` |
| 0.4 to 0.7 | `medium` |
| above 0.7 | `high` |

- **Output model:** `RiskOutput`
- **Failure demo point:** the timeout for Part 5 is injected into this agent's LLM call (7.4).

### 5.4 Recommendation

- **Input:** `intake`, `risk` (either may be `null` after a failure)
- **Guardrails, in code, checked in this order.** A guardrail always wins over the LLM.

| ID | Condition | Result | LLM called? |
|---|---|---|---|
| G2 | `intake` is `null`, or `missing_fields` is not empty | `refer` | No |
| G1 | `risk` is `null` | `refer` | No |
| G3 | `risk_level` is `high` and the LLM says `approve` | changed to `refer` | Yes |

- **LLM:** recommends `approve`, `deny`, or `refer`, with reasons.
- **Decision policy in the prompt:** `approve` for low risk with no discrepancies; `deny` for
  high risk backed by clear facts; `refer` for medium risk, any discrepancy, important data
  gaps, or real uncertainty. Null optional fields (`occupancy`, `square_feet`) are never a
  reason to refer; only `missing_fields` matters, and G2 handles it.
- **Output model:** `RecommendationOutput`: `decision`, `reasons`, `guardrail_applied`

## 6. LLM layer: adapter pattern and fallback

This follows the adapter pattern from class: the agents depend on one interface, each vendor
gets an adapter, setup code picks the adapter, and the fallback wrapper uses the same
interface. (Class names: `TextModel` is our `LLMClient`; `ModelUnavailable` is our
`LLMUnavailableError`.)

### 6.1 Interface

```python
class LLMClient(Protocol):
    def complete(self, system: str, user: str) -> LLMResponse: ...

@dataclass(frozen=True)
class LLMResponse:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    provider: str
    model: str
    fallback_used: bool = False
    primary_error: str | None = None
```

It returns `LLMResponse` instead of a plain string because tracing needs the tokens and the
model that answered. It takes `system` and `user` separately because Claude and OpenAI accept
the system prompt in different parameters, and mapping that is the adapter's job.

### 6.2 Pieces

| Piece | File | Job |
|---|---|---|
| `LLMClient`, `LLMResponse`, errors | `llm/base.py` | The shared interface |
| `ClaudeFoundryAdapter` | `llm/anthropic_foundry.py` | Claude (through Azure AI Foundry): call, parse, map errors |
| `OpenAIAdapter` | `llm/openai_adapter.py` | OpenAI: call, parse, map errors |
| `FallbackLLM(primary, fallback)` | `llm/fallback.py` | Tries the primary; on `LLMTimeoutError` or `LLMUnavailableError`, tries the fallback once |
| `build_llm(settings)` | `llm/factory.py` | The only place SDK clients are built; picks adapters from `LLM_PROVIDER` |
| `FaultInjectingLLM(inner, fail_times)` | `llm/fault_injection.py` | Raises `LLMTimeoutError` for its first `fail_times` calls, then passes through (7.4) |
| prices | `llm/pricing.py` | Price per token for each model, entered by me |

- Adapters receive an already-built SDK client in their constructor, so tests can pass a fake one.
- `LLM_PROVIDER=anthropic_foundry` (default) builds `FallbackLLM(Opus adapter, OpenAI
  adapter)`: Claude Opus through Azure Foundry first, then OpenAI through my personal key.
  The fallback is a different vendor on purpose, so it still works if Foundry is down.
  `LLM_PROVIDER=openai` builds one `OpenAIAdapter` on its own (the vendor-swap demo).
  Switching vendors changes `.env`, not code.
- The SDK clients are built with their own automatic retries turned off and a timeout of
  `LLM_TIMEOUT_SECONDS`, so every retry happens in the orchestrator and shows in the trace.

### 6.3 Errors

| Error | Meaning | Fallback? | Orchestrator retry? |
|---|---|---|---|
| `LLMTimeoutError` | Call took longer than the timeout | Yes | Yes |
| `LLMUnavailableError` | Overloaded, rate-limited, or server error | Yes | Yes |
| `LLMConfigError` | Bad key, endpoint, or model name | No | No |
| `InvalidLLMOutputError` | Agent got malformed or invalid JSON (raised by the agent) | No | Yes |

### 6.4 Configuration (`.env`, never committed; `.env.example` lists the names)

`LLM_PROVIDER`, `AZURE_FOUNDRY_ENDPOINT`, `AZURE_FOUNDRY_API_KEY`, `CLAUDE_MODEL`
(Opus), `OPENAI_API_KEY`, `OPENAI_MODEL`,
`LLM_TIMEOUT_SECONDS` (default 30).

## 7. Failure handling

### 7.1 Retry

| Setting | Value |
|---|---|
| Attempts per agent | 3 |
| Backoff | 0.5 s, then 1.0 s |
| Where | The orchestrator. `sleep` is injected so tests don't wait. |
| Retried | `LLMTimeoutError`, `LLMUnavailableError`, `InvalidLLMOutputError` |
| Not retried | `LLMConfigError` and any other exception: escalate straight away |

Fallback happens inside one attempt (Opus, then OpenAI). Retry happens across attempts.

### 7.2 Escalation

When an agent's retries run out, or it hits a non-retryable error:

1. Each failed attempt is added to `errors` and logged in the trace.
2. That agent's section is set to `null`. Nothing is guessed.
3. `escalation` records the agent, reason, and time.
4. The decision becomes `refer`, `status` becomes `referred`, and the case is added to
   `review_queue.json` in the case store's folder (`data/runs/cases/review_queue.json`
   in a run).
5. The run moves on to the next application.

### 7.3 Every case still ends with a decision

| Agent that fails | Skipped | Decision made by |
|---|---|---|
| Intake | Enrichment, risk scoring | Recommendation: G2 (no LLM call) |
| Enrichment | Risk scoring | Recommendation: G1 (no LLM call) |
| Risk scoring | none | Recommendation: G1 (no LLM call) |
| Recommendation | none | Orchestrator writes `refer` with reason "recommendation agent failed" and `guardrail_applied` "recommendation_failed" |

If intake succeeds but has `missing_fields`, enrichment and risk scoring are skipped to save
LLM calls, and G2 refers the case. That is not a failure, so there is no `escalation`.

### 7.4 Simulating the failure in a real run (Part 5)

`run_case` takes an optional `risk_llm`, the client used only by the risk agent (it defaults
to the normal client). `run_pipeline.py` passes `FaultInjectingLLM(normal_client, fail_times)`
for one chosen application:

- Scenario 7: `fail_times=3`, every attempt times out, and the case escalates.
- Scenario 8: `fail_times=2`, the third attempt reaches the real model, and the case recovers.

Tests use `FakeLLM` for the same behaviours.

`FaultInjectingLLM` wraps the whole client, outside `FallbackLLM`, so each injected timeout is
one failed orchestrator attempt and goes straight to retry and escalation. Model fallback
(Opus to OpenAI) is tested separately with `FakeLLM`.

## 8. Case record

```json
{
  "case_id": "APP-001",
  "status": "complete",
  "created_at": "...", "updated_at": "...",
  "raw_application": {"application_id": "APP-001", "applicant_id": "CUST-1001",
                      "text": "Daniel Okafor. Homeowners insurance for my single-family brick house at 18 Maple Court, built 2015. Coverage $350,000. No claims.",
                      "submitted_at": "..."},
  "intake": {"applicant_id": "CUST-1001", "full_name": "Daniel Okafor", "coverage_type": "homeowners",
             "property_type": "single_family", "year_built": 2015, "construction_type": "masonry",
             "dwelling_coverage_amount": 350000, "self_reported_claims": [], "missing_fields": [], "...": "..."},
  "enrichment": {"credit_band": "excellent", "claims_history": [], "data_gaps": [],
                 "discrepancies": [], "summary": "...", "...": "..."},
  "risk": {"risk_score": 0.15, "risk_level": "low", "risk_factors": [],
           "mitigating_factors": ["masonry", "no claims"], "rationale": "..."},
  "recommendation": {"decision": "approve", "reasons": ["Low risk"], "guardrail_applied": null},
  "errors": [],
  "escalation": null
}
```

`created_at` and `updated_at` are both set when the case is created.

| Status | Meaning |
|---|---|
| `in_progress` | Still running |
| `complete` | Decision is `approve` or `deny` |
| `referred` | Decision is `refer` (LLM, guardrail, or failure); the case is in the review queue |

## 9. Tracing

`Tracer` wraps every agent attempt and appends one line to `data/traces/<case_id>.jsonl`:

```json
{"case_id": "APP-001", "step": 3, "agent": "risk_scoring", "attempt": 1, "status": "ok",
 "input": {...}, "output": {...}, "error": null,
 "provider": "anthropic_foundry", "model": "<Opus deployment>", "fallback_used": false,
 "input_tokens": 610, "output_tokens": 95, "cost_usd": 0.0, "duration_ms": 2100,
 "timestamp": "..."}
```

- The tracer gives the agent a small recording wrapper around its `LLMClient`, so it captures
  the tokens and model of every call, including calls whose answer later fails validation.
- Tokens come from the vendor's usage data. If the vendor returns none, they are `null`, not 0.
- `cost_usd` = tokens × prices from `pricing.py` (`null` if the price or tokens are unknown).
- A step that makes no LLM call (a guardrail) logs 0 tokens and no model.
- After the case finishes, one summary line records the total `duration_ms`, tokens, cost,
  and decision.
- `scripts/print_trace.py` prints a case's trace as a readable table for the screenshots.

## 10. Cost and latency

- **Latency per case:** the summary line's total `duration_ms`, measured from start to finish
  (so it includes retries and backoff). Per-step durations show where the time went.
- **Cost per case:** the sum of `cost_usd` over the case's calls.
- **Targets (set before building):** real-time use needs under 10 seconds per case. Overnight
  batch has no latency limit; cost per case matters more.
- **Method:** `scripts/analyze_costs.py` reads the traces of scenarios 1, 2, and 3 and prints
  each case's latency, calls, tokens, and cost.
- **Conclusion:** written here after the real runs, comparing measured latency with the
  real-time target and stating whether real-time or batch fits.

The agents must run in order, since each needs the previous output. The five enrichment
lookups are independent and could run in parallel if enrichment turns out to be slow.

### 10.1 Measured results (real run, Claude Opus 5.5 on Azure Foundry, 3 cases)

| Case | Decision | Duration | Real-time target (10 s) | Tokens in / out | Cost |
|---|---|---|---|---|---|
| APP-001 (clean masonry home) | approve | 9.1 s | met | 2,643 / 894 | $0.0285 |
| APP-002 (old frame home, claims, flood) | deny | 11.2 s | missed | 2,981 / 1,149 | $0.0349 |
| APP-003 (claims and roof discrepancy) | refer | 8.5 s | met | 3,042 / 867 | $0.0295 |

- Average 9.6 s per case, maximum 11.2 s. Each case made 4 model calls, one per agent.
- Slowest step: risk scoring (2.9 s average), then intake (2.4 s), recommendation (2.3 s),
  enrichment (2.0 s).
- Average cost $0.031 per case, so about $310 per month at 10,000 applications.
- Output tokens are about a quarter of the tokens but over 60% of the cost
  ($20 vs $4 per million).

### 10.2 Conclusion: batch fits; real-time does not, without changes

**Real-time is not reliable.** The average (9.6 s) is just under the 10 s target, but one of
three cases missed it, and there is no headroom: a single retry adds at least 0.5 s of
backoff plus another 2 to 3 s model call, and a timeout can add up to the 30 s per-call
limit. The four agents can't run in parallel, because each needs the previous agent's output.

**Overnight batch is the right fit,** with one condition: at 9.6 s per case, 10,000
applications would take about 27 hours one after another. Cases are independent, so
running about 4 in parallel brings that to about 7 hours, inside an overnight window
(subject to the model's rate limits).

**Cost is not the constraint.** About $0.03 per case is small next to the value of an
underwriting decision. If cost needed to come down, shortening the rationale and reasons
(output tokens) would have the biggest effect.

**What real-time would need:** a faster, cheaper model for the light steps (enrichment only
writes a summary; intake only extracts fields), shorter outputs, and a submit-then-notify
flow instead of making the applicant wait on screen.

**Limits of this analysis:** three cases from one run, normal path only. No percentiles are
claimed. Failure paths (retries, fallback, escalation) take longer; see scenarios 7 and 8.

## 11. Testing

- **TDD:** red, green, refactor, one behaviour at a time, following
  `.claude/skills/underwriting-tdd/SKILL.md`.
- **Fast tests (run in CI):** every agent on its own, the models, store, tracer, guardrails,
  adapters (with a fake SDK client), fallback, fault injector, and the orchestrator end to
  end. They use `FakeLLM`, fake sources, a temporary store, and recorded sleeps. No keys, no cost.
- **Slow tests (local only):** `test_real_...`, marked `slow` and `eval`, check that each real
  adapter (Claude on Foundry, OpenAI) answers once. Skipped when the key isn't set. The agents
  themselves are exercised against the real model by the pipeline runs in section 10 and
  section 7.4.

### Scenarios

| # | Scenario | Expected |
|---|---|---|
| 1 | Newer masonry home, no claims, excellent credit | LLM decides (likely `approve`) |
| 2 | Old frame home, old roof, two water claims, flood zone, poor credit | LLM decides (likely `deny` or `refer`); G3 blocks `approve` if `high` |
| 3 | Says no claims and a new roof; records disagree | `discrepancies` listed; LLM decides (likely `refer`) |
| 4 | Missing year built and coverage amount | `refer` via G2; enrichment and risk skipped |
| 5 | Empty application | `refer` via G2; no LLM calls |
| 6 | Asks for auto insurance | `refer` via G2 (unsupported coverage) |
| 7 | Risk LLM times out on every attempt | escalated; `risk` is `null`; `refer` via G1; in the review queue |
| 8 | Risk LLM times out twice, then succeeds | recovers; no escalation |
| 9 | Applicant not found in claims history or property records | `data_gaps` listed; LLM decides |

- **Traced for the submission:** scenarios 1, 2, and 3.
- **Failure demonstration:** scenarios 7 and 8.
- Tested with FakeLLM only: malformed JSON (retried), a config error (not retried), G3
  overriding `approve`, the recommendation agent failing, Opus failing and OpenAI answering,
  and context bleed.

## 12. CI

`.github/workflows/ci.yml` runs on every pull request and on pushes to `main`:
`pip install -e ".[dev]"`, `ruff check .`, `pytest -m "not slow" -rs`. It needs no secrets.

## 13. Build order

| Step | Build | Rubric |
|---|---|---|
| 0 | This document, merged before any code | R1 |
| 1 | Models, `CaseStore`, mock data, `LLMClient` + errors, `FakeLLM` | R1, R3 |
| 2 | Intake agent | R2 |
| 3 | Enrichment agent, then connect intake → enrichment in the orchestrator | R2, R3 |
| 4 | Tracer | R4 |
| 5 | Risk scoring agent, then connect it | R2, R3 |
| 6 | Recommendation agent with guardrails, then connect it | R2, R3 |
| 7 | Retry, escalation, fault injector | R7 |
| 8 | Adapters, fallback, factory | supports R4, R7 |
| 9 | Real runs of scenarios 1, 2, 3 and the trace printer | R5 |
| 10 | Cost and latency analysis written into section 10 | R6 |
| 11 | Real runs of scenarios 7 and 8 | R7 |
| 12 | Green CI on `main` | R8 |

## 14. Rubric coverage

| Rubric item | Points | Designed in | Evidence for the PDF |
|---|---|---|---|
| R1 State/memory designed and justified first | 8 | 3, 4 | Sections 3 and 4; this PR merged before any code |
| R2 Four agents, each unit tested | 15 | 5, 11 | Each `tests/test_<agent>_agent.py` and its passing output |
| R3 Pipeline connects all four via the state pattern | 15 | 2, 3, 4, 8 | `orchestrator.py`, `store.py`, a saved case file |
| R4 Tracing: agent, input/output, duration, tokens | 15 | 9 | `tracing.py` and a trace file |
| R5 Legible traces for 3 applications | 8 | 9, 11 | Trace tables for scenarios 1, 2, 3 |
| R6 Cost/latency analysis with a conclusion | 12 | 10 | Measured numbers and the real-time vs batch conclusion |
| R7 Failure: retry then escalate, no crash | 17 | 6.3, 7 | Scenarios 7 and 8: code, trace, case file, review queue |
| R8 Passing CI | 10 | 12 | Green Actions run on `main` |

## 15. Out of scope

Real external data, resuming a case after a crash, real queues or webhooks, a database
server, a user interface, running applications in parallel, and insurance other than
homeowners.