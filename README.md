# Multi-Agent Underwriting Pipeline

Four LLM-powered agents (intake, enrichment, risk scoring, recommendation) process an insurance application.
A plain-Python orchestrator runs them in a fixed order and returns approve, deny, or refer to a human underwriter.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Tests

```bash
pytest -m "not slow"     # fast tests
pytest -m slow -rs       # slow tests (real LLM, needs LLM_API_KEY)
ruff check .             # lint
```
