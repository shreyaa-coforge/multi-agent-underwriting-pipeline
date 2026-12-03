# Multi-Agent Underwriting Pipeline

FDE training lab. A property (homeowners) insurance application goes through four LLM-powered agents
(intake, enrichment, risk scoring, recommendation) run in a fixed order by a
plain-Python orchestrator. The result is approve, deny, or refer to a human underwriter.

## Architecture (decided; do not change without asking me)

- Fixed prompt-chaining workflow. The orchestrator contains no LLM calls.
- Shared state: one case record per application, saved as `data/cases/<case_id>.json`
  through `CaseStore.save(case)` and `CaseStore.load(case_id)`.
- Only the orchestrator reads or writes the case record. Agents never import the store.
  Each agent receives only its allowed slice as arguments and returns a dict.
- Read access per agent:
  - intake: `raw_application`
  - enrichment: `intake`
  - risk_scoring: `intake`, `enrichment`
  - recommendation: `intake`, `risk`
- Each agent: optional non-LLM work, one call to an injected `llm` parameter (an
  `LLMClient`), then validation against a Pydantic model. Invalid output raises
  `InvalidLLMOutputError`.
- Agents depend only on `LLMClient` and never import a vendor SDK. Fast tests use a FakeLLM
  that implements `LLMClient`. No real API calls in fast tests.
- Model access follows DESIGN.md section 6: each vendor adapter is the only file that
  imports its SDK; `FallbackLLM` tries Claude Opus, then Claude Sonnet, and falls back only
  on `LLMTimeoutError` or `LLMUnavailableError`, never on `LLMConfigError`; `build_llm` in
  `factory.py` picks the adapters from `LLM_PROVIDER`.
- Tracing: `Tracer.run(...)` wraps every agent call and appends one line per attempt
  to `data/traces/<case_id>.jsonl` (case_id, step, agent, attempt, status, input, output,
  error, provider, model, fallback_used, primary_error, duration_ms, input_tokens,
  output_tokens, cost_usd, timestamp).
- Failure handling: retry with exponential backoff on retryable errors, then escalate.
  Sleep is injected so tests never really wait. On escalation: `risk = null`,
  `status = "referred"`, recommendation `refer` with `guardrail_applied`, and an entry
  appended to `data/review_queue.json`. Exact retry limits, backoff values, and the list
  of retryable errors are in DESIGN.md.
- Recommendation fails closed: a missing risk score or missing intake fields always
  produces `refer`, whatever the LLM says.

## Source of truth for decisions

DESIGN.md holds all design decisions: state pattern, case record schema, backoff values,
retryable errors, risk-level boundaries, and edge-case handling. If a decision you need
is not in DESIGN.md, ask me. Do not invent one.

## Project layout

```
underwriting/          # package
  agents/              # intake.py, enrichment.py, risk_scoring.py, recommendation.py
  models.py            # Pydantic schemas for each case record section
  config.py            # settings from environment variables
  llm/                 # base.py (LLMClient, LLMResponse, errors), anthropic_foundry.py,
                       # openai_adapter.py, fallback.py, factory.py, fault_injection.py,
                       # pricing.py
  mock_data.py         # mock credit bureau, claims history, property records, hazard data,
                       # inspection reports
  store.py             # CaseStore
  tracing.py           # Tracer, cost calculation
  orchestrator.py      # run_case, retry, escalate
scripts/               # run_pipeline.py, analyze_costs.py
tests/                 # one test file per module, shared fakes in conftest.py
data/                  # runtime output, git-ignored except sample applications
```

## How we work (strict)

- TDD, red then green then refactor. One behaviour at a time.
- RED step: write exactly one test. Run it. Show the real output. Confirm it fails for
  the right reason (assertion or NotImplementedError, not a typo or import error).
  Then stop. Do not write implementation code in a RED step.
- GREEN step: write the minimum code to make that test pass. Run the full fast suite.
  Show the real output. Then stop.
- Never edit, weaken, skip, or delete an existing test to make something pass.
  If a test looks wrong, tell me and wait.
- Only create or edit the files named in my request. If another file seems needed, ask first.
- No new dependencies without asking.
- No speculative features, config options, or abstractions I did not ask for.
- If a requirement is unclear, ask instead of guessing.
- Always paste actual command output. Never just say "tests pass".

## Git workflow

- Never commit or push to main. All work happens on a feature branch named
  feat/<unit>, docs/<topic>, or chore/<topic>, created from an up-to-date main.
- Commit after each RED step and each GREEN step, separately:
  - RED:   test(<unit>): <test name> (red)
  - GREEN: feat(<unit>): <what now works> (green)
- Only commit, push, open a PR, or merge when I explicitly ask. Never force-push.
- When I ask for a PR, use: gh pr create --base main, with a body that lists the
  behaviours covered and pastes the final pytest -m "not slow" output.
- Merge only with gh pr merge --merge (never squash), and only after CI is green.
- Never commit .env or anything under data/ except sample applications.

## Testing standard

Follow `.claude/skills/underwriting-tdd/SKILL.md` for every test.

## Commands

- Fast tests: `pytest -m "not slow"`
- Slow tests: `pytest -m slow -rs` (needs AZURE_FOUNDRY_API_KEY or OPENAI_API_KEY in .env)
- Lint: `ruff check .`

## Code style

Python 3.11+, type hints everywhere, small functions, no global mutable state,
no `print` in library code (scripts may print).