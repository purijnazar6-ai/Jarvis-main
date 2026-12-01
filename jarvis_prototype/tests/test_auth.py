"""Tests for authentication behavior."""

import importlib
import os
import stat
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

auth = importlib.import_module("jarvis.auth")
cli = importlib.import_module("jarvis.cli")
config = importlib.import_module("jarvis.config")


def test_name_validation():
    assert auth.validate_name("Anna Maria") is None
    assert auth.validate_name("Олена-Марія") is None
    assert auth.validate_name("Bob3") == "name_bad"


def test_ip_and_port_validation():
    assert auth.validate_ip("::1") is None
    assert auth.validate_ip("999.1.1.1") == "ip_bad"
    assert auth.validate_port("65535") is None
    assert auth.validate_port("0") == "port_bad"


def test_password_rules():
    cases = [
        ("Ab1!", "pw_short"), ("Abcdefgh!", "pw_digit"), ("abcdefg1!", "pw_upper"),
        ("ABCDEFG1!", "pw_lower"), ("Abcdefg12", "pw_special"), ("Strong#Pass1", None),
    ]
    for pw, err in cases:
        assert auth.password_error(pw) == err


def test_create_authenticate_and_persist():
    users: dict = {}
    recovery_records: dict = {}
    auth.create_user(users, "Anna", 30, "Lviv", "10.0.0.1", 8080, "Strong#Pass1")
    auth.save_users(users)
    if os.name == "posix":
        assert stat.S_IMODE(config.USERS_FILE.stat().st_mode) == 0o600
        assert stat.S_IMODE(config.USERS_FILE.parent.stat().st_mode) == 0o700
    loaded = auth.load_users()
    assert auth.authenticate(loaded, recovery_records, "anna", "Strong#Pass1").name == "Anna"
    assert auth.authenticate(loaded, recovery_records, "anna", "wrong") is None
    assert auth.authenticate(loaded, recovery_records, "nobody", "x") is None


def test_underage_and_duplicate():
    users: dict = {}
    with unittest.TestCase().assertRaises(auth.Underage):
        auth.create_user(users, "Kid", 12, "x", "1.1.1.1", 1, "Strong#Pass1")
    auth.create_user(users, "Anna", 30, "x", "1.1.1.1", 1, "Strong#Pass1")
    with unittest.TestCase().assertRaises(auth.UserExists):
        auth.create_user(users, "ANNA", 30, "x", "1.1.1.1", 1, "Strong#Pass1")


def test_three_failed_logins_delete_and_allow_one_resurrection():
    users: dict = {}
    recovery_records: dict = {}
    user = auth.create_user(users, "Anna", 30, "x", "1.1.1.1", 1, "Strong#Pass1")
    notes_dir = config.DATA_DIR / "notes"
    notes_dir.mkdir()
    notes_path = notes_dir / f"{user.uid}.txt"
    notes_path.write_text("private note", encoding="utf-8")
    for _ in range(config.MAX_ATTEMPTS):
        assert auth.authenticate(users, recovery_records, "anna", "bad") is None

    assert "anna" not in users
    assert not notes_path.exists()
    auth.save_recovery_records(recovery_records)
    if os.name == "posix":
        assert stat.S_IMODE(config.RECOVERY_FILE.stat().st_mode) == 0o600
    loaded_records = auth.load_recovery_records()
    record = auth.authenticate_deleted_account(loaded_records, "anna", "wrong")
    assert record is None
    record = auth.authenticate_deleted_account(loaded_records, "anna", "Strong#Pass1")
    assert record is not None
    with unittest.TestCase().assertRaises(auth.UserExists):
        auth.create_user(
            {}, "Anna", 30, "x", "1.1.1.1", 1, "Another#Pass1", "en",
            loaded_records,
        )
    user = auth.resurrect_account(
        users, loaded_records, record, 30, "Lviv", "1.1.1.1", 8080
    )
    assert user.name == "Anna"
    assert auth.check_password(user, "Strong#Pass1")
    assert not loaded_records["anna"].recoverable
    assert loaded_records["anna"].resurrected
    with unittest.TestCase().assertRaises(auth.UserExists):
        auth.create_user(
            users, "Anna", 30, "x", "1.1.1.1", 1, "Another#Pass1", "en",
            loaded_records,
        )
    for _ in range(config.MAX_ATTEMPTS):
        auth.authenticate(users, loaded_records, "anna", "bad")
    assert "anna" not in users
    assert not loaded_records["anna"].recoverable


