from types import SimpleNamespace

from underwriting.llm.anthropic_foundry import ClaudeFoundryAdapter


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
