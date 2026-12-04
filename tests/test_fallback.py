from tests.conftest import FakeLLM
from underwriting.llm.fallback import FallbackLLM


class _ExplodingLLM:
    def complete(self, system: str, user: str):
        raise AssertionError("fallback should not be called when the primary succeeds")


_exploding_llm = _ExplodingLLM()


# ---------- primary succeeds ----------
def test_fallback_llm_primary_success_does_not_call_fallback():
    llm = FallbackLLM(primary=FakeLLM(["from primary"]), fallback=_exploding_llm)

    response = llm.complete("s", "u")

    assert response.text == "from primary"
