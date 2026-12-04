"""Claude through Azure AI Foundry: the only file that talks to the Anthropic SDK (DESIGN.md 6)."""

from typing import Any

import anthropic

from underwriting.llm.base import (
    LLMConfigError,
    LLMResponse,
    LLMTimeoutError,
    LLMUnavailableError,
)

PROVIDER = "anthropic_foundry"

# Bad key, endpoint, model name, or request: retrying can't fix these (DESIGN.md 6.3).
_CONFIG_ERRORS = (
    anthropic.AuthenticationError,
    anthropic.PermissionDeniedError,
    anthropic.NotFoundError,
    anthropic.BadRequestError,
)
# Overloaded, rate-limited, server error, or network failure: worth a retry or the fallback.
_UNAVAILABLE_ERRORS = (
    anthropic.RateLimitError,
    anthropic.InternalServerError,
    anthropic.APIConnectionError,
)


class ClaudeFoundryAdapter:
    """Wraps an Anthropic SDK client built elsewhere (the factory); never builds one itself."""

    def __init__(self, client: Any, model: str, max_tokens: int = 1024) -> None:
        self.client = client
        self.model = model
        self.max_tokens = max_tokens

    def complete(self, system: str, user: str) -> LLMResponse:
        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
        # Order matters: APITimeoutError is an APIConnectionError, and the config errors are
        # APIStatusErrors, so the specific cases come first (DESIGN.md 6.3).
        except anthropic.APITimeoutError as error:
            raise LLMTimeoutError(str(error)) from error
        except _CONFIG_ERRORS as error:
            raise LLMConfigError(str(error)) from error
        except _UNAVAILABLE_ERRORS as error:
            raise LLMUnavailableError(str(error)) from error
        except anthropic.APIStatusError as error:
            if error.status_code == 429 or error.status_code >= 500:
                raise LLMUnavailableError(str(error)) from error
            raise
        text = "".join(block.text for block in response.content if block.type == "text")
        # Tokens come from the vendor's usage data; None (not 0) when it is missing (DESIGN.md 9).
        usage = getattr(response, "usage", None)
        return LLMResponse(
            text=text,
            input_tokens=getattr(usage, "input_tokens", None),
            output_tokens=getattr(usage, "output_tokens", None),
            provider=PROVIDER,
            model=self.model,
        )
