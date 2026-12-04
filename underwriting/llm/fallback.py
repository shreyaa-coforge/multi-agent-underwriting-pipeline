"""FallbackLLM: tries the primary, then the fallback once (DESIGN.md 6.2, 6.3)."""

from dataclasses import replace

from underwriting.llm.base import (
    LLMClient,
    LLMResponse,
    LLMTimeoutError,
    LLMUnavailableError,
)

# Only these fall back; LLMConfigError and anything else propagate (DESIGN.md 6.3).
FALLBACK_ERRORS = (LLMTimeoutError, LLMUnavailableError)


class FallbackLLM:
    def __init__(self, primary: LLMClient, fallback: LLMClient) -> None:
        self.primary = primary
        self.fallback = fallback

    def complete(self, system: str, user: str) -> LLMResponse:
        try:
            return self.primary.complete(system, user)
        except FALLBACK_ERRORS as error:
            # One fallback call; if it fails too, its error propagates.
            response = self.fallback.complete(system, user)
            # The trace records that the fallback answered and why (DESIGN.md 9).
            return replace(response, fallback_used=True, primary_error=type(error).__name__)
