import pytest

from tests.conftest import FakeLLM
from underwriting.llm.base import LLMTimeoutError


# ---------- FakeLLM ----------
def test_fake_llm_returns_queued_text_as_response_text():
    assert FakeLLM(["hello"]).complete("system", "user").text == "hello"


def test_fake_llm_raises_queued_exception():
    # Sanity check of the fake: this is the failure the orchestrator's retry must handle.
    with pytest.raises(LLMTimeoutError):
        FakeLLM([LLMTimeoutError()]).complete("system", "user")
