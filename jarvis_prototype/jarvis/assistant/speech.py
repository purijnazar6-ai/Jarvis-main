"""Speech in/out. Printing is instant; speaking runs in a background thread."""
from __future__ import annotations

import array
import importlib.util
import json
import logging
import os
import queue
import threading
from collections.abc import Callable
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request

from .. import config, preferences, secrets

log = logging.getLogger(__name__)
_VOSK_MODEL: object | None = None
_VOSK_MODEL_PATH: Path | None = None
_VOSK_MODEL_LOCK = threading.Lock()

SPEECH_LOCALES = {
    "en": "en-US",
    "uk": "uk-UA",
    "es": "es-ES",
    "fr": "fr-FR",
    "de": "de-DE",
    "it": "it-IT",
    "pt": "pt-PT",
    "pl": "pl-PL",
    "tr": "tr-TR",
    "ar": "ar-SA",
    "ja": "ja-JP",
}
EDGE_TTS_VOICES = (
    ("en-US-AriaNeural", "Aria · English (US)"),
    ("en-US-GuyNeural", "Guy · English (US)"),
    ("uk-UA-PolinaNeural", "Polina · Ukrainian"),
    ("uk-UA-OstapNeural", "Ostap · Ukrainian"),
    ("es-ES-ElviraNeural", "Elvira · Spanish"),
    ("fr-FR-DeniseNeural", "Denise · French"),
    ("de-DE-KatjaNeural", "Katja · German"),
    ("it-IT-ElsaNeural", "Elsa · Italian"),
    ("pt-PT-RaquelNeural", "Raquel · Portuguese"),
    ("pl-PL-ZofiaNeural", "Zofia · Polish"),
    ("tr-TR-EmelNeural", "Emel · Turkish"),
    ("ar-SA-ZariyahNeural", "Zariyah · Arabic"),
    ("ja-JP-NanamiNeural", "Nanami · Japanese"),
)
_EDGE_DEFAULT_VOICES = {
    "en": "en-US-AriaNeural",
    "uk": "uk-UA-PolinaNeural",
    "es": "es-ES-ElviraNeural",
    "fr": "fr-FR-DeniseNeural",
    "de": "de-DE-KatjaNeural",
    "it": "it-IT-ElsaNeural",
    "pt": "pt-PT-RaquelNeural",
    "pl": "pl-PL-ZofiaNeural",
    "tr": "tr-TR-EmelNeural",
    "ar": "ar-SA-ZariyahNeural",
    "ja": "ja-JP-NanamiNeural",
}


class VoiceUnavailable(Exception):
    pass


class VoiceRecognitionError(Exception):
    pass


def voice_libs_installed() -> bool:
    return speech_output_installed() and voice_input_installed()


def voice_input_installed() -> bool:
    return all(
        importlib.util.find_spec(module)
        for module in ("speech_recognition", "pyaudio")
    )


def speech_output_installed() -> bool:
    return edge_tts_installed() or importlib.util.find_spec("pyttsx3") is not None


def edge_tts_installed() -> bool:
    """Whether Edge TTS and its audio decoder/playback dependencies are installed."""
    return all(
        importlib.util.find_spec(module) is not None
        for module in ("edge_tts", "miniaudio", "sounddevice")
    )


def speech_output_available(provider: str = "system") -> bool:
    if provider == "elevenlabs":
        return importlib.util.find_spec("sounddevice") is not None
    return speech_output_installed()


def available_speech_voices() -> list[tuple[str, str]]:
    """Return supported natural voices, or installed local voices as fallback."""
    if edge_tts_installed():
        return list(EDGE_TTS_VOICES)
    try:
        import pyttsx3

        engine = pyttsx3.init()
        try:
            return [
                (str(voice.id), str(getattr(voice, "name", "") or voice.id))
                for voice in engine.getProperty("voices")
                if getattr(voice, "id", None)
            ]
        finally:
            engine.stop()
    except Exception as exc:  # noqa: BLE001 - drivers are platform-specific
        log.warning("Could not list installed speech voices (%s)", type(exc).__name__)
        raise VoiceUnavailable("Could not list installed speech voices") from exc


