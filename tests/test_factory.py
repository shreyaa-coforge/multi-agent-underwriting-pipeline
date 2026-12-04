from dataclasses import replace

import pytest

from underwriting.config import Settings, load_settings
from underwriting.llm.factory import build_llm
from underwriting.llm.fallback import FallbackLLM
from underwriting.llm.openai_adapter import OpenAIAdapter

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
OPENAI_SETTINGS = replace(FOUNDRY_SETTINGS, llm_provider="openai")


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


def test_build_llm_openai_provider_builds_openai_adapter():
    # openai builds one OpenAIAdapter on its own: the vendor-swap demo (DESIGN.md 6.2).
    llm = build_llm(OPENAI_SETTINGS)

    assert isinstance(llm, OpenAIAdapter)


def test_build_llm_turns_off_sdk_retries():
    # Every retry happens in the orchestrator, so it shows in the trace (DESIGN.md 6.2).
    llm = build_llm(FOUNDRY_SETTINGS)

    assert llm.primary.client.max_retries == 0


# ---------- real models (slow, paid) ----------
# load_settings() reads .env, so the skip checks happen inside the test, after it has loaded.
@pytest.mark.slow
@pytest.mark.eval
def test_real_claude_adapter_answers():
    settings = load_settings()
    if not settings.azure_foundry_api_key:
        pytest.skip("AZURE_FOUNDRY_API_KEY is not set")
    llm = build_llm(replace(settings, llm_provider="anthropic_foundry")).primary

    response = llm.complete("Reply with JSON only.", '{"ping": true}')

    assert response.text


@pytest.mark.slow
@pytest.mark.eval
def test_real_openai_adapter_answers():
    settings = load_settings()
    if not settings.openai_api_key:
        pytest.skip("OPENAI_API_KEY is not set")
    llm = build_llm(replace(settings, llm_provider="openai"))

    response = llm.complete("Reply with JSON only.", '{"ping": true}')

    assert response.text
