import pytest

from app.core import llm, summary


def test_build_facts_contains_score_and_events(events):
    facts = summary.build_facts(events)
    assert "Time Casa 2 x 1 Time Fora" in facts
    assert "Caio" in facts and "assistência de Bia" in facts
    assert "Cartão vermelho" in facts


def test_summarize_and_narrate_use_llm(events, monkeypatch):
    calls = []

    def fake_generate(system, user, **kw):
        calls.append(user)
        return "texto gerado"

    monkeypatch.setattr(llm, "generate", fake_generate)
    out = summary.summarize_match(events)
    assert out["summary"] == "texto gerado" and out["score"]["home_score"] == 2
    assert "FATOS" in calls[0]
    assert summary.narrate_match(events, "humoristico") == "texto gerado"
    assert "HUMORÍSTICO" in calls[1]


def test_invalid_style(events):
    with pytest.raises(ValueError):
        summary.narrate_match(events, "inexistente")


def test_generate_without_key_raises(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(llm.LLMUnavailableError):
        llm.generate("s", "u")


def test_pick_model_prefers_wanted_then_preferred():
    assert llm.pick_model(["a", "b"], "b") == "b"
    assert llm.pick_model(["openai/gpt-oss-120b", "x"], "llama-3.3-70b-versatile") == "openai/gpt-oss-120b"
    assert llm.pick_model(["x", "y"], "z") == "x"
    assert llm.pick_model([], "z") is None


def test_get_model_name_falls_back_when_wanted_missing(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setenv("GROQ_MODEL", "modelo-inexistente")
    monkeypatch.setattr(llm, "_resolved", {})
    monkeypatch.setattr(llm, "list_available_models", lambda: ["openai/gpt-oss-20b", "outro"])
    assert llm.get_model_name() == "openai/gpt-oss-20b"
