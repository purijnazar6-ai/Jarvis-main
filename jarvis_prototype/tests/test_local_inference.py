"""Tests for the optional local Ollama/OpenJarvis inference adapter."""

import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # pylint: disable=wrong-import-position

from jarvis.assistant import Session, handle  # pylint: disable=wrong-import-position
from jarvis.assistant import local_inference  # pylint: disable=wrong-import-position
from jarvis.assistant.speech import Speaker  # pylint: disable=wrong-import-position
from jarvis.i18n import set_lang  # pylint: disable=wrong-import-position


def _response(content="Local answer"):
    return io.BytesIO(json.dumps({"message": {"content": content}}).encode())


def test_offline_session_uses_explicit_local_model(user, monkeypatch):
    session = Session(user, Speaker(enabled=False), offline=True)
    monkeypatch.setenv("BUTLER_LOCAL_MODEL", "qwen2.5:3b")
    monkeypatch.delenv("BUTLER_LOCAL_AI_URL", raising=False)
    opener = SimpleNamespace(open=Mock(return_value=_response()))

    with patch(
        "jarvis.assistant.local_inference.urllib.request.build_opener",
        return_value=opener,
    ) as build_opener:
        assert handle("tell me something", session) == "Local answer"

    request = opener.open.call_args.args[0]
    assert request.full_url == "http://127.0.0.1:11434/api/chat"
    payload = json.loads(request.data)
    assert payload["model"] == "qwen2.5:3b"
    assert payload["stream"] is False
    assert payload["messages"][-1] == {"role": "user", "content": "tell me something"}
    assert session.history == [
        {"role": "user", "content": "tell me something"},
        {"role": "assistant", "content": "Local answer"},
    ]


def test_local_model_request_rejects_non_loopback_hosts(user, monkeypatch):
    monkeypatch.setenv("BUTLER_LOCAL_AI_URL", "http://192.0.2.1:11434")
    monkeypatch.setenv("BUTLER_LOCAL_MODEL", "test-model")
    session = Session(user, Speaker(enabled=False), offline=True)

    with patch("jarvis.assistant.local_inference.urllib.request.build_opener") as build_opener:
        result = handle("hello local model", session)

    assert "local model" in result
    build_opener.assert_not_called()
    assert session.history == []


def test_local_model_request_rejects_credentials_and_remote_schemes(monkeypatch):
    monkeypatch.setenv("BUTLER_LOCAL_AI_URL", "https://localhost:11434")
    with pytest.raises(ValueError, match="loopback"):
        local_inference._chat_url()

    monkeypatch.setenv("BUTLER_LOCAL_AI_URL", "http://user:pass@localhost:11434")
    with pytest.raises(ValueError, match="loopback"):
        local_inference._chat_url()


def test_local_model_failure_does_not_change_history(user, monkeypatch):
    session = Session(user, Speaker(enabled=False), offline=True)
    session.history = [{"role": "user", "content": "previous"}]
    monkeypatch.setenv("BUTLER_LOCAL_MODEL", "qwen2.5:3b")
    with patch(
        "jarvis.assistant.local_inference.urllib.request.build_opener",
        side_effect=OSError("offline"),
    ):
        assert "local model" in handle("new question", session)
    assert session.history == [{"role": "user", "content": "previous"}]


def test_local_model_uses_selected_language_and_previous_turns(user, monkeypatch):
    session = Session(user, Speaker(enabled=False), offline=True)
    session.history = [
        {"role": "user", "content": "first question"},
        {"role": "assistant", "content": "first answer"},
    ]
    monkeypatch.setenv("BUTLER_LOCAL_MODEL", "local-model")
    set_lang("uk")
    opener = SimpleNamespace(open=Mock(return_value=_response()))
    try:
        with patch(
            "jarvis.assistant.local_inference.urllib.request.build_opener",
            return_value=opener,
        ) as build_opener:
            local_inference.ask("second question", session)
        payload = json.loads(opener.open.call_args.args[0].data)
    finally:
        set_lang("en")

    assert "Українська" in payload["messages"][0]["content"]
    assert payload["messages"][1:3] == [
        {"role": "user", "content": "first question"},
        {"role": "assistant", "content": "first answer"},
    ]


def test_local_model_uses_selected_personality_and_saved_context(user, monkeypatch):
    session = Session(user, Speaker(enabled=False), offline=True)
    monkeypatch.setenv("BUTLER_LOCAL_MODEL", "local-model")
    monkeypatch.setattr(
        local_inference.preferences, "load",
        lambda: {**local_inference.preferences.DEFAULTS, "personality": "Analyst"},
    )
    monkeypatch.setattr(
        local_inference.memory, "load", lambda _user_id: ["Prefers concise summaries"],
    )
    opener = SimpleNamespace(open=Mock(return_value=_response()))

    with patch(
        "jarvis.assistant.local_inference.urllib.request.build_opener",
        return_value=opener,
    ):
        local_inference.ask("Summarize this report", session)

    payload = json.loads(opener.open.call_args.args[0].data)
    prompt = payload["messages"][0]["content"]
    assert "Selected personality: Analyst" in prompt
    assert "Avoid jokes and ornamental language" in prompt
    assert "Prefers concise summaries" in prompt


def test_offline_analysis_uses_configured_local_model(user, monkeypatch):
    session = Session(user, Speaker(enabled=False), offline=True)
    monkeypatch.setenv("BUTLER_LOCAL_MODEL", "local-model")
    opener = SimpleNamespace(open=Mock(return_value=_response("Findings")))

    with patch(
        "jarvis.assistant.local_inference.urllib.request.build_opener",
        return_value=opener,
    ):
        result = handle("analysis:\nA report with several findings.", session)

    payload = json.loads(opener.open.call_args.args[0].data)
    assert result == "Findings"
    assert "supporting evidence" in payload["messages"][-1]["content"]
    assert "A report with several findings." in payload["messages"][-1]["content"]