class Speaker:
    def __init__(
        self,
        enabled: bool = False,
        lang: str = "en",
        on_error: Callable[[], None] | None = None,
        voice_id: str = "auto",
        rate: int = 175,
        volume: float = 1.0,
        provider: str = "system",
        elevenlabs_voice_id: str = "EXAVITQu4vr4xnSDxMaL",
    ) -> None:
        self._q: queue.Queue[str | None] = queue.Queue()
        self._enabled = enabled
        self._closed = False
        self._lang = lang if lang in SPEECH_LOCALES else "en"
        self._voice_id = voice_id
        self._rate = min(300, max(80, rate))
        self._volume = min(1.0, max(0.0, volume))
        self._provider = provider if provider in {"system", "elevenlabs"} else "system"
        self._elevenlabs_voice_id = elevenlabs_voice_id.strip()
        self._pyttsx_default_voice: str | None = None
        self._on_error = on_error
        self._state_lock = threading.Lock()
        self._worker_thread: threading.Thread | None = None
        if enabled:
            self._worker_thread = threading.Thread(
                target=self._worker, name="jarvis-speech", daemon=True,
            )
            self._worker_thread.start()

    def set_language(self, lang: str) -> None:
        """Set the voice locale for subsequent speech output."""
        with self._state_lock:
            self._lang = lang if lang in SPEECH_LOCALES else "en"

    def _report_failure(self, exc: Exception) -> None:
        log.warning("Speech output failed (%s): %s", type(exc).__name__, str(exc)[:200])
        with self._state_lock:
            self._enabled = False
        while True:
            try:
                self._q.get_nowait()
            except queue.Empty:
                break
        if self._on_error is not None:
            try:
                self._on_error()
            except Exception as callback_exc:  # noqa: BLE001 - callbacks must not kill the worker
                log.warning("Speech error callback failed (%s)", type(callback_exc).__name__)

    def _select_voice(self, engine: object, default_voice: str | None) -> None:
        with self._state_lock:
            locale = SPEECH_LOCALES[self._lang].lower()
            preferred_voice = self._voice_id
        selected_voice = default_voice
        try:
            voices = engine.getProperty("voices")
            preferred = next((voice for voice in voices if voice.id == preferred_voice), None)
            if preferred is not None:
                selected_voice = preferred.id
            else:
                for voice in voices:
                    languages = getattr(voice, "languages", ())
                    voice_languages = " ".join(
                        item.decode(errors="ignore") if isinstance(item, bytes) else str(item)
                        for item in languages
                    ).lower()
                    if locale in voice_languages or locale in voice.id.lower():
                        selected_voice = voice.id
                        break
            if selected_voice:
                engine.setProperty("voice", selected_voice)
        except Exception as exc:  # noqa: BLE001 - retain the system default voice
            log.warning("Could not select a %s speech voice (%s)", locale, type(exc).__name__)

    def _worker(self) -> None:
        if self._provider == "elevenlabs":
            self._worker_elevenlabs()
            return
        if edge_tts_installed():
            self._worker_edge_tts()
            return
        self._worker_pyttsx3()

    def _worker_edge_tts(self) -> None:
        fallback_engine = None
        while (text := self._q.get()) is not None:
            if fallback_engine is not None:
                try:
                    self._speak_pyttsx3(fallback_engine, text)
                except Exception as exc:  # noqa: BLE001 - report output failures to the UI
                    self._report_failure(exc)
                    return
                continue
            try:
                self._speak_edge_tts(text)
            except Exception as edge_exc:  # noqa: BLE001 - network and device errors use local fallback
                log.warning(
                    "Edge TTS failed; falling back to pyttsx3 (%s)",
                    type(edge_exc).__name__,
                )
                try:
                    fallback_engine = self._create_pyttsx3_engine()
                    self._speak_pyttsx3(fallback_engine, text)
                except Exception as fallback_exc:  # noqa: BLE001 - surface fallback failures
                    self._report_failure(fallback_exc)
                    return

    def _speak_edge_tts(self, text: str) -> None:
        import asyncio
        import edge_tts
        import miniaudio
        import sounddevice

        with self._state_lock:
            lang = self._lang
            preferred_voice = self._voice_id
            rate = self._rate
            volume = self._volume
        voice = _edge_voice_for_language(lang, preferred_voice)
        rate_delta = round((rate / 175 - 1) * 100)

        async def synthesize() -> bytes:
            communicator = edge_tts.Communicate(
                text, voice, rate=f"{rate_delta:+d}%",
            )
            audio = bytearray()
            async for chunk in communicator.stream():
                if chunk.get("type") == "audio":
                    audio.extend(chunk.get("data", b""))
            if not audio:
                raise VoiceUnavailable("Edge TTS returned empty audio")
            return bytes(audio)

        audio = asyncio.run(synthesize())
        decoded = miniaudio.decode(
            audio,
            output_format=miniaudio.SampleFormat.SIGNED16,
            nchannels=1,
            sample_rate=24_000,
        )
        samples = array.array("h", decoded.samples)
        if volume < 1:
            for index, sample in enumerate(samples):
                samples[index] = round(sample * volume)
        with sounddevice.RawOutputStream(
            samplerate=decoded.sample_rate,
            channels=decoded.nchannels,
            dtype="int16",
        ) as stream:
            stream.write(samples.tobytes())

    def _worker_pyttsx3(self) -> None:
        try:
            engine = self._create_pyttsx3_engine()
        except Exception as exc:  # noqa: BLE001 - any TTS failure just disables speech
            self._report_failure(exc)
            return
        while (text := self._q.get()) is not None:
            try:
                self._speak_pyttsx3(engine, text)
            except Exception as exc:  # noqa: BLE001 - disable a failing speech engine
                self._report_failure(exc)
                return

    def _create_pyttsx3_engine(self) -> object:
        import pyttsx3

        engine = pyttsx3.init()  # must be created in the thread that uses it
        try:
            default_voice = engine.getProperty("voice")
            with self._state_lock:
                engine.setProperty("rate", self._rate)
                engine.setProperty("volume", self._volume)
                self._pyttsx_default_voice = default_voice
        except Exception as exc:  # noqa: BLE001 - use the system default voice
            log.warning("Could not configure speech defaults (%s)", type(exc).__name__)
        return engine

    def _speak_pyttsx3(self, engine: object, text: str) -> None:
        self._select_voice(engine, self._pyttsx_default_voice)
        engine.say(text)
        engine.runAndWait()

    def _worker_elevenlabs(self) -> None:
        try:
            import sounddevice
        except ImportError:
            self._report_failure(VoiceUnavailable("Install sounddevice for ElevenLabs playback"))
            return
        api_key = secrets.load_elevenlabs_key()
        if not api_key:
            self._report_failure(VoiceUnavailable("Save an ElevenLabs API key in Voice settings"))
            return
        if not self._elevenlabs_voice_id or len(self._elevenlabs_voice_id) > 128:
            self._report_failure(VoiceUnavailable("Set a valid ElevenLabs voice ID"))
            return

        while (text := self._q.get()) is not None:
            try:
                audio = _request_elevenlabs_audio(
                    text, self._elevenlabs_voice_id, api_key, self._rate,
                )
                if len(audio) % 2:
                    raise VoiceUnavailable("ElevenLabs returned invalid PCM audio")
                samples = array.array("h")
                samples.frombytes(audio)
                if os.sys.byteorder != "little":
                    samples.byteswap()
                if self._volume < 1:
                    for index, sample in enumerate(samples):
                        samples[index] = round(sample * self._volume)
                with sounddevice.RawOutputStream(
                    samplerate=16_000, channels=1, dtype="int16",
                ) as stream:
                    stream.write(samples.tobytes())
            except Exception as exc:  # noqa: BLE001 - any service or device failure disables speech
                self._report_failure(exc)
                return

    def speak(self, text: str) -> None:
        with self._state_lock:
            if self._enabled and not self._closed:
                self._q.put(text)

    def say(self, text: str) -> None:
        print(f"B.U.T.L.E.R.: {text}")
        self.speak(text)

    def close(self) -> None:
        with self._state_lock:
            if self._worker_thread is not None and not self._closed:
                self._closed = True
                self._q.put(None)


