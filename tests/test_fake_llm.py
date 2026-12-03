from tests.conftest import FakeLLM


# ---------- FakeLLM ----------
def test_fake_llm_returns_queued_text_as_response_text():
    assert FakeLLM(["hello"]).complete("system", "user").text == "hello"
