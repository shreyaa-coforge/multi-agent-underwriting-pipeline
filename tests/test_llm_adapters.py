from types import SimpleNamespace

from underwriting.llm.anthropic_foundry import ClaudeFoundryAdapter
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
