"""Reading model replies. No network: these test the parsing and the provider switch."""
import pytest

from statute import llm


def test_json_is_found_inside_code_fences_and_prose():
    text = ('Here you go:\n```json\n{"verdict": "not_covered", '
            '"answer": "No section covers it.", "citations": [], "caveats": []}\n```')
    assert llm.check_shape(llm.extract_json(text))["answer"] == "No section covers it."


def test_verdict_spelling_variants_are_normalised():
    data = llm.check_shape({"verdict": "Probably no", "answer": "x", "citations": []})
    assert data["verdict"] == "probably_not"


def test_reply_without_json_is_rejected():
    with pytest.raises(ValueError):
        llm.extract_json("I think you need a license.")


def test_reply_with_wrong_shape_is_rejected():
    with pytest.raises(ValueError):
        llm.check_shape({"verdict": "maybe", "answer": "x", "citations": []})
    with pytest.raises(ValueError):
        llm.check_shape({"verdict": "yes", "answer": "x", "citations": [{"section": "12-1-102"}]})


def test_missing_lists_default_to_empty():
    data = llm.check_shape({"verdict": "yes", "answer": "x", "citations": []})
    assert data["caveats"] == [] and data["conditions"] == []


def test_missing_key_gives_a_clear_error(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        llm.get_llm("gemini")("system", "user")


def test_provider_and_model_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("STATUTE_PROVIDER", "groq")
    monkeypatch.setenv("STATUTE_MODEL", "some-model")
    assert llm.provider_name() == "groq"
    assert llm.model_name("groq") == "some-model"


def test_openrouter_needs_its_own_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("STATUTE_MODEL", raising=False)
    assert llm.model_name("openrouter") == "openrouter/free"
    with pytest.raises(RuntimeError, match="OPENROUTER_API_KEY"):
        llm.get_llm("openrouter")("system", "user")


def test_unknown_provider_is_rejected():
    with pytest.raises(ValueError):
        llm.get_llm("nope")
