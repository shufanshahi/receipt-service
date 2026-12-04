from types import SimpleNamespace

import pytest

from app import thanks


def fake_client(monkeypatch, text="", stop_reason="end_turn", error=None, seen=None):
    def create(**kwargs):
        if seen is not None:
            seen.update(kwargs)
        if error:
            raise error
        return SimpleNamespace(stop_reason=stop_reason, content=[SimpleNamespace(type="text", text=text)])

    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(thanks.anthropic, "Anthropic", lambda **kwargs: client)


def test_no_key_uses_the_fallback():
    assert thanks.thank_you_note("Rahim Uddin", ["Books"]) == thanks.FALLBACK


def test_model_sentence_is_used_and_only_first_name_is_sent(monkeypatch):
    seen = {}
    fake_client(monkeypatch, text="Thank you, Rahim, for supporting books.\n", seen=seen)
    assert thanks.thank_you_note("Rahim Uddin", ["Books"]) == "Thank you, Rahim, for supporting books."
    assert "Uddin" not in seen["messages"][0]["content"]


@pytest.mark.parametrize("kwargs", [
    {"error": TimeoutError()},
    {"stop_reason": "refusal"},
    {"text": ""},
    {"text": "Thank you for the 5000 taka."},
    {"text": "x" * 300},
])
def test_any_bad_result_uses_the_fallback(monkeypatch, kwargs):
    fake_client(monkeypatch, **kwargs)
    assert thanks.thank_you_note("Rahim", ["Books"]) == thanks.FALLBACK
