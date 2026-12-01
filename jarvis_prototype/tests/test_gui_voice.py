"""Tests for microphone controls in the local desktop assistant."""

import queue
import sys
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jarvis.gui import (  # pylint: disable=wrong-import-position
    LOCAL_UI_TEXT,
    LocalJarvisApp,
    _enable_fullscreen,
)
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


def test_fullscreen_is_enabled_and_can_be_toggled_with_f11_or_escape():
    class Root:
        def __init__(self):
            self.fullscreen = False
            self.bindings = {}

        def attributes(self, name, value=None):
            assert name == "-fullscreen"
            if value is not None:
                self.fullscreen = value
            return self.fullscreen

        def bind(self, sequence, callback, add=None):
            self.bindings[sequence] = callback
            assert add == "+"

    root = Root()
    _enable_fullscreen(root)

    assert root.fullscreen
    assert root.bindings["<F11>"](None) == "break"
    assert not root.fullscreen
    assert root.bindings["<Escape>"](None) == "break"
    assert root.fullscreen


def make_local_app():
    app = LocalJarvisApp.__new__(LocalJarvisApp)
    app._busy = False
    app._events = queue.Queue()
    app._executor = ImmediateExecutor()
    app.session = SimpleNamespace(user=SimpleNamespace(lang="uk"))
    app._local_send_button = Button()
    app._local_file_button = Button()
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


def test_profile_catalog_selects_a_work_mode(monkeypatch):
    class Variable:
        def __init__(self, value=""):
            self.value = value

        def get(self):
            return self.value

        def set(self, value):
            self.value = value

    app = LocalJarvisApp.__new__(LocalJarvisApp)
    app.session = SimpleNamespace(work_mode="General")
    app._header_work_mode = Variable()
    app._profile_catalog_mode = Variable("General")
    changed = []

    def change_work_mode():
        changed.append(app._header_work_mode.get())
        app.session.work_mode = "Developer"

    app._change_work_mode = change_work_mode
    monkeypatch.setattr("jarvis.gui.get_lang", lambda: "en")

    app._select_catalog_work_mode(app._profile_catalog_mode, "Developer")

    assert app._header_work_mode.get() == "Developer"
    assert app._profile_catalog_mode.get() == "Developer"
    assert changed == ["Developer"]


def test_profile_catalog_rejects_unknown_work_mode():
    class Variable:
        def __init__(self, value=""):
            self.value = value

        def get(self):
            return self.value

        def set(self, value):
            self.value = value

    app = LocalJarvisApp.__new__(LocalJarvisApp)
    app.session = SimpleNamespace(work_mode="General")
    selected = Variable("Unknown")

    app._select_catalog_work_mode(selected, "Unknown")

    assert selected.get() == "General"


def test_profile_button_opens_profile_popover():
    app = LocalJarvisApp.__new__(LocalJarvisApp)
    app._profile_button = object()
    opened = []
    app._open_profile_menu = opened.append

    app._toggle_profile_menu()

    assert opened == [app._profile_button]
    assert app._profile_popover is None


def test_profile_button_closes_an_open_popover():
    class Popover:
        def __init__(self):
            self.destroyed = False

        def winfo_exists(self):
            return True

        def destroy(self):
            self.destroyed = True

    app = LocalJarvisApp.__new__(LocalJarvisApp)
    app._profile_popover = Popover()
    popover = app._profile_popover

    app._toggle_profile_menu()

    assert popover.destroyed
    assert app._profile_popover is None


def test_local_no_speech_status_is_translated_for_every_language():
    assert set(LOCAL_UI_TEXT["no_speech"]) == {
        "en", "uk", "es", "fr", "de", "it", "pt", "pl", "tr", "ar", "ja",
    }


