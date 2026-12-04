import pytest

from tests.conftest import FakeLLM
from underwriting.llm.base import LLMTimeoutError
from underwriting.llm.fault_injection import FaultInjectingLLM


# ---------- injected failures ----------
def test_fault_injecting_llm_first_call_raises_timeout():
    llm = FaultInjectingLLM(FakeLLM(["ok"]), fail_times=2)

    with pytest.raises(LLMTimeoutError):
        llm.complete("s", "u")
