"""Shared fakes and fixtures for the underwriting test suite.

- FakeLLM: implements LLMClient for fast tests, so no test calls a real model.
- recorded_sleeps: a list to pass as `sleep=recorded_sleeps.append`, so retry backoff
  is recorded instead of waited.
"""

import pytest

from underwriting.llm.base import LLMResponse


class FakeLLMExhausted(BaseException):
    """FakeLLM ran out of queued responses.

    A BaseException, so the orchestrator's `except Exception` can't turn a test with too few
    responses into a quiet escalation: the test fails loudly instead.
    """


class FakeLLM:
    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, user: str) -> LLMResponse:
        self.calls.append((system, user))
        if not self.responses:
            raise FakeLLMExhausted("FakeLLM ran out of responses")
        text = self.responses.pop(0)
        if isinstance(text, BaseException):
            raise text
        return LLMResponse(
            text=text,
            input_tokens=10,
            output_tokens=5,
            provider="fake",
            model="fake-model",
        )


@pytest.fixture
def recorded_sleeps() -> list[float]:
    """A new, empty list per test; the orchestrator's backoff waits are appended to it."""
    return []
