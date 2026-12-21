"""The non-LLM baseline must prove configuration AND outbound isolation."""
import json
from unittest.mock import patch
import pytest
from src.tutor import llm_config, llm_caller, llm_diagnoser, llm_phraser, meta_renderer, classroom_teacher
from src.tutor.diagnosis import diagnose
from src.tutor.n08_loader import load_n08_library
from src.tutor.schemas import ErrorType


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.delenv("MATRICMATH_LLM_OFF", raising=False)
    monkeypatch.setenv("MATRICMATH_LLM_FREE_URL", "https://free.example/v1/chat/completions")
    monkeypatch.setenv("MATRICMATH_LLM_FREE_KEY", "test-standard")
    monkeypatch.setenv("MATRICMATH_LLM_FREE_MODEL", "standard-model")
    monkeypatch.setenv("MATRICMATH_LLM_PREMIUM_URL", "https://paid.example/v1/chat/completions")
    monkeypatch.setenv("MATRICMATH_LLM_PREMIUM_KEY", "test-premium")
    monkeypatch.setenv("MATRICMATH_LLM_PREMIUM_MODEL", "premium-model")
    monkeypatch.setenv("USE_LLM_FALLBACK", "true")
    with llm_config.input_scope("synthetic"):
        yield


def test_tiers_are_isolated_and_scope_restores(configured):
    assert llm_config.is_enabled()
    assert llm_config.get_key() == "test-standard"
    with llm_config.provider_scope("premium"):
        assert llm_config.is_enabled()
        assert llm_config.get_key() == "test-premium"
        assert llm_config.get_model() == "premium-model"
    assert llm_config.get_key() == "test-standard"
    with pytest.raises(ValueError):
        with llm_config.provider_scope("learner_supplied_unknown"):
            pass


def test_missing_premium_does_not_charge_or_send_to_standard(configured, monkeypatch):
    monkeypatch.delenv("MATRICMATH_LLM_PREMIUM_URL")
    with llm_config.provider_scope("premium"):
        assert not llm_config.is_enabled()
        assert llm_caller.converse_turn([], "system")["error"] == "llm_disabled"


def test_hard_off_blocks_all_outbound_paths_and_cache(configured, monkeypatch):
    monkeypatch.setenv("MATRICMATH_LLM_OFF", "1")
    with patch("urllib.request.urlopen", side_effect=AssertionError("network prohibited")) as network, \
         patch.object(llm_diagnoser, "diagnose_unknown", wraps=llm_diagnoser.diagnose_unknown) as fallback:
        for tier in ("free", "premium"):
            with llm_config.provider_scope(tier):
                fallback.reset_mock()
                assert llm_config.is_forced_off() and not llm_config.is_enabled()
                assert diagnose("future.math", "nonsense", "42").error_type == ErrorType.UNKNOWN
                fallback.assert_not_called()
                assert llm_phraser.phrase_response({}) is None
                assert llm_caller.converse_turn([], "system")["error"] == "llm_disabled"
                assert classroom_teacher.teach_turn([{"role": "user", "content": "help"}])["error"] == "llm_disabled"
                assert llm_diagnoser.diagnose_unknown("future.math", "x=2", "3") is None
                key = (meta_renderer._cache_key("frustrated", "this is hard"),
                       llm_config.current_tier(), llm_config.get_url(), llm_config.get_model())
                meta_renderer._CACHE[key] = "This cached LLM answer must not appear."
                assert meta_renderer.render_meta_response("frustrated", "this is hard") != meta_renderer._CACHE[key]
                meta_renderer._CACHE.pop(key, None)
        network.assert_not_called()


@pytest.mark.parametrize("case", ["unknown_id", "fabricated_quote", "invalid_json", "valid"])
def test_llm_suggestion_validated_but_never_authoritative(configured, case):
    mid = next(iter(load_n08_library().by_misconception))
    text = "x=2"
    content = json.dumps({"misconception_id": mid if case != "unknown_id" else "M_MADE_UP",
                          "evidence": text if case != "fabricated_quote" else "imagined evidence"})
    if case == "invalid_json":
        content = "not json"
    with patch.object(llm_diagnoser, "_post", return_value={"choices":[{"message":{"content":content}}]}):
        suggestion = llm_diagnoser.diagnose_unknown("future.math", text, "42")
    assert (suggestion is not None) == (case == "valid")
    if suggestion:
        with patch.object(llm_diagnoser, "diagnose_unknown", return_value=suggestion):
            result = diagnose("future.math", text, "42")
        assert result.misconception_id is None
        assert result.error_type == ErrorType.UNKNOWN
        assert result.rule_id == "D_LLM_UNVERIFIED"


def test_invalid_provider_url_fails_closed(configured, monkeypatch):
    for url in ("http://remote.example/v1", "https://user:pass@example.com", "https://[invalid"):
        monkeypatch.setenv("MATRICMATH_LLM_FREE_URL", url)
        assert not llm_config.is_enabled()


def test_deepseek_standard_provider_options_do_not_leak_to_openai(configured, monkeypatch):
    monkeypatch.setenv("MATRICMATH_LLM_FREE_URL", "https://api.deepseek.com/chat/completions")
    monkeypatch.setenv("MATRICMATH_LLM_FREE_MODEL", "deepseek-flash")
    monkeypatch.setenv("MATRICMATH_LLM_PREMIUM_URL", "https://api.openai.com/v1/chat/completions")
    payload = {"model": llm_config.get_model(), "max_tokens": 80}
    assert llm_config.prepare_payload(payload)["thinking"] == {"type":"disabled"}
    assert "thinking" not in payload
    with llm_config.provider_scope("premium"):
        assert "thinking" not in llm_config.prepare_payload(payload)
