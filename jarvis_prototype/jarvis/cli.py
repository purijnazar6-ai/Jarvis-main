"""Interactive entry point: register / log in, then use the account menu or start B.U.T.L.E.R."""
from __future__ import annotations

import getpass
import logging
import platform  # noqa: F401  (kept for easy extension of the profile screen)
import re
import uuid

from . import auth, config, preferences
from .assistant import Session, handle
from .assistant.speech import (Speaker, VoiceUnavailable, listen_voice,
                               VoiceRecognitionError, is_voice_cancel, strip_wake_word,
                               voice_libs_installed)
from .auth import User
from .i18n import language_choices, normalize_language, set_lang, t

log = logging.getLogger(__name__)
EXIT_RX = re.compile(r"^(exit|quit|goodbye|bye|shut down|вихід|до побачення)\b", re.IGNORECASE)


# --------------------------------------------------------------------------- #
# Input helpers (each loops until the value is valid)
# --------------------------------------------------------------------------- #
def ask(prompt_key: str, validator=None) -> str:
    while True:
        value = input(t(prompt_key)).strip()
        if not value:
            print(t("empty"))
            continue
        err = validator(value) if validator else None
        if err:
            print(t(err))
            continue
        return value


def ask_age() -> int:
    value = ask("age", lambda v: None if v.isdigit() else "age_num")
    if int(value) < config.MIN_AGE:
        raise auth.Underage
    return int(value)


def ask_port() -> int:
    while True:
        port = int(ask("port", auth.validate_port))
        if auth.port_is_free(port):
            return port
        print(t("port_busy", p=port))


def ask_new_password(prompt_key: str = "pw") -> str:
    while True:
        pw = getpass.getpass(t(prompt_key))
        if err := auth.password_error(pw):
            print(t(err))
            continue
        if getpass.getpass(t("pw_repeat")) != pw:
            print(t("pw_mismatch"))
            continue
        return pw


def ask_lang() -> str:
    choice = input(f"{t('lang_ask')}[{language_choices()}] ").strip()
    return normalize_language(choice)


# --------------------------------------------------------------------------- #
# Account actions
# --------------------------------------------------------------------------- #
def register(
    users: dict[str, User],
    recovery_records: dict[str, auth.RecoveryRecord],
    lang: str,
) -> None:
    name = ask("name", auth.validate_name)
    if name.lower() in users or name.lower() in recovery_records:
        print(t("exists"))
        return
    try:
        age = ask_age()
    except auth.Underage:
        print(t("underage"))
        return
    ip = ask("ip", auth.validate_ip)
    location = ask("location")
    port = ask_port()
    password = ask_new_password()
    auth.create_user(
        users, name, age, location, ip, port, password, lang, recovery_records
    )
    auth.save_users(users)
    print(t("registered", n=name))


def login(
    users: dict[str, User], recovery_records: dict[str, auth.RecoveryRecord],
) -> User | None:
    for attempt in range(config.MAX_ATTEMPTS):
        name = input(t("login_user")).strip()
        password = getpass.getpass(t("login_pw"))
        key = name.lower()
        user_before_attempt = users.get(key)
        user = auth.authenticate(users, recovery_records, name, password)
        auth.save_users(users)  # failure counters / lockout are persisted
        auth.save_recovery_records(recovery_records)
        if user:
            set_lang(user.lang)
            print(t("login_ok", n=user.name))
            return user
        if user_before_attempt is not None and key not in users:
            record = recovery_records.get(key)
            print(t("account_deleted_recoverable" if record and record.recoverable
                    else "account_deleted_forever"))
            return None
        failures = user_before_attempt.failed if user_before_attempt else attempt + 1
        print(t("login_fail", left=max(0, config.MAX_ATTEMPTS - failures)))
        if user_before_attempt and failures == config.MAX_ATTEMPTS - 1:
            print(t("last_login_attempt"))
    return None


def resurrect_account(
    users: dict[str, User],
    recovery_records: dict[str, auth.RecoveryRecord],
    lang: str,
) -> User | None:
    name = input(t("recovery_user")).strip()
    password = getpass.getpass(t("recovery_pw"))
    record = auth.authenticate_deleted_account(recovery_records, name, password)
    auth.save_recovery_records(recovery_records)
    if record is None:
        key = name.lower()
        saved = recovery_records.get(key)
        if saved is not None and not saved.recoverable:
            print(t("account_deleted_forever"))
        else:
            failures = saved.failed if saved else 0
            print(t("recovery_fail", left=max(0, config.MAX_ATTEMPTS - failures)))
            if saved and failures == config.MAX_ATTEMPTS - 1:
                print(t("last_recovery_attempt"))
        return None

    try:
        age = ask_age()
    except auth.Underage:
        print(t("underage"))
        return None
    ip = ask("ip", auth.validate_ip)
    location = ask("location")
    port = ask_port()
    user = auth.resurrect_account(
        users, recovery_records, record, age, location, ip, port, lang
    )
    auth.save_users(users)
    auth.save_recovery_records(recovery_records)
    set_lang(user.lang)
    print(t("account_resurrected", n=user.name))
    return user