def test_three_failed_recovery_attempts_permanently_disable_recovery():
    users: dict = {}
    recovery_records: dict = {}
    auth.create_user(users, "Anna", 30, "x", "1.1.1.1", 1, "Strong#Pass1")
    for _ in range(config.MAX_ATTEMPTS):
        auth.authenticate(users, recovery_records, "anna", "bad")

    for _ in range(config.MAX_ATTEMPTS):
        assert auth.authenticate_deleted_account(
            recovery_records, "anna", "bad"
        ) is None
    assert not recovery_records["anna"].recoverable
    assert recovery_records["anna"].salt == ""
    assert recovery_records["anna"].pw_hash == ""
    assert auth.authenticate_deleted_account(
        recovery_records, "anna", "Strong#Pass1"
    ) is None


def test_manual_delete_after_resurrection_is_permanent():
    users: dict = {}
    recovery_records: dict = {}
    auth.create_user(users, "Anna", 30, "x", "1.1.1.1", 1, "Strong#Pass1")
    for _ in range(config.MAX_ATTEMPTS):
        auth.authenticate(users, recovery_records, "anna", "bad")
    record = auth.authenticate_deleted_account(
        recovery_records, "anna", "Strong#Pass1"
    )
    user = auth.resurrect_account(
        users, recovery_records, record, 30, "x", "1.1.1.1", 1
    )
    auth.delete_user(users, user, recovery_records)
    assert auth.authenticate_deleted_account(
        recovery_records, "anna", "Strong#Pass1"
    ) is None


def test_login_warns_after_second_wrong_password(capsys, monkeypatch):
    users: dict = {}
    recovery_records: dict = {}
    auth.create_user(users, "Anna", 30, "x", "1.1.1.1", 1, "Strong#Pass1")
    monkeypatch.setattr("builtins.input", lambda _: "Anna")
    monkeypatch.setattr(cli.getpass, "getpass", lambda _: "wrong")

    assert cli.login(users, recovery_records) is None

    output = capsys.readouterr().out
    assert "one wrong password will delete this account" in output
    assert "Account deleted after 3 wrong passwords" in output
    assert "anna" not in users


def test_recovery_warns_after_second_wrong_password(capsys, monkeypatch):
    users: dict = {}
    recovery_records: dict = {}
    auth.create_user(users, "Anna", 30, "x", "1.1.1.1", 1, "Strong#Pass1")
    for _ in range(config.MAX_ATTEMPTS):
        auth.authenticate(users, recovery_records, "anna", "wrong")
    monkeypatch.setattr("builtins.input", lambda _: "Anna")
    monkeypatch.setattr(cli.getpass, "getpass", lambda _: "wrong")

    cli.resurrect_account(users, recovery_records, "en")
    capsys.readouterr()
    cli.resurrect_account(users, recovery_records, "en")

    assert "one wrong recovery password will permanently disable recovery" in capsys.readouterr().out


def test_corrupt_file_is_backed_up():
    config.USERS_FILE.write_text("{not json", encoding="utf-8")
    assert auth.load_users() == {}
    assert config.USERS_FILE.with_suffix(".corrupt").exists()


def test_old_records_without_new_fields_load():
    config.USERS_FILE.write_text(
        '{"a": {"name": "A", "age": 20, "location": "x", "ip": "1.1.1.1", "port": 1,'
        ' "salt": "00", "pw_hash": "00"}}', encoding="utf-8")
    assert auth.load_users()["a"].lang == "en"
