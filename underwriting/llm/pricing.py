"""Per-token prices in USD, entered by hand from the official pricing pages.

Claude Opus 5.5 (Azure Foundry, billed at Anthropic's per-token rates): $4 / MTok input, $20 / MTok output
OpenAI gpt-6-luna: $0.10 / MTok input, $0.50 / MTok output
Keys must match CLAUDE_MODEL and OPENAI_MODEL in .env exactly.
"""

PRICES: dict[str, dict[str, float]] = {
    "claude-opus-5-5-fast": {"input": 4 / 1_000_000, "output": 20 / 1_000_000},
    "gpt-6-luna": {"input": 0.10 / 1_000_000, "output": 0.50 / 1_000_000},
}