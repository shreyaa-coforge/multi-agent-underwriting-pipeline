import pytest

from tests.conftest import FakeLLM
from underwriting.llm.base import LLMTimeoutError
from underwriting.llm.fault_injection import FaultInjectingLLM


def _call_ignoring_timeout(llm: FaultInjectingLLM) -> None:
    """Make one call and swallow the injected timeout, to use up one failure."""
    try:
        llm.complete("s", "u")
    except LLMTimeoutError:
        pass


# ---------- injected failures ----------
def test_fault_injecting_llm_first_call_raises_timeout():
    llm = FaultInjectingLLM(FakeLLM(["ok"]), fail_times=2)

    with pytest.raises(LLMTimeoutError):
        llm.complete("s", "u")


def test_fault_injecting_llm_passes_through_after_fail_times():
    llm = FaultInjectingLLM(FakeLLM(["ok"]), fail_times=2)
    _call_ignoring_timeout(llm)
    _call_ignoring_timeout(llm)

    response = llm.complete("s", "u")

    assert response.text == "ok"
