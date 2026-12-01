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
    is_voice_cancel,
    strip_wake_word,
)
from jarvis.assistant.ai import MAX_HISTORY, MAX_INPUT_CHARS, ask
from jarvis.i18n import (  # pylint: disable=import-error,wrong-import-position  # type: ignore[import-not-found]
    LANGUAGE_NAMES,
    SUPPORTED,
    format_date,
    language_choices,
    set_lang,
)
from jarvis import preferences


def test_recent_commands_are_cleaned_and_limited(tmp_path, monkeypatch):
    settings_file = tmp_path / "ui_settings.json"
    monkeypatch.setattr(preferences, "PREFERENCES_FILE", settings_file)
    settings_file.write_text(json.dumps({
        "recent_commands": [
            "  system status  ",
            "SYSTEM STATUS",
            "computer specs",
            None,
            "",
            *[f"command {index}" for index in range(12)],
        ]
    }),
        encoding="utf-8",
    )

    values = preferences.load()

    assert values["recent_commands"][:3] == [
        "system status",
        "computer specs",
        "command 0",
    ]
    assert len(values["recent_commands"]) == 10


def test_speech_preferences_are_validated(tmp_path, monkeypatch):
    settings_file = tmp_path / "ui_settings.json"
    monkeypatch.setattr(preferences, "PREFERENCES_FILE", settings_file)
    settings_file.write_text(json.dumps({
        "speech_enabled": "yes",
        "speech_provider": "unknown",
        "speech_voice": 23,
        "elevenlabs_voice_id": "",
        "speech_rate": 900,
        "speech_volume": -0.5,
    }), encoding="utf-8")

    values = preferences.load()

    assert values["speech_enabled"] is False
    assert values["speech_provider"] == "system"
    assert values["speech_voice"] == "auto"
    assert values["elevenlabs_voice_id"] == "EXAVITQu4vr4xnSDxMaL"
    assert values["speech_rate"] == 300
    assert values["speech_volume"] == 0.0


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


def test_help_lists_available_functions_for_online_and_local_modes(user):
    session = make(user)

    online_help = handle("help", session)
    assert online_help.startswith("Available functions:\n| Function | What it does |")
    assert "| Calculator and converter | Evaluates expressions" in online_help
    assert "| Search, weather, and websites |" in online_help

    session.offline = True
    local_help = handle("help", session)
    assert local_help.startswith("Available functions:\n| Function | What it does |")
    assert "| Cybersecurity | Provides a learning course" in local_help
    assert "| Search, weather, and websites |" not in local_help


def test_help_list_uses_selected_language(user):
    set_lang("uk")
    try:
        result = handle("help", make(user))
        assert result.startswith("Доступні функції:\n| Функція | Що вона робить |")
        assert "| Калькулятор і конвертер | Обчислює" in result
    finally:
        set_lang("en")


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


def test_ai_history_window_starts_and_ends_with_user_turn(user, monkeypatch):
    session = make(user)
    session.history = [
        {"role": role, "content": f"{role} {turn}"}
        for turn in range(12)
        for role in ("user", "assistant")
    ]
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-real-secret")
    response = io.BytesIO(json.dumps({
        "content": [{"type": "text", "text": "first block"},
                    {"type": "text", "text": "second block"}],
    }).encode())

    with patch("jarvis.assistant.ai.urllib.request.urlopen", return_value=response) as urlopen:
        assert ask("current question", session) == "first block\nsecond block"

    messages = json.loads(urlopen.call_args.args[0].data)["messages"]
    assert len(messages) == MAX_HISTORY - 1
    assert messages[0]["role"] == messages[-1]["role"] == "user"
    assert all(
        messages[index]["role"] != messages[index + 1]["role"]
        for index in range(len(messages) - 1)
    )
    assert session.history[-2:] == [
        {"role": "user", "content": "current question"},
        {"role": "assistant", "content": "first block\nsecond block"},
    ]


def test_ai_failure_restores_prior_history(user, monkeypatch):
    session = make(user)
    session.history = [{"role": "user", "content": "previous"}]
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-real-secret")
    with patch(
        "jarvis.assistant.ai.urllib.request.urlopen", side_effect=OSError("offline")
    ):
        assert "AI service is unavailable" in ask("next", session)
    assert session.history == [{"role": "user", "content": "previous"}]


def test_ai_rejects_empty_and_oversized_input_without_request(user, monkeypatch):
    session = make(user)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-real-secret")
    with patch("jarvis.assistant.ai.urllib.request.urlopen") as urlopen:
        assert ask("  ", session) == "Please enter a message."
        assert ask("x" * (MAX_INPUT_CHARS + 1), session).endswith(
            f"{MAX_INPUT_CHARS} characters."
        )
    urlopen.assert_not_called()
    assert session.history == []


def test_wake_word():
    assert strip_wake_word("hey Jarvis what time is it") == "what time is it"
    assert strip_wake_word("Butler, what time is it") == "what time is it"
    assert strip_wake_word("jarvis") == ""
    assert strip_wake_word("Джарвіс, котра година?") == "котра година?"
    assert strip_wake_word("джарвіс") == ""
    assert strip_wake_word("what time is it") is None
    assert strip_wake_word("jarvisian is not a wake word") is None
    assert strip_wake_word("tell me about Jarvis") is None


def test_voice_cancel_phrases_support_english_and_ukrainian():
    assert is_voice_cancel("Stop.")
    assert is_voice_cancel("не треба")
    assert not is_voice_cancel("stop the timer")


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
