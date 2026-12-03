# Multi-Agent Underwriting Pipeline

FDE training lab. A property (homeowners) insurance application goes through four
LLM-powered agents (intake, enrichment, risk scoring, recommendation) run in a fixed order
by a plain-Python orchestrator. The result is approve, deny, or refer to a human underwriter.

## Source of truth

DESIGN.md holds every design decision. If a decision you need is not in DESIGN.md, ask me.
Do not invent one. Build only what DESIGN.md describes.

## Architecture (decided; do not change without asking me)

- Fixed workflow. The orchestrator makes no LLM calls.
- One case record per application, saved as `data/cases/<case_id>.json` through
  `CaseStore.save(case)` and `CaseStore.load(case_id)`. Only the orchestrator reads or writes
  it. Agents never import the store and never mutate their inputs.
- What each agent receives:
  - intake: `raw_application`
  - enrichment: `intake`
  - risk scoring: `intake`, `enrichment`
  - recommendation: `intake`, `risk`
- Each agent: optional code before the LLM, one `llm.complete(system, user)` call, then
  validation against its Pydantic model. Bad output raises `InvalidLLMOutputError`.
- Agents depend only on `LLMClient` (`underwriting/llm/base.py`) and never import a vendor
  SDK. Fast tests use `FakeLLM`. No real API calls in fast tests.
- Recommendation guardrails run in code before the LLM: G2 (intake missing or
  `missing_fields` not empty), then G1 (`risk` is null), each giving `refer` with no LLM call.
  G3 changes an `approve` on a high-risk case to `refer`.
- Retry, escalation, fallback, and tracing rules are in DESIGN.md sections 6, 7, and 9.

## Project layout

```
underwriting/
  agents/          # intake.py, enrichment.py, risk_scoring.py, recommendation.py
  llm/             # base.py, anthropic_foundry.py, openai_adapter.py, fallback.py,
                   # factory.py, fault_injection.py, pricing.py
  config.py        # settings from .env
  models.py        # Pydantic models for each case record section
  mock_data.py     # the five mock sources and the sample applications
  store.py         # CaseStore and the review queue
  tracing.py       # Tracer
  orchestrator.py  # run_case: order, retry, escalation
scripts/           # run_pipeline.py, print_trace.py, analyze_costs.py
tests/             # one test file per module; shared fakes in conftest.py
data/              # runtime output (git-ignored)
```

## How we work (strict)

- TDD, red then green then refactor. One behaviour at a time.
- RED step: write the tests for one small group of related behaviours (usually 2 to 6, one
  unit). Run them. Show the real output. Confirm each fails for the right reason
  (an assertion or NotImplementedError, not a typo or import error). Then stop.
  Do not write implementation code in a RED step.
- GREEN step: write the minimum code to make that test pass. Run the full fast suite. Show
  the real output. Then stop.
- Never edit, weaken, skip, or delete an existing test to make something pass. If a test
  looks wrong, tell me and wait.
- Only create or edit the files named in my request. If another file seems needed, ask first.
- No new dependencies without asking.
- No features, options, or abstractions that DESIGN.md doesn't describe.
- If a requirement is unclear, ask instead of guessing.
- Always paste the actual command output. Never just say "tests pass".

## Git workflow

- Never commit or push to main. Work on a branch named feat/<unit>, docs/<topic>, or
  chore/<topic>, created from an up-to-date main.
- Commit RED and GREEN steps separately:
  - RED:   test(<unit>): <test name> (red)
  - GREEN: feat(<unit>): <what now works> (green)
- Only commit, push, open a PR, or merge when I ask. Never force-push.
- PRs: `gh pr create --base main`, with a body listing the behaviours covered and the final
  `pytest -m "not slow"` output.
- Merge only with `gh pr merge --merge` (never squash), and only after CI is green.
- Never commit `.env` or anything under `data/`.

## Testing standard

Follow `.claude/skills/underwriting-tdd/SKILL.md` for every test.

## Commands

- Fast tests: `pytest -m "not slow"`
- Slow tests: `pytest -m slow -rs` (needs AZURE_FOUNDRY_API_KEY or OPENAI_API_KEY in .env)
- Lint: `ruff check .`

## Code style

Python 3.11+, type hints, small functions, no global mutable state, no `print` in library
code (scripts may print).