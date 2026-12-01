"""Central settings. Everything can be overridden with environment variables."""
from __future__ import annotations

import logging
import os
import platform
import sys
from pathlib import Path

DATA_DIR = Path(os.environ.get("BUTLER_HOME", os.environ.get("JARVIS_HOME", "data"))).resolve()
USERS_FILE = DATA_DIR / "users.json"
RECOVERY_FILE = DATA_DIR / "deleted_accounts.json"
LOG_FILE = DATA_DIR / "butler.log"
AI_KEY_FILE = DATA_DIR / "anthropic_api_key"
ELEVENLABS_KEY_FILE = DATA_DIR / "elevenlabs_api_key"

MIN_AGE = 18
MAX_ATTEMPTS = 3          # wrong login or recovery passwords before deletion
WAKE_WORD = "butler"
MODEL = os.environ.get("BUTLER_MODEL", os.environ.get("JARVIS_MODEL", "claude-sonnet-5-5"))


def setup_logging() -> None:
    """Log locally; --debug also mirrors diagnostics to the console. Never log passwords."""
    DATA_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        os.chmod(DATA_DIR, 0o700)
    debug = os.environ.get("BUTLER_DEBUG", "").lower() in {"1", "true", "yes", "on"}
    root_logger = logging.getLogger()
    if root_logger.handlers:
        if os.name == "posix" and LOG_FILE.exists():
            os.chmod(LOG_FILE, 0o600)
        return
    handlers: list[logging.Handler] = [
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ]
    if debug:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        handlers=handlers, level=logging.DEBUG if debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if os.name == "posix":
        os.chmod(LOG_FILE, 0o600)
    if debug:
        logging.getLogger(__name__).debug(
            "Diagnostics enabled (Python %s, %s)", sys.version.split()[0], platform.system(),
        )
