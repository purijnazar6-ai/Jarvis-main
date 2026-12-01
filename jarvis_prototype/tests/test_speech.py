"""Focused tests for optional voice input and output behavior."""

import array
import sys
import json
import io
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jarvis.assistant.speech import (  # pylint: disable=wrong-import-position
    Speaker,
    VoiceRecognitionError,
    VoiceUnavailable,
    available_speech_voices,
    listen_voice,
    voice_input_installed,
    voice_libs_installed,
)
from jarvis.assistant import speech


class Microphone:
    def __enter__(self):
        return object()

    def __exit__(self, *_args):
        return False


def speech_recognition_stub(recognizer, microphone=Microphone):
    class WaitTimeoutError(Exception):
        pass

    class UnknownValueError(Exception):
        pass

    class RequestError(Exception):
        pass

    stub = SimpleNamespace(
        Recognizer=lambda: recognizer,
        Microphone=microphone,
        WaitTimeoutError=WaitTimeoutError,
        UnknownValueError=UnknownValueError,
        RequestError=RequestError,
    )
    return stub


def test_listen_voice_returns_trimmed_text_in_selected_locale():
    class Recognizer:
        def adjust_for_ambient_noise(self, _source, duration):
            assert duration == 0.3

        def listen(self, _source, **kwargs):
            assert kwargs == {"timeout": 6, "phrase_time_limit": 8}
            return "audio"

        def recognize_google(self, audio, language):
            assert audio == "audio"
            assert language == "uk-UA"
            return "  котра година  "

    stub = speech_recognition_stub(Recognizer())
    with patch.dict(sys.modules, {"speech_recognition": stub}):
        assert listen_voice("uk") == "котра година"


def test_listen_voice_distinguishes_silence_from_service_failure():
    stub = speech_recognition_stub(None)

    class SilentRecognizer:
        def adjust_for_ambient_noise(self, *_args, **_kwargs):
            pass

        def listen(self, *_args, **_kwargs):
            raise stub.WaitTimeoutError

    stub.Recognizer = SilentRecognizer
    with patch.dict(sys.modules, {"speech_recognition": stub}):
        assert listen_voice() is None

    class OfflineRecognizer:
        def adjust_for_ambient_noise(self, *_args, **_kwargs):
            pass

        def listen(self, *_args, **_kwargs):
            return "audio"

        def recognize_google(self, *_args, **_kwargs):
            raise stub.RequestError

    stub.Recognizer = OfflineRecognizer
    with patch.dict(sys.modules, {"speech_recognition": stub}):
        with pytest.raises(VoiceRecognitionError):
            listen_voice()


def test_listen_voice_reports_microphone_errors():
    class BrokenMicrophone:
        def __enter__(self):
            raise OSError("device is unavailable")

        def __exit__(self, *_args):
            return False

    stub = speech_recognition_stub(None, microphone=BrokenMicrophone)
    with patch.dict(sys.modules, {"speech_recognition": stub}):
        with pytest.raises(VoiceUnavailable):
            listen_voice()


def test_vosk_voice_recognition_uses_local_model_and_resampled_audio(tmp_path, monkeypatch):
    model_path = tmp_path / "vosk-model"
    model_path.mkdir()
    model = object()
    model_loads = []

    class Audio:
        def get_raw_data(self, **kwargs):
            assert kwargs == {"convert_rate": 16000, "convert_width": 2}
            return b"pcm-audio"

    class Recognizer:
        def adjust_for_ambient_noise(self, *_args, **_kwargs):
            pass

        def listen(self, *_args, **_kwargs):
            return Audio()

    class KaldiRecognizer:
        def __init__(self, received_model, sample_rate):
            assert received_model is model
            assert sample_rate == 16000

        def AcceptWaveform(self, data):
            assert data == b"pcm-audio"

        def FinalResult(self):
            return json.dumps({"text": "  check system status  "})

    vosk = SimpleNamespace(
        Model=lambda path: model_loads.append(path) or model,
        KaldiRecognizer=KaldiRecognizer,
    )
    sr = speech_recognition_stub(Recognizer())
    monkeypatch.setenv("BUTLER_STT", "vosk")
    monkeypatch.setenv("BUTLER_VOSK_MODEL", str(model_path))
    monkeypatch.setattr(speech, "_VOSK_MODEL", None)
    monkeypatch.setattr(speech, "_VOSK_MODEL_PATH", None)
    monkeypatch.setitem(sys.modules, "vosk", vosk)
    monkeypatch.setitem(sys.modules, "speech_recognition", sr)

    assert listen_voice("uk") == "check system status"
    assert listen_voice("uk") == "check system status"
    assert model_loads == [str(model_path.resolve())]


