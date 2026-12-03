"""Shared fakes and fixtures for the underwriting test suite.

- FakeLLM: implements LLMClient for fast tests, so no test calls a real model.
"""

from underwriting.llm.base import LLMResponse


class FakeLLM:
    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, user: str) -> LLMResponse:
        self.calls.append((system, user))
        if not self.responses:
            raise AssertionError("FakeLLM ran out of responses")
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
