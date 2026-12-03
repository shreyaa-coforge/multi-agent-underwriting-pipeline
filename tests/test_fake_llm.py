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


def test_fake_llm_records_system_and_user_of_each_call():
    fake = FakeLLM(["ok"])

    fake.complete("sys", "usr")

    assert fake.calls == [("sys", "usr")]


def test_fake_llm_with_empty_queue_raises_assertion_error():
    # A test that queues too few responses should fail loudly, not with an IndexError.
    with pytest.raises(AssertionError):
        FakeLLM([]).complete("system", "user")
