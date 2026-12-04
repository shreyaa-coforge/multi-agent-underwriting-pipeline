"""OpenAI: the only file that talks to the OpenAI SDK (DESIGN.md 6)."""

from typing import Any

from underwriting.llm.base import LLMResponse

PROVIDER = "openai"


class OpenAIAdapter:
    """Wraps an OpenAI SDK client built elsewhere (the factory); never builds one itself."""

    def __init__(self, client: Any, model: str) -> None:
        self.client = client
        self.model = model

    def complete(self, system: str, user: str) -> LLMResponse:
        # The Responses API takes the system prompt as instructions (DESIGN.md 6.2).
        response = self.client.responses.create(
            model=self.model, instructions=system, input=user
        )
        # Tokens come from the vendor's usage data; None (not 0) when it is missing (DESIGN.md 9).
        usage = getattr(response, "usage", None)
        return LLMResponse(
            text=response.output_text,
            input_tokens=getattr(usage, "input_tokens", None),
            output_tokens=getattr(usage, "output_tokens", None),
            provider=PROVIDER,
            model=self.model,
        )