def test_vosk_requires_existing_local_model_directory(monkeypatch, tmp_path):
    monkeypatch.setenv("BUTLER_STT", "vosk")
    monkeypatch.setenv("BUTLER_VOSK_MODEL", str(tmp_path / "missing-model"))

    with pytest.raises(VoiceUnavailable, match="existing model directory"):
        listen_voice()


def test_voice_rejects_unknown_speech_engine(monkeypatch):
    monkeypatch.setenv("BUTLER_STT", "unknown")

    with pytest.raises(VoiceUnavailable, match="BUTLER_STT"):
        listen_voice()


def test_speaker_sends_shutdown_sentinel_and_stops_accepting_speech():
    with patch("jarvis.assistant.speech.threading.Thread") as thread_type:
        speaker = Speaker(enabled=True, lang="uk")
        speaker.speak("hello")
        speaker.close()
        speaker.speak("ignored")

    thread_type.assert_called_once()
    assert thread_type.call_args.kwargs["name"] == "jarvis-speech"
    assert speaker._q.get_nowait() == "hello"
    assert speaker._q.get_nowait() is None
    assert speaker._q.empty()


def test_speaker_surfaces_playback_failure(monkeypatch):
    class Engine:
        def getProperty(self, _key):
            return []

        def say(self, _text):
            raise RuntimeError("audio device failed")

    stub = SimpleNamespace(init=lambda: Engine())
    monkeypatch.setitem(sys.modules, "pyttsx3", stub)
    monkeypatch.setattr(speech, "edge_tts_installed", lambda: False)
    failures = []
    speaker = Speaker(enabled=False, on_error=lambda: failures.append(True))
    speaker._enabled = True
    speaker._q.put("hello")
    speaker._q.put(None)

    speaker._worker()

    assert failures == [True]
    assert speaker._enabled is False


def test_speaker_uses_updated_language_for_queued_speech(monkeypatch):
    class Engine:
        def __init__(self):
            self.selected = []

        def getProperty(self, name):
            return "default" if name == "voice" else [
                SimpleNamespace(id="english", languages=[b"en-US"]),
                SimpleNamespace(id="ukrainian", languages=[b"uk-UA"]),
            ]

        def setProperty(self, name, value):
            assert name == "voice"
            self.selected.append(value)

        def say(self, _text):
            pass

        def runAndWait(self):
            pass

    engine = Engine()
    monkeypatch.setitem(sys.modules, "pyttsx3", SimpleNamespace(init=lambda: engine))
    monkeypatch.setattr(speech, "edge_tts_installed", lambda: False)
    speaker = Speaker(enabled=False, lang="en")
    speaker._enabled = True
    speaker.set_language("uk")
    speaker._q.put("hello")
    speaker._q.put(None)

    speaker._worker()

    assert engine.selected == ["ukrainian"]


def test_speaker_applies_selected_voice_rate_and_volume(monkeypatch):
    class Engine:
        def __init__(self):
            self.properties = []

        def getProperty(self, name):
            if name == "voice":
                return "default"
            if name == "voices":
                return [SimpleNamespace(id="butler_voice", name="Butler", languages=[])]
            return None

        def setProperty(self, name, value):
            self.properties.append((name, value))

        def say(self, _text):
            pass

        def runAndWait(self):
            pass

    engine = Engine()
    monkeypatch.setitem(sys.modules, "pyttsx3", SimpleNamespace(init=lambda: engine))
    monkeypatch.setattr(speech, "edge_tts_installed", lambda: False)
    speaker = Speaker(enabled=False, voice_id="butler_voice", rate=205, volume=0.6)
    speaker._enabled = True
    speaker._q.put("hello")
    speaker._q.put(None)

    speaker._worker()

    assert ("rate", 205) in engine.properties
    assert ("volume", 0.6) in engine.properties
    assert ("voice", "butler_voice") in engine.properties


