"""Local UI and network preferences for B.U.T.L.E.R."""
from __future__ import annotations

import json
import logging
import re
import shutil
import urllib.request
import webbrowser
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from .butler_style import PERSONALITIES
from . import config
from .i18n import normalize_language
from .network_security import normalize_iocs
from .profiles import WORK_MODES

log = logging.getLogger(__name__)
PREFERENCES_FILE = config.DATA_DIR / "ui_settings.json"
AVAILABLE_THEMES = {
    "Dark", "Light", "Ocean", "Forest", "SOC Blue", "Terminal", "Red Team",
    "Graphite", "Arctic", "Sakura",
}
DEFAULTS = {
    "theme": "Dark",
    "language": "en",
    "browser": "System default",
    "tor_search": False,
    "system_monitor": True,
    "proxy_url": "",
    "recent_commands": [],
    "network_iocs": [],
    "work_mode": "General",
    "personality": "Gentleman",
    "profile_name": "Local user",
    "profile_nickname": "",
    "profile_about": "",
    "profile_image": "",
    "profile_created_at": "",
    "include_memory_online": False,
    "include_knowledge_online": False,
    "ai_setup_dismissed": False,
    "accent_color": "",
    "theme_colors": {},
    "text_size": "comfortable",
    "speech_enabled": False,
    "speech_provider": "system",
    "speech_voice": "auto",
    "elevenlabs_voice_id": "EXAVITQu4vr4xnSDxMaL",
    "speech_rate": 175,
    "speech_volume": 1.0,
}


