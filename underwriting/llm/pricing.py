"""Model prices for trace cost_usd (DESIGN.md 6.2, 9, 10). Scripts pass Tracer(prices=PRICES)."""

# Maps a model or deployment name, as it appears in LLMResponse.model, to its price in
# USD per token: {"input": ..., "output": ...}. A price page quoting USD per million tokens
# is divided by 1_000_000.
#
# Left empty on purpose: the owner fills it in from the official Anthropic / Azure AI Foundry
# and OpenAI price pages. Until then, cost_usd in the trace is null (unknown), never a guess.
PRICES: dict[str, dict[str, float]] = {}