def test_available_speech_voices_returns_installed_voice_names(monkeypatch):
    class Engine:
        def getProperty(self, name):
            assert name == "voices"
            return [SimpleNamespace(id="voice-id", name="Voice Name")]

        def stop(self):
            pass

    monkeypatch.setitem(sys.modules, "pyttsx3", SimpleNamespace(init=Engine))
    monkeypatch.setattr(speech, "edge_tts_installed", lambda: False)

    assert available_speech_voices() == [("voice-id", "Voice Name")]


def test_elevenlabs_request_uses_multilingual_model_and_voice_settings(monkeypatch):
    requests = []

    def open_request(request, timeout):
        requests.append((request, timeout))
        return io.BytesIO(b"\x01\x00\x02\x00")

    monkeypatch.setattr(speech.preferences, "urlopen", open_request)

    audio = speech._request_elevenlabs_audio(
        "Hello", "voice-123", "test-api-key", rate=205,
    )

    assert audio == b"\x01\x00\x02\x00"
    request, timeout = requests[0]
    assert request.full_url.endswith("voice-123?output_format=pcm_16000")
    assert request.get_header("Xi-api-key") == "test-api-key"
    assert timeout == 30
    payload = json.loads(request.data)
    assert payload["model_id"] == "eleven_multilingual_v2"
    assert payload["text"] == "Hello"
    assert payload["voice_settings"]["style"] == 0.0
    assert payload["voice_settings"]["speed"] == pytest.approx(205 / 175)


def test_elevenlabs_request_rejects_empty_and_overlong_text(monkeypatch):
    monkeypatch.setattr(
        speech.preferences, "urlopen",
        lambda *_args, **_kwargs: pytest.fail("empty text must not make a request"),
    )
    assert speech._request_elevenlabs_audio("  ", "voice", "key") == b""
    with pytest.raises(VoiceUnavailable, match="5,000-character"):
        speech._request_elevenlabs_audio("x" * 5001, "voice", "key")


def test_elevenlabs_speaker_plays_pcm_with_selected_volume(monkeypatch):
    class OutputStream:
        def __init__(self):
            self.settings = None
            self.audio = None

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def write(self, audio):
            self.audio = audio

    stream = OutputStream()
    monkeypatch.setitem(
        sys.modules, "sounddevice",
        SimpleNamespace(RawOutputStream=lambda **kwargs: (
            setattr(stream, "settings", kwargs) or stream
        )),
    )
    monkeypatch.setattr(speech.secrets, "load_elevenlabs_key", lambda: "stored-key")
    monkeypatch.setattr(
        speech, "_request_elevenlabs_audio",
        lambda text, voice, key, rate: b"\xe8\x03\x18\xfc",
    )
    speaker = Speaker(
        enabled=False, provider="elevenlabs", elevenlabs_voice_id="voice-id",
        volume=0.5,
    )
    speaker._q.put("hello")
    speaker._q.put(None)

    speaker._worker_elevenlabs()

    assert stream.settings == {"samplerate": 16_000, "channels": 1, "dtype": "int16"}
    assert array.array("h", stream.audio).tolist() == [500, -500]


def test_speaker_failure_clears_queued_messages_and_survives_callback_error(monkeypatch):
    class Engine:
        def getProperty(self, _name):
            return []

        def say(self, _text):
            raise RuntimeError("audio device failed")

    monkeypatch.setitem(sys.modules, "pyttsx3", SimpleNamespace(init=lambda: Engine()))
    monkeypatch.setattr(speech, "edge_tts_installed", lambda: False)

    def broken_callback():
        raise RuntimeError("callback failed")

    speaker = Speaker(enabled=False, on_error=broken_callback)
    speaker._enabled = True
    speaker._q.put("fails")
    speaker._q.put("stale speech")
    speaker._q.put(None)

    speaker._worker()

    assert not speaker._enabled
    assert speaker._q.empty()


