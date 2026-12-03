---
name: underwriting-tdd
description: TDD and testing standard for the multi-agent underwriting pipeline (Arrange-Act-Assert, one assert per test, behaviour names, project fakes, slow/eval markers, strict xfail, per-unit edge cases). Use whenever writing, reviewing, or refactoring tests or code in this repo, or when running a RED or GREEN step.
---

# Underwriting pipeline: TDD and testing standard

Test standard for this repo. Examples use pytest and the real units of this project:
models, the four agents (intake, enrichment, risk scoring, recommendation), CaseStore,
Tracer, and the orchestrator.

Apply it when writing a new test, reviewing a test diff, or running a RED or GREEN step.
Project decisions (backoff values, retryable errors, risk-level boundaries, schema fields)
live in DESIGN.md. When this file disagrees with DESIGN.md or CLAUDE.md, those win: tell me
so I can fix this file.

## The ten rules

1. **One behaviour per test. One assert per test.** If a test needs two asserts, it is two tests.
2. **The name is the specification.** `test_<unit>_<condition>_<expected>`. A reader knows what
   broke from the name alone.
3. **Arrange, Act, Assert are visibly separate.** Blank line between phases when there is more
   than one line of setup.
4. **Fakes over mocks.** Every external dependency (LLM, credit API, sleep, clock, store path) is
   injected as a parameter. Tests pass small deterministic fakes. No `patch()` on module internals.
5. **Fast by default, slow by marker.** Anything that calls the real LLM is marked `slow` and
   `eval`, skipped without a key, and named `test_real_...`. CI runs `-m "not slow"`.
6. **Known bugs are `xfail(strict=True)` with a reason.** Never skip or delete a test to get green.
7. **Deterministic or it does not ship.** No real time, sleep, randomness, network, or shared
   state in fast tests. Each test builds its own case and its own store.
8. **Test edges deliberately.** Malformed LLM output, missing fields, odd formats, boundaries,
   repeated calls, input not mutated, failures mid-pipeline.
9. **Shared data at module top, named in CAPS; helpers and fakes prefixed `_`.**
10. **Group by unit** with section comments, fast tests first, `test_real_` tests last.

---

## 0. The TDD loop (never skip a step)

1. **Name first.** Write the test name in `unit_condition_expected` form. If you can't name it,
   the behaviour is unclear: ask instead of guessing.
2. **RED.** Write exactly one test. If the unit doesn't exist, add only a stub that raises
   `NotImplementedError`, so the test fails on behaviour, not on an `ImportError` or a typo.
   Run the test file. Paste the real output. Stop.
3. **GREEN.** Write the minimum code that makes this test pass. Run `pytest -m "not slow"`.
   Paste the real output. Stop.
4. **REFACTOR** only when asked. Tests stay green and unchanged.

Never edit, weaken, skip, or delete an existing test to make code pass. If a test looks
wrong, say so and wait.

## 1. One assert per test

Split by observable behaviour, not by line count.

Good: one fact per test. A failure names the exact broken field.

```python
RAW_APP = {"text": "Priya Shah, 34, auto insurance for a 2021 Honda Civic, about 30k coverage."}

def test_intake_agent_extracts_age():
    assert intake_agent(RAW_APP, llm=FakeLLM([VALID_INTAKE_JSON]))["age"] == 34

def test_intake_agent_extracts_coverage_type():
    assert intake_agent(RAW_APP, llm=FakeLLM([VALID_INTAKE_JSON]))["coverage_type"] == "auto"

def test_intake_agent_complete_application_has_no_missing_fields():
    assert intake_agent(RAW_APP, llm=FakeLLM([VALID_INTAKE_JSON]))["missing_fields"] == []
```

Bad: one test, three asserts. The first failure hides the other two.

```python
def test_intake_agent():
    out = intake_agent(RAW_APP, llm=FakeLLM([VALID_INTAKE_JSON]))
    assert out["age"] == 34
    assert out["coverage_type"] == "auto"
    assert out["missing_fields"] == []
```

### Allowed ways to keep one assert

- **Compare a whole value** when the behaviour is the whole value:
  `assert [e["attempt"] for e in case["errors"]] == [1, 2, 3]`
- **Project then compare**:
  `assert [line["agent"] for line in trace] == ["intake_agent", "enrichment_agent", "risk_scoring_agent", "recommendation_agent"]`
- **Set membership** when order doesn't matter:
  `assert set(risk_output) == {"risk_score", "risk_level", "risk_factors", "mitigating_factors", "rationale"}`
- **Parametrize** to run one assert over many cases (section 8).
- `all(...)` / `any(...)` only for true invariants (every trace line has a `case_id`). Prefer a
  list comparison when the data is small, because the failure message is clearer.

