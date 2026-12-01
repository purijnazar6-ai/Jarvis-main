"""Explicit, local-only assistant memory."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from . import config

MAX_MEMORIES = 30
MAX_MEMORY_CHARS = 400


def _path(user_id: str) -> Path:
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "_", user_id)[:80] or "local"
    return config.DATA_DIR / "memory" / f"{safe_id}.json"


def load(user_id: str) -> list[str]:
    try:
        data = json.loads(_path(user_id).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return []
    if not isinstance(data, list):
        return []
    return [item[:MAX_MEMORY_CHARS] for item in data if isinstance(item, str)][-MAX_MEMORIES:]


def remember(user_id: str, detail: str) -> bool:
    detail = " ".join(detail.split())[:MAX_MEMORY_CHARS]
    if not detail:
        return False
    items = load(user_id)
    if detail.casefold() not in {item.casefold() for item in items}:
        items.append(detail)
    items = items[-MAX_MEMORIES:]
    path = _path(user_id)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        os.chmod(path.parent, 0o700)
    descriptor, temporary_name = tempfile.mkstemp(prefix=".memory-", dir=path.parent, text=True)
    try:
        if os.name == "posix":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            output.write(json.dumps(items, ensure_ascii=False, indent=2) + "\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary_name, path)
    except Exception:
        try:
            os.close(descriptor)
        except OSError:
            pass
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise
    return True


def forget_all(user_id: str) -> None:
    _path(user_id).unlink(missing_ok=True)
