"""Accounts: storage, password hashing, validation, deletion, and recovery."""
from __future__ import annotations

import dataclasses
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
import shutil
import socket
import tempfile
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import config

log = logging.getLogger(__name__)

NAME_RE = re.compile(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$")
SPECIALS = "!@#$%^&*()-_=+[]{}|;:'\",.<>?/`~"


class UserExists(Exception):
    pass


class Underage(Exception):
    pass


@dataclass
class User:
    name: str
    age: int
    location: str
    ip: str
    port: int
    salt: str
    pw_hash: str
    lang: str = "en"
    uid: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    failed: int = 0
    locked_until: float = 0.0


@dataclass
class RecoveryRecord:
    name: str
    salt: str
    pw_hash: str
    failed: int = 0
    resurrected: bool = False
    recoverable: bool = True


# --------------------------------------------------------------------------- #
# Hashing
# --------------------------------------------------------------------------- #
def hash_password(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32).hex()


def check_password(user: User, password: str) -> bool:
    candidate = hash_password(password, bytes.fromhex(user.salt))
    return hmac.compare_digest(candidate, user.pw_hash)


def set_password(user: User, password: str) -> None:
    salt = os.urandom(16)
    user.salt, user.pw_hash = salt.hex(), hash_password(password, salt)


# --------------------------------------------------------------------------- #
# Storage
# --------------------------------------------------------------------------- #
def load_users() -> dict[str, User]:
    path = config.USERS_FILE
    if not path.exists():
        return {}
    known = {f.name for f in dataclasses.fields(User)}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return {k: User(**{a: b for a, b in rec.items() if a in known}) for k, rec in raw.items()}
    except (json.JSONDecodeError, TypeError, AttributeError, OSError) as exc:
        # Keep the unreadable file instead of silently overwriting it on the next save.
        backup = path.with_suffix(".corrupt")
        shutil.copy2(path, backup)
        log.error("Could not read %s (%s). Copy kept at %s", path, exc, backup)
        return {}


def save_users(users: dict[str, User]) -> None:
    _save_private_json(config.USERS_FILE, {key: asdict(user) for key, user in users.items()})


def _save_private_json(path: Path, data: dict[str, dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name == "posix":
        os.chmod(path.parent, 0o700)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as temporary_file:
            json.dump(data, temporary_file, ensure_ascii=False, indent=2)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_name, path)
    finally:
        temporary_path.unlink(missing_ok=True)


def load_recovery_records() -> dict[str, RecoveryRecord]:
    path = config.RECOVERY_FILE
    if not path.exists():
        return {}
    known = {f.name for f in dataclasses.fields(RecoveryRecord)}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return {
            key: RecoveryRecord(**{field: value for field, value in rec.items()
                                   if field in known})
            for key, rec in raw.items()
        }
    except (json.JSONDecodeError, TypeError, AttributeError, OSError) as exc:
        backup = path.with_suffix(".corrupt")
        shutil.copy2(path, backup)
        log.error("Could not read %s (%s). Copy kept at %s", path, exc, backup)
        return {}


def save_recovery_records(records: dict[str, RecoveryRecord]) -> None:
    _save_private_json(
        config.RECOVERY_FILE,
        {key: asdict(record) for key, record in records.items()},
    )


# --------------------------------------------------------------------------- #
# Validation (each returns a translation key on error, or None)
# --------------------------------------------------------------------------- #
def validate_name(value: str) -> str | None:
    return None if NAME_RE.match(value) else "name_bad"


def validate_ip(value: str) -> str | None:
    try:
        ipaddress.ip_address(value)
        return None
    except ValueError:
        return "ip_bad"


def validate_port(value: str) -> str | None:
    return None if value.isdigit() and 1 <= int(value) <= 65535 else "port_bad"


def password_error(value: str) -> str | None:
    if len(value) < 8:
        return "pw_short"
    if not any(c.isdigit() for c in value):
        return "pw_digit"
    if not any(c.isupper() for c in value):
        return "pw_upper"
    if not any(c.islower() for c in value):
        return "pw_lower"
    if not any(c in SPECIALS for c in value):
        return "pw_special"
    return None


def port_is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


# --------------------------------------------------------------------------- #
# Operations
# --------------------------------------------------------------------------- #
def create_user(users: dict[str, User], name: str, age: int, location: str,
                ip: str, port: int, password: str, lang: str = "en",
                recovery_records: dict[str, RecoveryRecord] | None = None) -> User:
    if age < config.MIN_AGE:
        raise Underage
    key = name.lower()
    if key in users or (recovery_records is not None and key in recovery_records):
        raise UserExists
    user = User(name=name, age=age, location=location, ip=ip, port=port,
                salt="", pw_hash="", lang=lang)
    set_password(user, password)
    users[key] = user
    log.info("Registered user %s", name)
    return user


def authenticate(users: dict[str, User], recovery_records: dict[str, RecoveryRecord],
                 name: str, password: str) -> User | None:
    """Return the user on success, None on failure; delete after MAX_ATTEMPTS."""
    key = name.strip().lower()
    user = users.get(key)
    if user is None:
        hash_password(password, b"\0" * 16)  # keep timing similar for unknown names
        log.warning("Failed login for unknown user %r", name)
        return None
    if check_password(user, password):
        user.failed, user.locked_until = 0, 0.0
        log.info("Login OK: %s", user.name)
        return user
    user.failed += 1
    log.warning("Failed login for %s (%d)", user.name, user.failed)
    if user.failed >= config.MAX_ATTEMPTS:
        record = recovery_records.get(key)
        if record is None:
            recovery_records[key] = RecoveryRecord(user.name, user.salt, user.pw_hash)
        else:
            record.salt = ""
            record.pw_hash = ""
            record.recoverable = False
        notes = config.DATA_DIR / "notes" / f"{user.uid}.txt"
        notes.unlink(missing_ok=True)
        _forget_user_memory(user.uid)
        users.pop(key)
        log.warning("Account deleted after failed logins: %s", user.name)
    return None


def authenticate_deleted_account(
    recovery_records: dict[str, RecoveryRecord], name: str, password: str,
) -> RecoveryRecord | None:
    """Verify recovery credentials, permanently disabling recovery after repeated failures."""
    key = name.strip().lower()
    record = recovery_records.get(key)
    if record is None or not record.recoverable:
        hash_password(password, b"\0" * 16)
        return None
    candidate = hash_password(password, bytes.fromhex(record.salt))
    if hmac.compare_digest(candidate, record.pw_hash):
        return record

    record.failed += 1
    log.warning("Failed deleted-account recovery for %s (%d)", record.name, record.failed)
    if record.failed >= config.MAX_ATTEMPTS:
        record.salt = ""
        record.pw_hash = ""
        record.recoverable = False
        log.warning("Deleted-account recovery permanently disabled: %s", record.name)
    return None


def resurrect_account(
    users: dict[str, User],
    recovery_records: dict[str, RecoveryRecord],
    record: RecoveryRecord,
    age: int,
    location: str,
    ip: str,
    port: int,
    lang: str = "en",
) -> User:
    key = record.name.lower()
    if recovery_records.get(key) is not record or not record.recoverable:
        raise ValueError("Deleted account is not eligible for recovery")
    if key in users:
        raise UserExists
    if age < config.MIN_AGE:
        raise Underage

    user = User(name=record.name, age=age, location=location, ip=ip, port=port,
                salt="", pw_hash="", lang=lang)
    salt, password_hash = bytes.fromhex(record.salt), record.pw_hash
    user.salt, user.pw_hash = salt.hex(), password_hash
    users[key] = user
    record.salt = ""
    record.pw_hash = ""
    record.failed = 0
    record.recoverable = False
    record.resurrected = True
    log.info("Deleted account resurrected: %s", user.name)
    return user


def delete_user(
    users: dict[str, User], user: User,
    recovery_records: dict[str, RecoveryRecord] | None = None,
) -> None:
    key = user.name.lower()
    users.pop(key, None)
    if recovery_records is not None and key in recovery_records:
        record = recovery_records[key]
        record.salt = ""
        record.pw_hash = ""
        record.recoverable = False
    _forget_user_memory(user.uid)
    log.info("Account deleted: %s", user.name)


def _forget_user_memory(uid: str) -> None:
    from .memory import forget_all

    try:
        forget_all(uid)
    except OSError as exc:
        log.warning("Could not remove saved memory for deleted account (%s)", type(exc).__name__)