def _request_elevenlabs_audio(
    text: str, voice_id: str, api_key: str, rate: int = 175,
) -> bytes:
    if not text.strip():
        return b""
    if len(text) > 5000:
        raise VoiceUnavailable("ElevenLabs speech text exceeds the 5,000-character limit")
    endpoint = (
        "https://api.elevenlabs.io/v1/text-to-speech/"
        f"{quote(voice_id, safe='')}?output_format=pcm_16000"
    )
    request = Request(
        endpoint,
        data=json.dumps({
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                "stability": 0.62,
                "similarity_boost": 0.78,
                "style": 0.0,
                "use_speaker_boost": True,
                "speed": min(1.2, max(0.7, rate / 175)),
            },
        }).encode("utf-8"),
        headers={
            "Accept": "audio/pcm",
            "Content-Type": "application/json",
            "xi-api-key": api_key,
        },
        method="POST",
    )
    try:
        with preferences.urlopen(request, timeout=30) as response:
            audio = response.read(20_000_001)
    except HTTPError as exc:
        raise VoiceUnavailable(f"ElevenLabs rejected the request (HTTP {exc.code})") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise VoiceUnavailable("ElevenLabs could not be reached") from exc
    if not audio:
        raise VoiceUnavailable("ElevenLabs returned empty audio")
    if len(audio) > 20_000_000:
        raise VoiceUnavailable("ElevenLabs audio response is too large")
    return audio


