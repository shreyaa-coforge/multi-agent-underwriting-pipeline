from underwriting.config import Settings, load_settings
from underwriting.llm.factory import build_llm
from underwriting.llm.fallback import FallbackLLM

# Dummy values only: building SDK clients makes no network call.
FOUNDRY_SETTINGS = Settings(
    llm_provider="anthropic_foundry",
    azure_foundry_endpoint="https://example.invalid/anthropic",
    azure_foundry_api_key="dummy-foundry-key",
    claude_model="claude-test",
    openai_api_key="dummy-openai-key",
    openai_model="gpt-test",
    llm_timeout_seconds=30.0,
)


# ---------- settings ----------
def test_load_settings_timeout_defaults_to_30():
    # LLM_TIMEOUT_SECONDS defaults to 30 when it is not set (DESIGN.md 6.4).
    settings = load_settings(env={"LLM_PROVIDER": "anthropic_foundry"})

    assert settings.llm_timeout_seconds == 30


# ---------- build_llm ----------
def test_build_llm_default_provider_builds_fallback_llm():
    # anthropic_foundry builds FallbackLLM(Claude adapter, OpenAI adapter) (DESIGN.md 6.2).
    llm = build_llm(FOUNDRY_SETTINGS)

    assert isinstance(llm, FallbackLLM)
