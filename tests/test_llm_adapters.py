from types import SimpleNamespace

import anthropic
import httpx2
import openai
import pytest

from underwriting.llm.anthropic_foundry import ClaudeFoundryAdapter
from underwriting.llm.base import LLMConfigError, LLMTimeoutError, LLMUnavailableError
from underwriting.llm.openai_adapter import OpenAIAdapter


class _FakeAnthropicClient:
    """Stands in for the Anthropic SDK client: records each messages.create call."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text="hello")],
            usage=SimpleNamespace(input_tokens=12, output_tokens=3),
        )


class _FakeOpenAIClient:
    """Stands in for the OpenAI SDK client: records each responses.create call."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.responses = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            output_text="hello",
            usage=SimpleNamespace(input_tokens=20, output_tokens=4),
        )



class _RaisingClient:
    """Stands in for either SDK client: its create call raises the given SDK exception."""

    def __init__(self, error: Exception) -> None:
        self.error = error
        self.messages = SimpleNamespace(create=self._create)  # Anthropic
        self.responses = SimpleNamespace(create=self._create)  # OpenAI

    def _create(self, **kwargs):
        raise self.error


# Real SDK exceptions. Both SDKs are built on httpx2 (installed with them; no new dependency),
# so their errors take an httpx2 request and response.
REQUEST = httpx2.Request("POST", "https://example.test")


def _status_error(error_class, status: int):
    return error_class("sdk error", response=httpx2.Response(status, request=REQUEST), body=None)


def _sdk_error_cases(sdk):
    """(SDK exception, expected LLM error) pairs from DESIGN.md 6.3, for one SDK module."""
    return [
        (sdk.APITimeoutError(request=REQUEST), LLMTimeoutError),
        (_status_error(sdk.RateLimitError, 429), LLMUnavailableError),
        (_status_error(sdk.InternalServerError, 500), LLMUnavailableError),
        (_status_error(sdk.AuthenticationError, 401), LLMConfigError),
        (_status_error(sdk.NotFoundError, 404), LLMConfigError),
    ]


ERROR_CASE_IDS = ["timeout", "rate_limit_429", "server_error_500", "auth_401", "not_found_404"]
CLAUDE_ERROR_CASES = _sdk_error_cases(anthropic)
OPENAI_ERROR_CASES = _sdk_error_cases(openai)


# ---------- Claude adapter ----------
def test_claude_adapter_returns_text_from_messages_response():
    adapter = ClaudeFoundryAdapter(_FakeAnthropicClient(), model="opus-test")

    response = adapter.complete("sys", "usr")

    assert response.text == "hello"


def test_claude_adapter_records_input_tokens_from_usage():
    # The fake's usage reports 12 input tokens.
    adapter = ClaudeFoundryAdapter(_FakeAnthropicClient(), model="opus-test")

    response = adapter.complete("sys", "usr")

    assert response.input_tokens == 12


def test_claude_adapter_sends_system_prompt_as_system_parameter():
    # Claude takes the system prompt in its own parameter, not as a message (DESIGN.md 6.1).
    client = _FakeAnthropicClient()
    adapter = ClaudeFoundryAdapter(client, model="opus-test")

    adapter.complete("be careful", "hi")

    assert client.calls[0]["system"] == "be careful"



@pytest.mark.parametrize(("sdk_error", "expected"), CLAUDE_ERROR_CASES, ids=ERROR_CASE_IDS)
def test_claude_adapter_maps_sdk_errors(sdk_error, expected):
    adapter = ClaudeFoundryAdapter(_RaisingClient(sdk_error), model="opus-test")

    with pytest.raises(expected):
        adapter.complete("sys", "usr")


# ---------- OpenAI adapter ----------
def test_openai_adapter_returns_output_text():
    adapter = OpenAIAdapter(_FakeOpenAIClient(), model="gpt-test")

    response = adapter.complete("sys", "usr")

    assert response.text == "hello"


def test_openai_adapter_sends_system_prompt_as_instructions():
    # The Responses API takes the system prompt as instructions (DESIGN.md 6.2).
    client = _FakeOpenAIClient()
    adapter = OpenAIAdapter(client, model="gpt-test")

    adapter.complete("be careful", "hi")

    assert client.calls[0]["instructions"] == "be careful"



@pytest.mark.parametrize(("sdk_error", "expected"), OPENAI_ERROR_CASES, ids=ERROR_CASE_IDS)
def test_openai_adapter_maps_sdk_errors(sdk_error, expected):
    adapter = OpenAIAdapter(_RaisingClient(sdk_error), model="gpt-test")

    with pytest.raises(expected):
        adapter.complete("sys", "usr")
