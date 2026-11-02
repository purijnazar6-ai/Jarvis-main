"""Tests for the Jarvis assistant."""

import io
import json
import sys
from pathlib import Path
from unittest.mock import patch

# Make the repository root importable when pytest is launched outside it.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jarvis.assistant import (  # pylint: disable=import-error,wrong-import-position  # type: ignore[import-not-found]
    Session,
    handle,
)
from jarvis.assistant.speech import (  # pylint: disable=import-error,wrong-import-position  # type: ignore[import-not-found]
    SPEECH_LOCALES,
    Speaker,
    strip_wake_word,
)
from jarvis.i18n import (  # pylint: disable=import-error,wrong-import-position  # type: ignore[import-not-found]
    LANGUAGE_NAMES,
    SUPPORTED,
    format_date,
    language_choices,
    set_lang,
)


def make(user):
    return Session(user, Speaker(enabled=False))


def test_calculator(user):
    s = make(user)
    assert handle("what is 12 times 7", s) == "84"
    assert handle("what is 2 to the power of 10", s) == "1024"
    assert handle("скільки буде 6 плюс 4", s) == "10"
    assert "could not" in handle("calculate 1 / 0", s)


def test_calculator_never_evaluates_code(user):
    out = handle("what is __import__('os').system('echo PWNED_TOKEN')", make(user))
    assert "ANTHROPIC_API_KEY" in out  # fell through to the AI fallback, nothing executed


def test_time_date_who(user):
    s = make(user)
    assert ":" in handle("what time is it", s)
    assert "Anna Maria" in handle("who am i", s)
    set_lang("uk")
    assert "Anna Maria" in handle("хто я", s)


def test_notes_are_per_user(user):
    s = make(user)
    handle("note buy milk", s)
    assert "buy milk" in handle("read notes", s)
    handle("clear notes", s)
    assert handle("read notes", s) == "You have no notes."


def test_timer_can_be_cancelled(user):
    s = make(user)
    assert "Timer set" in handle("timer for 5 minutes", s)
    assert len(s.timers) == 1
    s.close()
    assert not s.timers


def test_unknown_command_without_key(user):
    assert "ANTHROPIC_API_KEY" in handle("tell me a joke", make(user))


def test_ai_fallback_sends_only_name_and_conversation(user, monkeypatch):
    session = make(user)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-real-secret")
    response = io.BytesIO(json.dumps({
        "content": [{"type": "text", "text": "Hello from Jarvis."}],
    }).encode())

    with patch("jarvis.assistant.ai.urllib.request.urlopen", return_value=response) as urlopen:
        assert handle("tell me a joke", session) == "Hello from Jarvis."

    request = urlopen.call_args.args[0]
    payload = json.loads(request.data)
    assert request.full_url == "https://api.anthropic.com/v1/messages"
    assert request.get_header("X-api-key") == "test-key-not-a-real-secret"
    assert payload["messages"] == [{"role": "user", "content": "tell me a joke"}]
    assert user.name in payload["system"]
    assert user.location not in json.dumps(payload)
    assert user.ip not in json.dumps(payload)
    assert "password" not in json.dumps(payload).lower()
    assert session.history == [
        {"role": "user", "content": "tell me a joke"},
        {"role": "assistant", "content": "Hello from Jarvis."},
    ]


def test_ai_fallback_rejects_malformed_response_and_resets_history(user, monkeypatch):
    session = make(user)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-real-secret")
    response = io.BytesIO(json.dumps({"content": []}).encode())

    with patch("jarvis.assistant.ai.urllib.request.urlopen", return_value=response):
        assert "AI service is unavailable" in handle("tell me a joke", session)

    assert session.history == []


def test_wake_word():
    assert strip_wake_word("hey Jarvis what time is it") == "what time is it"
    assert strip_wake_word("jarvis") == ""
    assert strip_wake_word("what time is it") is None


def test_ten_supported_languages_and_localized_dates():
    from datetime import datetime

    assert len(SUPPORTED) >= 10
    assert set(SUPPORTED) == set(LANGUAGE_NAMES)
    assert set(SUPPORTED) == set(SPEECH_LOCALES)
    assert "ar: العربية" in language_choices()
    for code in SUPPORTED:
        set_lang(code)
        assert format_date(datetime(2026, 1, 2))
    set_lang("en")


def test_builtin_calculator_understands_ten_languages(user):
    phrases = (
        ("en", "calculate 6 times 7"),
        ("uk", "порахуй 6 помножити на 7"),
        ("es", "calcula 6 por 7"),
        ("fr", "calcule 6 fois 7"),
        ("de", "berechne 6 mal 7"),
        ("it", "calcola 6 per 7"),
        ("pt", "calcule 6 vezes 7"),
        ("pl", "oblicz 6 razy 7"),
        ("tr", "hesapla 6 çarpı 7"),
        ("ar", "احسب 6 ضرب 7"),
    )
    session = make(user)
    for code, phrase in phrases:
        set_lang(code)
        assert handle(phrase, session) == "42"
    set_lang("en")


def test_time_commands_understand_ten_languages(user):
    phrases = (
        ("en", "what time is it"),
        ("uk", "котра година"),
        ("es", "qué hora es"),
        ("fr", "quelle heure est-il"),
        ("de", "wie spät ist es"),
        ("it", "che ore sono"),
        ("pt", "que horas são"),
        ("pl", "która godzina"),
        ("tr", "saat kaç"),
        ("ar", "كم الساعة"),
    )
    session = make(user)
    for code, phrase in phrases:
        set_lang(code)
        assert ":" in handle(phrase, session)
    set_lang("en")


def test_unit_conversion_and_secure_random_number(user):
    session = make(user)
    assert handle("convert 5 km to mi", session) == "3.107 mi."
    assert handle("convertis 0°C en °F", session) == "32 °f."
    result = handle("random number between 2 and 8", session)
    value = int(result.split(": ")[1].rstrip("."))
    assert 2 <= value <= 8
    assert "valid range" in handle("random number between 9 and 2", session)


def test_ai_fallback_uses_each_selected_language(user, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-real-secret")
    for code, language_name in LANGUAGE_NAMES.items():
        session = make(user)
        response = io.BytesIO(json.dumps({
            "content": [{"type": "text", "text": "Test response."}],
        }).encode())
        set_lang(code)
        with patch(
            "jarvis.assistant.ai.urllib.request.urlopen", return_value=response
        ) as urlopen:
            assert handle("unmatched test question", session) == "Test response."
        payload = json.loads(urlopen.call_args.args[0].data)
        assert language_name in payload["system"]
    set_lang("en")