def _edge_voice_for_language(lang: str, preferred_voice: str) -> str:
    supported_voices = {voice_id for voice_id, _ in EDGE_TTS_VOICES}
    if preferred_voice in supported_voices:
        return preferred_voice
    return _EDGE_DEFAULT_VOICES.get(lang, _EDGE_DEFAULT_VOICES["en"])


def listen_voice(lang: str = "en") -> str | None:
    """Return recognised text, or None if nothing was understood.
    Raises VoiceUnavailable for missing audio dependencies or microphone errors and
    VoiceRecognitionError when the online recognition service is unavailable."""
    speech_engine = os.environ.get("BUTLER_STT", "google").strip().lower()
    if speech_engine not in {"google", "vosk"}:
        raise VoiceUnavailable("BUTLER_STT must be either 'google' or 'vosk'")
    model = _load_vosk_model() if speech_engine == "vosk" else None

    try:
        import speech_recognition as sr
    except ImportError as exc:
        raise VoiceUnavailable("SpeechRecognition is not installed") from exc
    rec = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            rec.adjust_for_ambient_noise(source, duration=0.3)
            try:
                audio = rec.listen(source, timeout=6, phrase_time_limit=8)
            except sr.WaitTimeoutError:
                return None
    except (OSError, AttributeError) as exc:
        log.error("Microphone open failed: %s", exc)
        raise VoiceUnavailable(str(exc)) from exc
    if model is not None:
        try:
            from vosk import KaldiRecognizer

            recognizer = KaldiRecognizer(model, 16000)
            recognizer.AcceptWaveform(audio.get_raw_data(convert_rate=16000, convert_width=2))
            result = json.loads(recognizer.FinalResult())
            text = result.get("text", "")
            return text.strip() or None
        except (ImportError, AttributeError, OSError, RuntimeError, ValueError) as exc:
            raise VoiceUnavailable(f"Vosk could not transcribe audio: {type(exc).__name__}") from exc
    try:
        locale = SPEECH_LOCALES.get(lang, SPEECH_LOCALES["en"])
        text = rec.recognize_google(audio, language=locale)
        return text.strip() or None
    except sr.UnknownValueError:
        return None
    except sr.RequestError as exc:
        raise VoiceRecognitionError("Online speech recognition is unavailable") from exc


def _load_vosk_model() -> object:
    """Load a user-provided local model once; never download or extract model files."""
    global _VOSK_MODEL, _VOSK_MODEL_PATH
    configured_path = os.environ.get("BUTLER_VOSK_MODEL", "").strip()
    if not configured_path:
        raise VoiceUnavailable("Set BUTLER_VOSK_MODEL to a compatible local Vosk model directory")
    model_path = Path(configured_path).expanduser()
    if not model_path.is_dir():
        raise VoiceUnavailable("BUTLER_VOSK_MODEL must point to an existing model directory")

    model_path = model_path.resolve()
    with _VOSK_MODEL_LOCK:
        if _VOSK_MODEL is not None and _VOSK_MODEL_PATH == model_path:
            return _VOSK_MODEL
        try:
            from vosk import Model
        except ImportError as exc:
            raise VoiceUnavailable("Vosk is not installed; install it with 'python -m pip install vosk'") from exc
        try:
            _VOSK_MODEL = Model(str(model_path))
        except (OSError, RuntimeError, ValueError) as exc:
            _VOSK_MODEL = None
            _VOSK_MODEL_PATH = None
            raise VoiceUnavailable(f"Vosk model could not be loaded: {type(exc).__name__}") from exc
        _VOSK_MODEL_PATH = model_path
        return _VOSK_MODEL


def strip_wake_word(heard: str) -> str | None:
    """Strip a wake word only at the start; return None if it was not spoken."""
    import re
    wake_words = (config.WAKE_WORD, "jarvis", "джарвіс")
    pattern = r"^\s*(?:(?:hey|hi|привіт|гей)\s+)?(?:%s)\b[\s,.:;!?-]*" % "|".join(
        re.escape(word) for word in wake_words
    )
    m = re.match(pattern, heard, re.IGNORECASE)
    return heard[m.end():].strip() if m else None


def is_voice_cancel(heard: str) -> bool:
    """Recognize short English and Ukrainian voice cancellation phrases."""
    import re

    phrase = re.sub(r"[^\w\s]", "", heard.casefold()).strip()
    return phrase in {
        "cancel", "stop", "never mind", "nevermind",
        "скасуй", "скасувати", "скасування", "стоп", "відміна", "відміни", "не треба",
    }