def change_password(user: User, users: dict[str, User]) -> None:
    if not auth.check_password(user, getpass.getpass(t("old_pw"))):
        print(t("pw_wrong"))
        return
    auth.set_password(user, ask_new_password("new_pw"))
    auth.save_users(users)
    log.info("Password changed: %s", user.name)
    print(t("pw_changed"))


def settings_menu(user: User, users: dict[str, User]) -> None:
    while True:
        print(t("settings"))
        choice = input(t("choose")).strip()
        if choice == "1":
            user.location = ask("location")
        elif choice == "2":
            user.ip = ask("ip", auth.validate_ip)
        elif choice == "3":
            user.port = ask_port()
        elif choice == "4":
            user.lang = ask_lang()
            set_lang(user.lang)
        elif choice == "5":
            return
        else:
            print(t("invalid_choice"))
            continue
        auth.save_users(users)
        print(t("saved"))


def delete_account(
    user: User,
    users: dict[str, User],
    recovery_records: dict[str, auth.RecoveryRecord],
) -> bool:
    if input(t("confirm_del")).strip().lower() != user.name.lower():
        print(t("cancelled"))
        return False
    notes = config.DATA_DIR / "notes" / f"{user.uid}.txt"
    notes.unlink(missing_ok=True)
    auth.delete_user(users, user, recovery_records)
    auth.save_users(users)
    auth.save_recovery_records(recovery_records)
    print(t("deleted"))
    return True


# --------------------------------------------------------------------------- #
# Assistant loop
# --------------------------------------------------------------------------- #
def run_assistant(user: User, voice: bool) -> None:
    if voice and not voice_libs_installed():
        print(t("voice_missing"))
        voice = False
    session = Session(user, Speaker(enabled=voice, lang=user.lang))
    session.speaker.say(t("online", n=user.name))
    try:
        while True:
            if voice:
                try:
                    heard = listen_voice(user.lang)
                except VoiceUnavailable:
                    print(t("voice_no_mic"))
                    voice = False
                    continue
                except VoiceRecognitionError:
                    print(t("voice_service_fail"))
                    continue
                if not heard:
                    continue
                text = strip_wake_word(heard)
                if text is None:
                    continue
                if not text:
                    session.speaker.say(t("yes"))
                    continue
                if is_voice_cancel(text):
                    session.speaker.say(t("cancelled"))
                    continue
                print(f"You: {text}")
            else:
                text = input("You: ").strip()
                if not text:
                    continue
            if EXIT_RX.match(text):
                session.speaker.say(t("goodbye"))
                break
            session.speaker.say(handle(text, session))
    except KeyboardInterrupt:
        print()
    finally:
        session.close()
        session.speaker.close()


def run_local_assistant(lang: str | None = None, *, online: bool = False) -> None:
    """Run built-in skills without an account; optionally enable AI and web access."""
    lang = normalize_language(lang or str(preferences.load()["language"]))
    set_lang(lang)
    user = User(
        name="Local user",
        age=0,
        location="local",
        ip="127.0.0.1",
        port=0,
        salt="",
        pw_hash="",
        lang=lang,
        uid=uuid.uuid4().hex[:12],
    )
    session = Session(user, Speaker(enabled=False, lang=lang), offline=not online)
    print(t("online_local" if online else "local_online"))
    try:
        while True:
            try:
                text = input("You: ").strip()
            except EOFError:
                break
            if not text:
                continue
            if EXIT_RX.match(text):
                print(t("goodbye"))
                break
            print(f"B.U.T.L.E.R.: {handle(text, session)}")
    except KeyboardInterrupt:
        print()
    finally:
        session.close()
        session.speaker.close()


def main_menu(
    user: User,
    users: dict[str, User],
    recovery_records: dict[str, auth.RecoveryRecord],
) -> None:
    while True:
        print(t("menu"))
        choice = input(t("choose")).strip()
        if choice == "1":
            run_assistant(user, voice=False)
        elif choice == "2":
            run_assistant(user, voice=True)
        elif choice == "3":
            print(t("profile", name=user.name, age=user.age, location=user.location,
                    ip=user.ip, port=user.port))
        elif choice == "4":
            change_password(user, users)
        elif choice == "5":
            settings_menu(user, users)
        elif choice == "6":
            if delete_account(user, users, recovery_records):
                return
        elif choice == "7":
            return
        else:
            print(t("invalid_choice"))


def main() -> None:
    config.setup_logging()
    try:
        lang = normalize_language(input(f"Language / Мова [{language_choices()}]: ").strip())
        set_lang(lang)
        users = auth.load_users()
        recovery_records = auth.load_recovery_records()
        while True:
            print(t("welcome"))
            choice = input(t("choose")).strip()
            if choice == "1":
                register(users, recovery_records, lang)
            elif choice == "2":
                if user := login(users, recovery_records):
                    main_menu(user, users, recovery_records)
                    set_lang(lang)
            elif choice == "4":
                if user := resurrect_account(users, recovery_records, lang):
                    main_menu(user, users, recovery_records)
                    set_lang(lang)
            elif choice == "3":
                print(t("bye"))
                return
            else:
                print(t("invalid_choice"))
    except (KeyboardInterrupt, EOFError):
        print()
