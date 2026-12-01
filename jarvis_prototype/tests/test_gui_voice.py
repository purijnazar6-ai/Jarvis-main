"""Tests for microphone controls in the local desktop assistant."""

import queue
import sys
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jarvis.gui import LOCAL_UI_TEXT, LocalJarvisApp  # pylint: disable=wrong-import-position
from jarvis.assistant.speech import is_voice_cancel, strip_wake_word  # pylint: disable=wrong-import-position


class Button:
    def __init__(self):
        self.states = []

    def configure(self, **kwargs):
        self.states.append(kwargs["state"])


class Status:
    def __init__(self):
        self.values = []

    def set(self, value):
        self.values.append(value)


class ImmediateExecutor:
    def submit(self, function, *args):
        future = Future()
        try:
            future.set_result(function(*args))
        except Exception as exc:
            future.set_exception(exc)
        return future


def make_local_app():
    app = LocalJarvisApp.__new__(LocalJarvisApp)
    app._busy = False
    app._events = queue.Queue()
    app._executor = ImmediateExecutor()
    app.session = SimpleNamespace(user=SimpleNamespace(lang="uk"))
    app._local_send_button = Button()
    app._local_voice_button = Button()
    app._mode_button = Button()
    app._local_status = Status()
    app._local_ui = lambda key: key
    app.root = object()
    return app


def test_local_voice_button_label_is_translated_for_every_language():
    assert set(LOCAL_UI_TEXT["voice"]) == {
        "en", "uk", "es", "fr", "de", "it", "pt", "pl", "tr", "ar", "ja",
    }


def test_local_cancel_status_is_translated_for_every_language():
    assert set(LOCAL_UI_TEXT["cancelled"]) == {
        "en", "uk", "es", "fr", "de", "it", "pt", "pl", "tr", "ar", "ja",
    }


def test_local_listening_status_is_translated_for_every_language():
    assert set(LOCAL_UI_TEXT["listening"]) == {
        "en", "uk", "es", "fr", "de", "it", "pt", "pl", "tr", "ar", "ja",
    }


def test_local_ui_falls_back_to_shared_translation_when_local_key_is_missing(monkeypatch):
    import jarvis.gui as gui

    local_text = dict(gui.LOCAL_UI_TEXT)
    local_text.pop("listening")
    monkeypatch.setattr(gui, "LOCAL_UI_TEXT", local_text)
    monkeypatch.setattr(gui, "get_lang", lambda: "en")

    assert LocalJarvisApp._local_ui("listening") == "Listening…"


def test_local_no_speech_status_is_translated_for_every_language():
    assert set(LOCAL_UI_TEXT["no_speech"]) == {
        "en", "uk", "es", "fr", "de", "it", "pt", "pl", "tr", "ar", "ja",
    }


def test_voice_wake_word_is_removed_only_when_it_starts_the_transcript():
    assert strip_wake_word("Hey Jarvis, котра година?") == "котра година?"
    assert strip_wake_word("tell me about Jarvis") is None


def test_voice_cancel_phrase_does_not_match_longer_commands():
    assert is_voice_cancel("cancel")
    assert is_voice_cancel("скасуй")
    assert not is_voice_cancel("cancel my appointment")


def test_local_voice_button_recognizes_async_and_queues_text(monkeypatch):
    app = make_local_app()
    monkeypatch.setattr("jarvis.gui.voice_input_installed", lambda: True)
    monkeypatch.setattr("jarvis.gui.listen_voice", lambda lang: f"{lang}: котра година")

    app._listen_local()

    assert app._busy
    assert app._local_status.values == ["listening"]
    assert app._events.get_nowait() == ("voice", "uk: котра година")
    assert app._local_voice_button.states == ["disabled"]
    assert app._local_send_button.states == ["disabled"]
    assert app._mode_button.states == ["disabled"]


def test_local_voice_callback_handles_no_speech_without_crashing(monkeypatch):
    class Root:
        def winfo_exists(self):
            return True

        def after(self, *_args):
            return "next-poll"

    app = make_local_app()
    app.root = Root()
    app._local_ui = lambda key: LOCAL_UI_TEXT[key]["en"]
    monkeypatch.setattr("jarvis.gui.get_lang", lambda: "en")
    app._events.put(("voice", None))

    app._poll_local_events()

    assert app._local_status.values == ["No speech detected. Try again."]
    assert app._event_poll_timer == "next-poll"


def test_local_voice_button_does_not_start_a_second_listen_while_busy(monkeypatch):
    app = make_local_app()
    app._busy = True
    monkeypatch.setattr("jarvis.gui.voice_input_installed", lambda: True)
    with patch("jarvis.gui.listen_voice") as listen:
        app._listen_local()

    listen.assert_not_called()
    assert app._events.empty()


def test_local_voice_button_reports_missing_audio_dependencies(monkeypatch):
    app = make_local_app()
    monkeypatch.setattr("jarvis.gui.voice_input_installed", lambda: False)
    with patch("jarvis.gui.messagebox.showinfo") as showinfo:
        app._listen_local()

    showinfo.assert_called_once_with("voice_unavailable", "voice_install", parent=app.root)
    assert not app._busy
    assert app._events.empty()
