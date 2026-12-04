"""OpenAI: the only file that talks to the OpenAI SDK (DESIGN.md 6)."""

from typing import Any

import openai

from underwriting.llm.base import (
    LLMConfigError,
    LLMResponse,
    LLMTimeoutError,
    LLMUnavailableError,
)

PROVIDER = "openai"

# Bad key, endpoint, model name, or request: retrying can't fix these (DESIGN.md 6.3).
_CONFIG_ERRORS = (
    openai.AuthenticationError,
    openai.PermissionDeniedError,
    openai.NotFoundError,
    openai.BadRequestError,
)
# Overloaded, rate-limited, server error, or network failure: worth a retry or the fallback.
_UNAVAILABLE_ERRORS = (
    openai.RateLimitError,
    openai.InternalServerError,
    openai.APIConnectionError,
)


class OpenAIAdapter:
    """Wraps an OpenAI SDK client built elsewhere (the factory); never builds one itself."""

    def __init__(self, client: Any, model: str) -> None:
        self.client = client
        self.model = model

    def complete(self, system: str, user: str) -> LLMResponse:
        # The Responses API takes the system prompt as instructions (DESIGN.md 6.2).
        try:
            response = self.client.responses.create(
                model=self.model, instructions=system, input=user
            )
        # Order matters: APITimeoutError is an APIConnectionError, and the config errors are
        # APIStatusErrors, so the specific cases come first (DESIGN.md 6.3).
        except openai.APITimeoutError as error:
            raise LLMTimeoutError(str(error)) from error
        except _CONFIG_ERRORS as error:
            raise LLMConfigError(str(error)) from error
        except _UNAVAILABLE_ERRORS as error:
            raise LLMUnavailableError(str(error)) from error
        except openai.APIStatusError as error:
            if error.status_code == 429 or error.status_code >= 500:
                raise LLMUnavailableError(str(error)) from error
            raise
        # Tokens come from the vendor's usage data; None (not 0) when it is missing (DESIGN.md 9).
        usage = getattr(response, "usage", None)
        return LLMResponse(
            text=response.output_text,
            input_tokens=getattr(usage, "input_tokens", None),
            output_tokens=getattr(usage, "output_tokens", None),
            provider=PROVIDER,
            model=self.model,
        )
