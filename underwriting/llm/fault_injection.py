"""FaultInjectingLLM: fails the first calls with a timeout, for the Part 5 demo (DESIGN.md 7.4)."""

from underwriting.llm.base import LLMClient, LLMResponse


class FaultInjectingLLM:
    def __init__(self, llm: LLMClient, fail_times: int) -> None:
        self.llm = llm
        self.fail_times = fail_times

    def complete(self, system: str, user: str) -> LLMResponse:
        raise NotImplementedError
