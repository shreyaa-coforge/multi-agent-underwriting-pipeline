"""build_llm: the only place SDK clients are built (DESIGN.md 6.2)."""

from underwriting.config import Settings
from underwriting.llm.base import LLMClient


def build_llm(settings: Settings) -> LLMClient:
    raise NotImplementedError