def test_edge_tts_selects_natural_english_and_ukrainian_voices():
    assert speech._edge_voice_for_language("en", "auto") == "en-US-AriaNeural"
    assert speech._edge_voice_for_language("uk", "auto") == "uk-UA-PolinaNeural"
    assert speech._edge_voice_for_language("es", "auto") == "es-ES-ElviraNeural"
    assert speech._edge_voice_for_language("uk", "en-US-GuyNeural") == "en-US-GuyNeural"
    assert speech._edge_voice_for_language("uk", "old-system-voice") == "uk-UA-PolinaNeural"


def test_edge_tts_synthesizes_and_plays_pcm_with_voice_rate_and_volume(monkeypatch):
    requests = []
    playback = {}

    class Communicate:
        def __init__(self, text, voice, *, rate):
            requests.append((text, voice, rate))

        async def stream(self):
            yield {"type": "audio", "data": b"encoded-mp3"}

    class OutputStream:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def write(self, audio):
            playback["audio"] = audio

    monkeypatch.setitem(sys.modules, "edge_tts", SimpleNamespace(Communicate=Communicate))
    monkeypatch.setitem(
        sys.modules, "miniaudio",
        SimpleNamespace(
            SampleFormat=SimpleNamespace(SIGNED16="signed16"),
            decode=lambda audio, **kwargs: (
                playback.update({"encoded": audio, "decode_settings": kwargs})
                or SimpleNamespace(
                    samples=array.array("h", [1000, -1000]),
                    sample_rate=24_000,
                    nchannels=1,
                )
            ),
        ),
    )
    monkeypatch.setitem(
        sys.modules, "sounddevice",
        SimpleNamespace(RawOutputStream=lambda **kwargs: (
            playback.update({"stream_settings": kwargs}) or OutputStream()
        )),
    )
    speaker = Speaker(enabled=False, lang="uk", rate=205, volume=0.5)

    speaker._speak_edge_tts("Вітаю")

    assert requests == [("Вітаю", "uk-UA-PolinaNeural", "+17%")]
    assert playback["encoded"] == b"encoded-mp3"
    assert playback["decode_settings"] == {
        "output_format": "signed16", "nchannels": 1, "sample_rate": 24_000,
    }
    assert playback["stream_settings"] == {
        "samplerate": 24_000, "channels": 1, "dtype": "int16",
    }
    assert array.array("h", playback["audio"]).tolist() == [500, -500]


def test_edge_tts_failure_falls_back_to_pyttsx3_for_remaining_queue(monkeypatch):
    class Engine:
        def __init__(self):
            self.spoken = []

        def getProperty(self, name):
            if name == "voice":
                return "default"
            if name == "voices":
                return []
            return None

        def setProperty(self, *_args):
            pass

        def say(self, text):
            self.spoken.append(text)

        def runAndWait(self):
            pass

    engine = Engine()
    monkeypatch.setattr(speech, "edge_tts_installed", lambda: True)

    def fail_edge(_speaker, _text):
        raise VoiceUnavailable("offline")

    monkeypatch.setattr(Speaker, "_speak_edge_tts", fail_edge)
    monkeypatch.setitem(sys.modules, "pyttsx3", SimpleNamespace(init=lambda: engine))
    speaker = Speaker(enabled=False)
    speaker._q.put("first")
    speaker._q.put("second")
    speaker._q.put(None)

    speaker._worker()

    assert engine.spoken == ["first", "second"]
    assert speaker._q.empty()


def test_input_and_combined_voice_dependency_checks_are_distinct(monkeypatch):
    installed = {"speech_recognition", "pyaudio"}
    monkeypatch.setattr(
        speech.importlib.util,
        "find_spec",
        lambda name: object() if name in installed else None,
    )
    assert voice_input_installed()
    assert not voice_libs_installed()

    installed.add("pyttsx3")
    assert voice_libs_installed()