### Exception and "must not be called" tests

`pytest.raises` counts as the assert:

```python
def test_risk_output_score_above_one_raises_validation_error():
    with pytest.raises(ValidationError):
        RiskOutput(risk_score=1.4, risk_factors=[], mitigating_factors=[], rationale="x")
```

For "dependency is never called", use an exploding fake, and say why in its message:

```python
def test_recommendation_agent_missing_risk_does_not_call_llm():
    recommendation_agent(INTAKE, risk=None, llm=_exploding_llm)  # raises if the LLM is called
```

Pair it with a separate test for the return value. Never fold both into one test:

```python
def test_recommendation_agent_missing_risk_returns_refer():
    assert recommendation_agent(INTAKE, risk=None, llm=_exploding_llm)["decision"] == "refer"
```

## 2. Names

Pattern: `test_<unit>_<condition>_<expected>`. The condition may be left out for the default
happy path. Use underwriting words, not implementation words.

| Good | Why it works |
|---|---|
| `test_recommendation_agent_missing_risk_returns_refer` | condition and outcome both named |
| `test_run_case_timeout_on_every_attempt_marks_case_referred` | names the failure and the contract |
| `test_run_case_two_timeouts_then_success_completes` | states the recovery behaviour |
| `test_enrichment_agent_unreported_claim_appears_in_discrepancies` | a reader learns the rule from the name |
| `test_risk_scoring_agent_does_not_mutate_intake` | names the side effect that must not happen |
| `test_case_store_save_twice_overwrites_instead_of_duplicating` | states the contract and the wrong alternative |

| Weak | Better |
|---|---|
| `test_intake` / `test_pipeline_works` | never: says nothing about behaviour |
| `test_retry` | `test_run_case_backoff_delay_doubles_between_attempts` |
| `test_recommendation_guardrail` | `test_recommendation_agent_missing_intake_fields_returns_refer` |
| `test_store_and_load` | split: `..._load_returns_saved_record`, `..._unknown_id_raises_case_not_found` |

Rules of thumb:
- If the name needs "and", split the test.
- The name must still be true if the implementation is rewritten.
- Read `pytest --collect-only -q` aloud. It should read as the pipeline's spec.

## 3. Visible AAA

Multi-step tests: blank line between Arrange, Act, and Assert.

```python
def test_run_case_timeout_on_every_attempt_marks_case_referred(store, recorded_sleeps):
    llm = FakeLLM([VALID_INTAKE_JSON, VALID_ENRICHMENT_JSON, VALID_RECOMMENDATION_JSON])
    credit_api = _failing_credit_api(times=99)

    case = run_case(RAW_APP, llm=llm, store=store, credit_api=credit_api, sleep=recorded_sleeps.append)

    assert case["status"] == "referred"
```

A pure function with inline input can be one line:

```python
def test_risk_level_from_score_point_four_is_medium():
    assert risk_level_from_score(0.4) == "medium"
```

If Arrange grows past about 5 lines, move it into a fixture or a `_helper`
(`_completed_case(store)`, `_trace_lines(tmp_path, case_id)`). Logic (`if`, loops) never
belongs in a test body.

## 4. Fakes over mocks

Production code takes its dependencies as parameters. Tests pass tiny deterministic fakes.

**These are intended shapes, not existing code.** Create each fake only in the RED step that
first needs it. If the real signature differs from this table, the code wins: tell me so I
can update this file. Fakes used by more than one test file live in `tests/conftest.py`.

| Fake | Kind | Replaces | Behaviour |
|---|---|---|---|
| `FakeLLM(responses)` | fake + spy | LLM client | Returns queued response texts in order with fixed token usage. Records every `(system, user)` call in `.calls`. Raises if it runs out of responses. |
| `_exploding_llm` | exploding fake | LLM that must not be called | Raises `AssertionError("LLM should not be called when ...")` |
| `_ok_credit_api` | stub | credit bureau | Always returns fixed credit data |
| `_failing_credit_api(times)` | fake | credit bureau | Raises `TimeoutError` on the first `times` calls, then returns fixed credit data |
| `recorded_sleeps` | spy | `time.sleep` in retry | A list. Pass `sleep=recorded_sleeps.append`, so backoff is checked without waiting |
| `store` | isolated resource | CaseStore on disk | `CaseStore(tmp_path)`, fresh per test |

Spy example (records calls, then one assert):

```python
def test_recommendation_agent_does_not_send_enrichment_to_llm():
    llm = FakeLLM([VALID_RECOMMENDATION_JSON])

    recommendation_agent(INTAKE, RISK, llm=llm)

    assert "claims_history" not in llm.calls[0][1]
```

