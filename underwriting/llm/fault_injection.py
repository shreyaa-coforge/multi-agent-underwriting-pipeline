"""FaultInjectingLLM: fails the first calls with a timeout, for the Part 5 demo (DESIGN.md 7.4)."""

from underwriting.llm.base import LLMClient, LLMResponse, LLMTimeoutError


class FaultInjectingLLM:
    """Raises LLMTimeoutError for the first fail_times calls, then passes calls to inner."""

    def __init__(self, inner: LLMClient, fail_times: int) -> None:
        self.inner = inner
        self.fail_times = fail_times
        self.calls = 0

    def complete(self, system: str, user: str) -> LLMResponse:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise LLMTimeoutError("injected timeout")
        return self.inner.complete(system, user)
