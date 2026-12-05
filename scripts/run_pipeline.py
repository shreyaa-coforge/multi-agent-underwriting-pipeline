"""Run sample applications through the pipeline with the real LLM (DESIGN.md 7.4, 9).

Educational simulation on synthetic data only.

    python scripts/run_pipeline.py                           # scenarios 1 2 3
    python scripts/run_pipeline.py --scenarios 7 --inject-timeout 7 --fail-times 3
    python scripts/run_pipeline.py --scenarios 8 --inject-timeout 8 --fail-times 2
"""

import argparse
import time
from pathlib import Path

from underwriting.config import load_settings
from underwriting.llm.factory import build_llm
from underwriting.llm.fault_injection import FaultInjectingLLM
from underwriting.llm.pricing import PRICES
from underwriting.mock_data import mock_sources, sample_applications
from underwriting.orchestrator import run_case
from underwriting.store import CaseStore
from underwriting.tracing import Tracer


def main() -> None:
    args = _parse_args()
    llm = build_llm(load_settings())
    store = CaseStore(args.out / "cases")
    tracer = Tracer(args.out / "traces", prices=PRICES)
    applications = {sample["scenario"]: sample["application"] for sample in sample_applications()}

    for scenario in args.scenarios:
        application = applications.get(scenario)
        if application is None:
            print(f"scenario {scenario}: no such sample application, skipped")
            continue
        # The fault goes only into the risk agent's client, for one scenario (DESIGN.md 7.4).
        risk_llm = (
            FaultInjectingLLM(llm, args.fail_times) if scenario == args.inject_timeout else None
        )
        started = time.monotonic()
        try:
            case = run_case(
                application,
                llm=llm,
                store=store,
                sources=mock_sources(),
                tracer=tracer,
                sleep=time.sleep,
                risk_llm=risk_llm,
            )
        # One failing case must not stop the others; report it and move on.
        except Exception as error:  # noqa: BLE001
            print(f"{application['application_id']}  run failed: {type(error).__name__}: {error}")
            continue
        duration_ms = round((time.monotonic() - started) * 1000)
        recommendation = case["recommendation"] or {}
        print(
            f"{case['case_id']}  status={case['status']}  "
            f"decision={recommendation.get('decision')}  "
            f"guardrail={recommendation.get('guardrail_applied')}  "
            f"duration={duration_ms} ms"
        )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--scenarios", type=int, nargs="+", default=[1, 2, 3],
        help="scenario numbers from DESIGN.md 11 (default: 1 2 3)",
    )
    parser.add_argument(
        "--inject-timeout", type=int, default=None,
        help="scenario whose risk agent gets injected timeouts",
    )
    parser.add_argument(
        "--fail-times", type=int, default=3,
        help="how many risk calls time out before passing through (default: 3)",
    )
    parser.add_argument(
        "--out", type=Path, default=Path("data/runs"),
        help="output folder for cases and traces (default: data/runs)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
