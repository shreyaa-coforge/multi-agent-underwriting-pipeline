"""Vendor-neutral LLM interface and errors (DESIGN.md sections 6.1 and 6.3)."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LLMResponse:
    text: str
    input_tokens: int | None
    output_tokens: int | None
    provider: str
    model: str
    fallback_used: bool = False
    primary_error: str | None = None


class LLMClient(Protocol):
    def complete(self, system: str, user: str) -> LLMResponse: ...


class LLMTimeoutError(Exception):
    """The call took longer than the timeout."""


class LLMUnavailableError(Exception):
    """Overloaded, rate-limited, or server error."""


class LLMConfigError(Exception):
    """Bad key, endpoint, or model name."""


class InvalidLLMOutputError(Exception):
    """The agent got malformed or invalid JSON from the model."""
