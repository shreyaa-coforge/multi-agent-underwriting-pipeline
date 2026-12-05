# Multi-Agent Underwriting Pipeline

Four LLM-powered agents (intake, enrichment, risk scoring, recommendation) process an insurance application.
A plain-Python orchestrator runs them in a fixed order and returns approve, deny, or refer to a human underwriter.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Configure

```bash
cp .env.example .env
```

Fill in `.env` with your endpoint, keys and model names. Never commit it.

## Tests

```bash
pytest -m "not slow"     # fast tests
pytest -m slow -rs       # slow tests (real models; needs AZURE_FOUNDRY_API_KEY and OPENAI_API_KEY in .env)
ruff check .             # lint
```

## Run

```bash
python scripts/run_pipeline.py --scenarios 1 2 3
python scripts/run_pipeline.py --scenarios 7 --inject-timeout 7 --fail-times 3
python scripts/run_pipeline.py --scenarios 8 --inject-timeout 8 --fail-times 2
python scripts/print_trace.py APP-001
python scripts/analyze_costs.py --volume 10000
```

Design decisions are in [DESIGN.md](DESIGN.md).
