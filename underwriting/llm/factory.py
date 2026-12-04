"""build_llm: the only place SDK clients are built (DESIGN.md 6.2)."""

import anthropic
import openai

from underwriting.config import Settings
from underwriting.llm.anthropic_foundry import ClaudeFoundryAdapter
from underwriting.llm.base import LLMClient, LLMConfigError
from underwriting.llm.fallback import FallbackLLM
from underwriting.llm.openai_adapter import OpenAIAdapter


def build_llm(settings: Settings) -> LLMClient:
    """Pick the adapters from LLM_PROVIDER; switching vendors changes .env, not code."""
    if settings.llm_provider == "anthropic_foundry":
        # Claude through Foundry first, then OpenAI: a different vendor on purpose.
        foundry = anthropic.AnthropicFoundry(
            api_key=settings.azure_foundry_api_key,
            base_url=settings.azure_foundry_endpoint,
            max_retries=0,
            timeout=settings.llm_timeout_seconds,
        )
        return FallbackLLM(
            ClaudeFoundryAdapter(foundry, settings.claude_model),
            OpenAIAdapter(_openai_client(settings), settings.openai_model),
        )
    if settings.llm_provider == "openai":
        return OpenAIAdapter(_openai_client(settings), settings.openai_model)
    raise LLMConfigError(f"Unknown LLM_PROVIDER: {settings.llm_provider!r}")


def _openai_client(settings: Settings) -> openai.OpenAI:
    # SDK retries off so every retry happens in the orchestrator and shows in the trace.
    return openai.OpenAI(
        api_key=settings.openai_api_key,
        max_retries=0,
        timeout=settings.llm_timeout_seconds,
    )
