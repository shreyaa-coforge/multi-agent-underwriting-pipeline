"""Shared fakes and fixtures for the underwriting test suite.

- FakeLLM: implements LLMClient for fast tests, so no test calls a real model.
"""

from underwriting.llm.base import LLMResponse


class FakeLLM:
    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)

    def complete(self, system: str, user: str) -> LLMResponse:
        raise NotImplementedError
