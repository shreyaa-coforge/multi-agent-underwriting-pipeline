"""Settings from .env (DESIGN.md 6.4). .env is never committed; .env.example lists the names."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from dotenv import load_dotenv

DEFAULT_PROVIDER = "anthropic_foundry"
DEFAULT_TIMEOUT_SECONDS = 30.0


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    azure_foundry_endpoint: str | None
    # repr=False keeps the keys out of logs, tracebacks and printed settings.
    azure_foundry_api_key: str | None = field(repr=False)
    claude_model: str | None
    openai_api_key: str | None = field(repr=False)
    openai_model: str | None
    llm_timeout_seconds: float


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Read the DESIGN.md 6.4 variables from env, or from .env and the environment if None."""
    if env is None:
        load_dotenv()
        env = os.environ

    def read(name: str) -> str | None:
        # An empty value, as in a copied .env.example, counts as not set.
        return env.get(name) or None

    timeout = read("LLM_TIMEOUT_SECONDS")
    return Settings(
        llm_provider=read("LLM_PROVIDER") or DEFAULT_PROVIDER,
        azure_foundry_endpoint=read("AZURE_FOUNDRY_ENDPOINT"),
        azure_foundry_api_key=read("AZURE_FOUNDRY_API_KEY"),
        claude_model=read("CLAUDE_MODEL"),
        openai_api_key=read("OPENAI_API_KEY"),
        openai_model=read("OPENAI_MODEL"),
        llm_timeout_seconds=float(timeout) if timeout else DEFAULT_TIMEOUT_SECONDS,
    )
