from underwriting.config import load_settings


# ---------- settings ----------
def test_load_settings_timeout_defaults_to_30():
    # LLM_TIMEOUT_SECONDS defaults to 30 when it is not set (DESIGN.md 6.4).
    settings = load_settings(env={"LLM_PROVIDER": "anthropic_foundry"})

    assert settings.llm_timeout_seconds == 30
