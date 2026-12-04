"""OpenAI: the only file that talks to the OpenAI SDK (DESIGN.md 6)."""

from typing import Any

from underwriting.llm.base import LLMResponse


class OpenAIAdapter:
    def __init__(self, client: Any, model: str) -> None:
        self.client = client
        self.model = model

    def complete(self, system: str, user: str) -> LLMResponse:
        raise NotImplementedError
