"""Small local secret store for optional provider credentials."""
from __future__ import annotations

import os
import stat
import tempfile

from . import config


def load_ai_key() -> str:
    """Return the locally saved Anthropic key, if present."""
    descriptor: int | None = None
    try:
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
        if os.name == "posix":
            flags |= getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(config.AI_KEY_FILE, flags)
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return ""
        with os.fdopen(descriptor, "r", encoding="utf-8") as source:
            descriptor = None
            return source.read(16_384).strip()
    except (OSError, UnicodeError):
        return ""
    finally:
        if descriptor is not None:
            os.close(descriptor)


def save_ai_key(key: str) -> None:
    """Save a key atomically with owner-only permissions where supported."""
    value = key.strip()
    if not value:
        delete_ai_key()
        return
    directory = config.AI_KEY_FILE.parent
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        os.chmod(directory, 0o700)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".anthropic-key-", dir=directory, text=True,
    )
    temporary = os.fspath(temporary_name)
    try:
        if os.name == "posix":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            output.write(value + "\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, config.AI_KEY_FILE)
        if os.name == "posix":
            os.chmod(config.AI_KEY_FILE, 0o600)
    except Exception:
        try:
            os.close(descriptor)
        except OSError:
            pass
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def delete_ai_key() -> None:
    try:
        config.AI_KEY_FILE.unlink()
    except FileNotFoundError:
        pass


def load_elevenlabs_key() -> str:
    """Return the locally saved ElevenLabs API key, if present."""
    descriptor: int | None = None
    try:
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
        if os.name == "posix":
            flags |= getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(config.ELEVENLABS_KEY_FILE, flags)
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return ""
        with os.fdopen(descriptor, "r", encoding="utf-8") as source:
            descriptor = None
            return source.read(16_384).strip()
    except (OSError, UnicodeError):
        return ""
    finally:
        if descriptor is not None:
            os.close(descriptor)


def save_elevenlabs_key(key: str) -> None:
    """Save an ElevenLabs API key with owner-only permissions where supported."""
    value = key.strip()
    if not value:
        delete_elevenlabs_key()
        return
    directory = config.ELEVENLABS_KEY_FILE.parent
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        os.chmod(directory, 0o700)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".elevenlabs-key-", dir=directory, text=True,
    )
    temporary = os.fspath(temporary_name)
    try:
        if os.name == "posix":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            output.write(value + "\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, config.ELEVENLABS_KEY_FILE)
        if os.name == "posix":
            os.chmod(config.ELEVENLABS_KEY_FILE, 0o600)
    except Exception:
        try:
            os.close(descriptor)
        except OSError:
            pass
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def delete_elevenlabs_key() -> None:
    try:
        config.ELEVENLABS_KEY_FILE.unlink()
    except FileNotFoundError:
        pass
