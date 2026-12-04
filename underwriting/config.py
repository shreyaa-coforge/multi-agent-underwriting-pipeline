"""Settings from .env (DESIGN.md 6.4). .env is never committed; .env.example lists the names."""

from collections.abc import Mapping
from dataclasses import dataclass, field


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


def load_settings(env: Mapping[str, str]) -> Settings:
    raise NotImplementedError
