import pytest

from tests.conftest import FakeLLM
from underwriting.llm.base import LLMConfigError, LLMTimeoutError, LLMUnavailableError
from underwriting.llm.fallback import FallbackLLM


class _ExplodingLLM:
    def complete(self, system: str, user: str):
        raise AssertionError("fallback should not be called when the primary succeeds")


_exploding_llm = _ExplodingLLM()


# ---------- primary succeeds ----------
def test_fallback_llm_primary_success_does_not_call_fallback():
    llm = FallbackLLM(primary=FakeLLM(["from primary"]), fallback=_exploding_llm)

    response = llm.complete("s", "u")

    assert response.text == "from primary"


# ---------- primary fails ----------
def test_fallback_llm_primary_timeout_returns_fallback_answer():
    llm = FallbackLLM(
        primary=FakeLLM([LLMTimeoutError()]), fallback=FakeLLM(["from fallback"])
    )

    response = llm.complete("s", "u")

    assert response.text == "from fallback"


def test_fallback_llm_records_fallback_used_and_primary_error():
    # The trace shows that the fallback answered and why (DESIGN.md 6.1, 9).
    llm = FallbackLLM(
        primary=FakeLLM([LLMTimeoutError()]), fallback=FakeLLM(["from fallback"])
    )

    response = llm.complete("s", "u")

    assert (response.fallback_used, response.primary_error) == (True, "LLMTimeoutError")


# ---------- errors that do not fall back ----------
def test_fallback_llm_config_error_is_not_caught():
    # A bad key or model name is not fixed by another vendor (DESIGN.md 6.3).
    llm = FallbackLLM(primary=FakeLLM([LLMConfigError("bad key")]), fallback=_exploding_llm)

    with pytest.raises(LLMConfigError):
        llm.complete("s", "u")


def test_fallback_llm_both_fail_raises_fallback_error():
    # The fallback is tried once; its error is the one the orchestrator sees (DESIGN.md 6.2).
    llm = FallbackLLM(
        primary=FakeLLM([LLMTimeoutError()]), fallback=FakeLLM([LLMUnavailableError()])
    )

    with pytest.raises(LLMUnavailableError):
        llm.complete("s", "u")