def load() -> dict[str, object]:
    try:
        raw = json.loads(PREFERENCES_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        raw = {}
    values = dict(DEFAULTS)
    if isinstance(raw, dict):
        values.update({key: raw[key] for key in DEFAULTS if key in raw})
    values["language"] = normalize_language(
        values["language"] if isinstance(values["language"], str) else None,
    )
    if not isinstance(values["browser"], str) or values["browser"] not in {"System default", "Firefox", "Chrome", "Tor Browser"}:
        values["browser"] = "System default"
    if not isinstance(values["theme"], str) or values["theme"] not in AVAILABLE_THEMES:
        values["theme"] = "Dark"
    if not isinstance(values["work_mode"], str) or values["work_mode"] not in WORK_MODES:
        values["work_mode"] = "General"
    if not isinstance(values["personality"], str) or values["personality"] not in PERSONALITIES:
        values["personality"] = "Gentleman"
    profile_name = values["profile_name"]
    values["profile_name"] = (
        profile_name.strip()[:60] if isinstance(profile_name, str) and profile_name.strip()
        else "Local user"
    )
    profile_nickname = values["profile_nickname"]
    values["profile_nickname"] = (
        profile_nickname.strip().lstrip("@")[:30]
        if isinstance(profile_nickname, str) else ""
    )
    profile_about = values["profile_about"]
    values["profile_about"] = profile_about.strip()[:160] if isinstance(profile_about, str) else ""
    profile_image = values["profile_image"]
    values["profile_image"] = profile_image[:1024] if isinstance(profile_image, str) else ""
    profile_created_at = values["profile_created_at"]
    if isinstance(profile_created_at, str):
        try:
            values["profile_created_at"] = date.fromisoformat(profile_created_at).isoformat()
        except ValueError:
            values["profile_created_at"] = ""
    else:
        values["profile_created_at"] = ""
    values["tor_search"] = values["tor_search"] if isinstance(values["tor_search"], bool) else False
    values["system_monitor"] = values["system_monitor"] if isinstance(values["system_monitor"], bool) else True
    values["include_memory_online"] = values["include_memory_online"] if isinstance(values["include_memory_online"], bool) else False
    values["include_knowledge_online"] = (
        values["include_knowledge_online"]
        if isinstance(values["include_knowledge_online"], bool) else False
    )
    values["ai_setup_dismissed"] = values["ai_setup_dismissed"] if isinstance(values["ai_setup_dismissed"], bool) else False
    values["speech_enabled"] = values["speech_enabled"] if isinstance(values["speech_enabled"], bool) else False
    if not isinstance(values["speech_provider"], str) or values["speech_provider"] not in {"system", "elevenlabs"}:
        values["speech_provider"] = "system"
    values["speech_voice"] = values["speech_voice"] if isinstance(values["speech_voice"], str) else "auto"
    voice_id = values["elevenlabs_voice_id"]
    values["elevenlabs_voice_id"] = (
        voice_id.strip()[:128] if isinstance(voice_id, str) and voice_id.strip()
        else "EXAVITQu4vr4xnSDxMaL"
    )
    speech_rate = values["speech_rate"]
    values["speech_rate"] = min(300, max(80, speech_rate)) if isinstance(speech_rate, int) and not isinstance(speech_rate, bool) else 175
    speech_volume = values["speech_volume"]
    values["speech_volume"] = min(1.0, max(0.0, speech_volume)) if isinstance(speech_volume, (int, float)) and not isinstance(speech_volume, bool) else 1.0
    if not isinstance(values["text_size"], str) or values["text_size"] not in {"compact", "comfortable", "large"}:
        values["text_size"] = "comfortable"
    recent_commands = values["recent_commands"]
    normalized_commands: list[str] = []
    if isinstance(recent_commands, list):
        seen: set[str] = set()
        for command in recent_commands:
            if not isinstance(command, str):
                continue
            command = command.strip()
            key = command.casefold()
            if command and key not in seen:
                seen.add(key)
                normalized_commands.append(command)
            if len(normalized_commands) == 10:
                break
    values["recent_commands"] = normalized_commands
    values["network_iocs"] = normalize_iocs(values["network_iocs"])
    accent = values["accent_color"]
    values["accent_color"] = accent if isinstance(accent, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", accent) else ""
    raw_colors = values["theme_colors"]
    valid_color = lambda item: isinstance(item, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", item)
    valid_keys = {"background", "panel", "panel_light", "border", "text", "muted", "accent"}
    if isinstance(raw_colors, dict):
        values["theme_colors"] = {
            theme: {key: color.lower() for key, color in colors.items() if key in valid_keys and valid_color(color)}
            for theme, colors in raw_colors.items()
            if theme in AVAILABLE_THEMES and isinstance(colors, dict)
        }
    else:
        values["theme_colors"] = {}
    values["proxy_url"] = str(values["proxy_url"] or "")
    if values["proxy_url"]:
        parsed_proxy = urlsplit(values["proxy_url"])
        if parsed_proxy.scheme not in {"http", "https"} or not parsed_proxy.hostname or parsed_proxy.username or parsed_proxy.password:
            values["proxy_url"] = ""
    return values


def save(values: dict[str, object]) -> None:
    PREFERENCES_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = PREFERENCES_FILE.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(values, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(PREFERENCES_FILE)


def open_url(url: str) -> bool:
    values = load()
    browser = "Tor Browser" if values["tor_search"] else values["browser"]
    if browser == "System default":
        return webbrowser.open(url)
    candidates = {
        "Firefox": ("firefox", "firefox-esr"),
        "Chrome": ("google-chrome", "google-chrome-stable", "chromium", "chrome"),
        "Tor Browser": ("tor-browser", "torbrowser", "torbrowser-launcher"),
    }.get(str(browser), ())
    for candidate in candidates:
        executable = shutil.which(candidate)
        if executable:
            return webbrowser.BackgroundBrowser(executable).open(url)
    try:
        return webbrowser.get(str(browser).lower()).open(url)
    except webbrowser.Error:
        log.info("Configured browser is not available: %s", browser)
        return False


def urlopen(request: object, timeout: float):
    proxy = str(load()["proxy_url"]).strip()
    if proxy:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}),
        )
        return opener.open(request, timeout=timeout)
    return urllib.request.urlopen(request, timeout=timeout)
