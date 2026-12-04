"""FallbackLLM: tries the primary, then the fallback once (DESIGN.md 6.2, 6.3)."""

from underwriting.llm.base import LLMClient, LLMResponse


class FallbackLLM:
    def __init__(self, primary: LLMClient, fallback: LLMClient) -> None:
        self.primary = primary
        self.fallback = fallback

    def complete(self, system: str, user: str) -> LLMResponse:
        raise NotImplementedError