**Prove the fake reproduces the real problem.** When a test claims X handles failure Y, add a
sanity test showing Y really happens without X, using the same fake:

```python
def test_failing_credit_api_raises_timeout_on_first_call():
    # Sanity check of the fake: this is the failure the orchestrator's retry must handle.
    with pytest.raises(TimeoutError):
        _failing_credit_api(times=1)("CUST-4821")

def test_run_case_one_timeout_then_success_completes(store, recorded_sleeps):
    llm = FakeLLM([VALID_INTAKE_JSON, VALID_ENRICHMENT_JSON, VALID_RISK_JSON, VALID_RECOMMENDATION_JSON])

    case = run_case(RAW_APP, llm=llm, store=store,
                    credit_api=_failing_credit_api(times=1), sleep=recorded_sleeps.append)

    assert case["status"] == "complete"
```

Above any fixture data, comment *why* it produces the outcome (for example, "applicant
reports no claims but the mock claims DB has two, so enrichment must flag a discrepancy").

Use `unittest.mock` / `patch` only for code you cannot change to accept injection. Never
assert on call counts when a return value assert would do.

## 5. Fast vs slow markers

Markers are registered in `pyproject.toml` with `--strict-markers`, so a typo fails loudly:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "--strict-markers"
markers = [
    "slow: calls the real LLM or an external resource (deselect with -m 'not slow')",
    "eval: calls a paid API; skipped when LLM_API_KEY is not set",
]
```

- Each agent gets one slow twin against the real LLM, prefixed `test_real_`, that checks the
  real output validates against the agent's Pydantic model.
- Paid tests: `slow` + `eval` + `skipif(not os.environ.get("LLM_API_KEY"), reason="LLM_API_KEY not set")`.
  Run with `-rs` so skip reasons show.
- Real LLM calls cost money. Use `@pytest.fixture(scope="module")` to make one real call and
  reuse its result across that file's asserts.
- CI runs `pytest -m "not slow" -rs`. Run `pytest -m slow -rs` locally with a key.

```python
@pytest.fixture(scope="module")
def real_risk_output():
    return risk_scoring_agent(INTAKE, ENRICHMENT, llm=RealLLM(), credit_api=_ok_credit_api)

@pytest.mark.slow
@pytest.mark.eval
@pytest.mark.skipif(not os.environ.get("LLM_API_KEY"), reason="LLM_API_KEY not set")
def test_real_risk_scoring_agent_score_is_within_range(real_risk_output):
    assert 0.0 <= real_risk_output["risk_score"] <= 1.0
```

## 6. Strict xfail for documented known issues

```python
@pytest.mark.xfail(strict=True, reason="Known issue: intake does not yet parse '30k' as 30000")
def test_intake_agent_shorthand_amount_is_normalized():
    assert intake_agent(SHORTHAND_APP, llm=FakeLLM([SHORTHAND_INTAKE_JSON]))["coverage_amount"] == 30000
```

- The test asserts the **desired** behaviour, not the current bug.
- `reason` names the issue.
- `strict=True` turns an unexpected pass into a failure, forcing the marker off once fixed.
- Never `skip` a known bug. `skip` is only for a missing environment (no API key).

## 7. Determinism and isolation

- Every test gets fresh state: `tmp_path` for the store, traces, and review queue; a fresh
  case record per test. Nothing at module level is mutated.
- No real sleep: retry logic takes `sleep` as a parameter. No real clock: take a `now`
  callable where timestamps matter. No randomness in fast tests.
- Floats use `pytest.approx` (costs, scores), never `==`.
- Type contracts are one assert: `assert isinstance(trace_line["duration_ms"], int)`.
- Tests pass in any order and in parallel.
- **Context bleed is a required test.** Run two different applications through `run_case`
  back to back with the same `llm` and `store` objects, then assert the second record holds
  nothing from the first.

## 8. Edge-case checklist per unit

Each line is at least one test. Items marked *(decide first)* depend on a choice that must be
written in DESIGN.md before the test is written. If it isn't there yet, ask.

**Models (`models.py`)**
- [ ] valid data builds each model
- [ ] each required field missing raises `ValidationError` (parametrize, one id per field)
- [ ] `risk_score` below 0 or above 1 raises
- [ ] negative `coverage_amount` raises
- [ ] decision outside `approve` / `deny` / `refer` raises

**Every agent**
- [ ] happy path, one output field per test
- [ ] malformed LLM JSON raises the documented error
- [ ] LLM JSON with a missing field raises the documented error
- [ ] only the agent's allowed inputs reach the LLM (spy on `FakeLLM.calls`)
- [ ] input dicts are not mutated

**Intake**
- [ ] missing required fields appear in `missing_fields`
- [ ] odd formats are normalized ("30k", age written as text)
- [ ] empty application text *(decide first: refer or raise)*

**Enrichment**
- [ ] applicant not found in mock data is handled, not crashed *(decide first: what is recorded)*
- [ ] self-reported and recorded claims disagree: appears in `discrepancies`

**Risk scoring**
- [ ] `risk_level` comes from the score in code, at each boundary (parametrize the boundaries in DESIGN.md)
- [ ] a credit API timeout propagates out of the agent (retrying is the orchestrator's job)

**Recommendation (fails closed)**
- [ ] `risk` is `None`: returns `refer`
- [ ] `risk` is `None`: LLM is not called (`_exploding_llm`, separate test)
- [ ] `missing_fields` not empty: returns `refer`
- [ ] when a guardrail fires, `guardrail_applied` names the rule
- [ ] LLM returns a decision outside the allowed set: raises, never passes through

**CaseStore**
- [ ] load returns the record that was saved
- [ ] saving twice overwrites instead of duplicating
- [ ] two case IDs never share a file
- [ ] unknown case ID raises a clear error

**Tracer**
- [ ] one trace line per call
- [ ] each required field is present (parametrize, one id per field)
- [ ] a failed attempt is logged with its error and attempt number
- [ ] the agent's output is returned unchanged
- [ ] cost is computed from token counts (`pytest.approx`)

**Orchestrator**
- [ ] happy path ends with `status == "complete"`
- [ ] the case is saved after every step (projected list of saved stages)
- [ ] timeouts, then success within the retry limit: completes
- [ ] timeouts on every attempt: `status == "referred"`
- [ ] after escalation, `risk` is `None`
- [ ] after escalation, the decision is `refer`
- [ ] after escalation, the case ID is in the review queue
- [ ] backoff delays follow the values in DESIGN.md (compare `recorded_sleeps` as a whole list)
- [ ] errors not listed as retryable in DESIGN.md are not retried
- [ ] context bleed: the second case holds no data from the first
- [ ] one failing case does not stop the next case in a batch

**Mock data (guard the test data)**
- [ ] every sample application has a unique ID
- [ ] the sample set includes a clean case, a risky case, and a failure-injection case
- [ ] every applicant in the sample applications exists in the mock lookup data, except ones deliberately missing

### Parametrize for data-driven cases

One assert, many cases, readable ids. Always pass `ids=`, since default ids
(`field0`, `field1`) are useless in CI logs.

```python
REQUIRED_INTAKE_FIELDS = ["full_name", "age", "coverage_type", "coverage_amount"]

@pytest.mark.parametrize("field", REQUIRED_INTAKE_FIELDS, ids=REQUIRED_INTAKE_FIELDS)
def test_intake_output_missing_required_field_raises_validation_error(field):
    data = {k: v for k, v in VALID_INTAKE.items() if k != field}

    with pytest.raises(ValidationError):
        IntakeOutput(**data)
```

## 9. File layout

One test file per module: `test_models.py`, `test_intake_agent.py`, `test_enrichment_agent.py`,
`test_risk_scoring_agent.py`, `test_recommendation_agent.py`, `test_store.py`,
`test_tracing.py`, `test_orchestrator.py`, `test_mock_data.py`.

```python
"""Docstring only in conftest.py: explains the shared fakes and fixtures."""
imports

CAPS_SHARED_DATA = {...}          # module-level test data, never mutated

def _helper(...): ...             # underscore helpers and local fakes

# ---------- happy path ----------
def test_unit_...(): ...

# ---------- invalid LLM output ----------
def test_unit_...(): ...

# ---------- real LLM (slow) ----------
@pytest.mark.slow
def test_real_...(): ...
```

Keep fast tests above slow ones. Never add new fast tests below the slow section.

## Review checklist

When reviewing a test diff or finishing a branch, flag:

1. More than one `assert` (suggest the split, with names).
2. A name missing its condition or expected outcome, or containing "and", "works", or "correct".
3. No visible phase separation in a multi-step test.
4. `patch()` of internals where an injected fake would do.
5. A real LLM call without `slow` / `eval` markers and a `skipif`.
6. `skip` used for a known bug; `xfail` without `strict=True` or a reason.
7. Real sleep, real time, randomness, shared mutable state, or float `==`.
8. A missing item from the section 8 checklist for the unit touched.
9. `parametrize` without `ids`.
10. Logic in a test body (`if`, `for` building expectations).
11. A fake or fixture created before a RED step needed it.
12. An existing test edited in a GREEN step.