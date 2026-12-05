"""Shared JSON parsing for agent answers: real models sometimes wrap JSON in a code fence or
add text around it."""

import json
from typing import Any

from underwriting.llm.base import InvalidLLMOutputError

FENCE = "```"


def parse_llm_json(text: str) -> Any:
    """Parse an LLM answer as JSON, tolerating a code fence or text around one JSON object.

    Raises InvalidLLMOutputError when no JSON can be read.
    """
    cleaned = _strip_code_fence(text.strip())
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as error:
        first_error = error
    # Text before or after the object: try the span from the first "{" to the last "}".
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            pass
    raise InvalidLLMOutputError(f"Answer is not valid JSON: {first_error}") from first_error


def _strip_code_fence(text: str) -> str:
    """Remove a leading ``` line (with or without a language) and a trailing ``` line."""
    if not text.startswith(FENCE):
        return text
    lines = text.splitlines()[1:]
    if lines and lines[-1].strip() == FENCE:
        lines = lines[:-1]
    return "\n".join(lines)
