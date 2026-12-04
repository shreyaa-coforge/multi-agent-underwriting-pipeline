"""Claude through Azure AI Foundry: the only file that talks to the Anthropic SDK (DESIGN.md 6)."""

from typing import Any

from underwriting.llm.base import LLMResponse

PROVIDER = "anthropic_foundry"


class ClaudeFoundryAdapter:
    """Wraps an Anthropic SDK client built elsewhere (the factory); never builds one itself."""

    def __init__(self, client: Any, model: str, max_tokens: int = 1024) -> None:
        self.client = client
        self.model = model
        self.max_tokens = max_tokens

    def complete(self, system: str, user: str) -> LLMResponse:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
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