def test_feedback_is_saved_with_category_and_inline_confirmation(monkeypatch, tmp_path):
    class FeedbackBox:
        body = "The settings are easier to use now."

        def get(self, *_args):
            return self.body

        def delete(self, *_args):
            self.body = ""

    class FeedbackStatus:
        value = None

        def set(self, value):
            self.value = value

    import jarvis.gui as gui

    monkeypatch.setattr(gui.config, "DATA_DIR", tmp_path)
    app = LocalJarvisApp.__new__(LocalJarvisApp)
    app.root = object()
    app._local_ui = lambda key: {
        "feedback_saved_inline": "Saved locally.",
    }.get(key, key)
    box = FeedbackBox()
    status = FeedbackStatus()

    app._save_feedback(
        box, "Bug report", status, priority="High",
        steps="Open settings\nChoose feedback", include_system_info=True,
    )

    saved_feedback = (tmp_path / "feedback.txt").read_text(encoding="utf-8")
    assert "Bug report" in saved_feedback
    assert "Priority: High" in saved_feedback
    assert "Steps to reproduce: Open settings · Choose feedback" in saved_feedback
    assert "System info: B.U.T.L.E.R." in saved_feedback
    assert "The settings are easier to use now." in saved_feedback
    assert box.body == ""
    assert status.value == "Saved locally."
    entry = app._read_feedback_entries()[0]
    assert entry["category"] == "Bug report"
    assert entry["priority"] == "High"
    assert entry["steps"] == "Open settings · Choose feedback"
    assert entry["body"] == "The settings are easier to use now."


def test_feedback_history_reader_keeps_existing_plain_text_entries(monkeypatch, tmp_path):
    import jarvis.gui as gui

    monkeypatch.setattr(gui.config, "DATA_DIR", tmp_path)
    (tmp_path / "feedback.txt").write_text(
        "[2026-11-30T12:30:45] General\n"
        "An existing note with two lines.\nSecond line.\n\n",
        encoding="utf-8",
    )

    entries = LocalJarvisApp._read_feedback_entries()

    assert entries == [{
        "timestamp": "2026-11-30T12:30:45",
        "category": "General",
        "priority": "",
        "steps": "",
        "system_info": "",
        "attachment": "",
        "body": "An existing note with two lines.\nSecond line.",
    }]


def test_feedback_screenshot_is_copied_into_private_local_storage(monkeypatch, tmp_path):
    class FeedbackBox:
        body = "The button is clipped."

        def get(self, *_args):
            return self.body

        def delete(self, *_args):
            self.body = ""

    import jarvis.gui as gui

    data_dir = tmp_path / "app-data"
    source = tmp_path / "capture.png"
    source.write_bytes(b"test screenshot bytes")
    monkeypatch.setattr(gui.config, "DATA_DIR", data_dir)
    monkeypatch.setattr(gui.messagebox, "showinfo", lambda *_args, **_kwargs: None)
    app = LocalJarvisApp.__new__(LocalJarvisApp)
    app.root = object()
    app._local_ui = lambda key: key

    app._save_feedback(
        FeedbackBox(), "Bug report", attachment=str(source),
    )

    entry = app._read_feedback_entries()[0]
    saved_image = data_dir / entry["attachment"]
    assert entry["attachment"].startswith("feedback_attachments/")
    assert saved_image.read_bytes() == source.read_bytes()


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


def test_add_file_button_opens_picker_and_reads_file_locally(monkeypatch, tmp_path):
    import jarvis.gui as gui

    source = tmp_path / "notes.txt"
    source.write_text("A local note.", encoding="utf-8")
    app = make_local_app()
    app.root = object()
    app._local_file_button = Button()
    app._local_status = Status()
    app._events = queue.Queue()
    app._executor = ImmediateExecutor()
    app._extract_file_text = lambda path: f"Extracted from {Path(path).name}"
    monkeypatch.setattr(gui.filedialog, "askopenfilename", lambda **_kwargs: str(source))

    app._open_file()

    assert app._busy
    assert app._local_file_button.states == ["disabled"]
    assert app._events.get_nowait() == ("file_result", ("notes.txt", "Extracted from notes.txt"))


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
