from __future__ import annotations

import io
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jarvis.assistant import Session, handle
from jarvis.assistant.skills import _cpu_model
from jarvis.assistant.speech import Speaker
from jarvis.host_audit import format_security_checks, security_checks
from jarvis.gui import LocalJarvisApp
from jarvis.i18n import set_lang
from jarvis.network_security import analyze_suricata_eve, normalize_ioc


def test_ioc_normalization_accepts_ips_and_dns_names():
    assert normalize_ioc(" 2001:0db8::1 ") == "2001:db8::1"
    assert normalize_ioc("Example.COM.") == "example.com"


def test_suricata_eve_summary_matches_iocs_locally(tmp_path):
    eve_log = tmp_path / "eve.json"
    eve_log.write_text(
        "\n".join((
            json.dumps({
                "timestamp": "2026-11-30T12:00:00Z",
                "event_type": "flow",
                "src_ip": "192.0.2.10",
                "dest_ip": "203.0.113.8",
                "proto": "TCP",
                "flow": {"proto": "TCP"},
            }),
            json.dumps({
                "timestamp": "2026-11-30T12:00:01Z",
                "event_type": "tls",
                "proto": "TCP",
                "tls": {"sni": "sub.bad.example"},
            }),
            json.dumps({
                "event_type": "dns",
                "dns": {"rrname": "unrelated.example"},
            }),
        )) + "\n",
        encoding="utf-8",
    )

    summary = analyze_suricata_eve(eve_log, ["203.0.113.8", "bad.example"])

    assert summary.events_seen == 3
    assert summary.flow_events == 1
    assert summary.protocols == {"TCP": 1}
    assert [match.indicator for match in summary.matches] == [
        "203.0.113.8",
        "bad.example",
    ]


def test_suricata_eve_rejects_malformed_json(tmp_path):
    eve_log = tmp_path / "eve.json"
    eve_log.write_text('{"event_type": "flow"}\nnot-json\n', encoding="utf-8")

    try:
        analyze_suricata_eve(eve_log, [])
    except ValueError as exc:
        assert "line 2" in str(exc)
    else:
        raise AssertionError("malformed EVE input should be rejected")


def test_removed_learning_help_prompts_are_not_local_commands(user):
    set_lang("en")
    session = Session(user, Speaker(enabled=False), offline=True)

    for prompt in ("cybersecurity help", "pentest help", "Kali Linux", "gaming help"):
        assert "cloud AI is disabled" in handle(prompt, session)


def test_computer_specs_report_kali_and_hardware(user, monkeypatch):
    set_lang("en")
    monkeypatch.setattr("jarvis.assistant.skills.platform.system", lambda: "Linux")
    monkeypatch.setattr("jarvis.assistant.skills.platform.release", lambda: "test-kernel")
    monkeypatch.setattr(
        "jarvis.assistant.skills.platform.freedesktop_os_release",
        lambda: {"PRETTY_NAME": "Kali GNU/Linux"},
    )
    monkeypatch.setattr("jarvis.assistant.skills.platform.machine", lambda: "x86_64")
    monkeypatch.setattr("jarvis.assistant.skills.platform.processor", lambda: "Test CPU")
    monkeypatch.setattr("jarvis.assistant.skills.processor_count", lambda: 8)
    monkeypatch.setattr(
        "jarvis.assistant.skills.SystemMonitor.sample",
        lambda _monitor: SimpleNamespace(
            memory_total_bytes=16 * 1024**3,
            disk_total_bytes=512 * 1024**3,
        ),
    )

    reply = handle("pc characteristics", Session(user, Speaker(enabled=False)))

    assert "Kali GNU/Linux" in reply
    assert "x86_64" in reply
    assert "Test CPU" in reply
    assert "8 logical cores" in reply
    assert "16.0 GB" in reply
    assert "512.0 GB" in reply


def test_cpu_model_skips_linux_processor_index(monkeypatch):
    monkeypatch.setattr("jarvis.assistant.skills.platform.processor", lambda: "")
    monkeypatch.setattr("jarvis.assistant.skills.platform.system", lambda: "Linux")
    with patch(
        "jarvis.assistant.skills.Path.read_text",
        return_value="processor : 0\nmodel name : Example CPU\n",
    ):
        assert _cpu_model() == "Example CPU"


def test_cybersecurity_ai_prompt_sets_authorized_scope(user, monkeypatch):
    from jarvis.assistant.ai import ask

    session = Session(user, Speaker(enabled=False))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-real-secret")
    response = io.BytesIO(
        b'{"content":[{"type":"text","text":"Use a local lab."}]}'
    )

    with patch("jarvis.assistant.ai.urllib.request.urlopen", return_value=response) as urlopen:
        ask("How do I learn cybersecurity?", session)

    system_prompt = json.loads(urlopen.call_args.args[0].data)["system"]
    assert "authorized, isolated labs" in system_prompt
    assert "without permission" in system_prompt


def test_local_mode_never_uses_cloud_or_internet_commands(user, monkeypatch):
    session = Session(user, Speaker(enabled=False), offline=True)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-a-real-secret")

    with (
        patch("jarvis.assistant.ai.ask") as ai_ask,
        patch("jarvis.assistant.skills.webbrowser.open") as open_browser,
        patch("jarvis.assistant.skills.urllib.request.urlopen") as urlopen,
    ):
        assert "cloud AI is disabled" in handle("tell me a joke", session)
        assert "disabled in local mode" in handle("search cats", session)
        assert "disabled in local mode" in handle("open google", session)
        assert "disabled in local mode" in handle("weather in Paris", session)

    ai_ask.assert_not_called()
    open_browser.assert_not_called()
    urlopen.assert_not_called()


def test_security_check_reports_local_read_only_settings(tmp_path, monkeypatch):
    sys_root = tmp_path / "sys"
    (sys_root / "kernel/yama").mkdir(parents=True)
    (sys_root / "kernel/randomize_va_space").write_text("2", encoding="ascii")
    (sys_root / "kernel/dmesg_restrict").write_text("1", encoding="ascii")
    (sys_root / "kernel/yama/ptrace_scope").write_text("1", encoding="ascii")
    monkeypatch.setattr("jarvis.host_audit.platform.system", lambda: "Linux")

    checks = security_checks(
        proc_root=tmp_path / "proc",
        sys_root=sys_root,
        effective_uid=1000,
    )

    assert [check.status for check in checks] == ["ok", "ok", "ok", "ok", "ok"]
    report = format_security_checks(checks)
    assert "Read-only local checks" in report
    assert "Local data permissions" in report
    assert "does not check updates" in report


def test_security_check_flags_root_and_unrestricted_aslr(tmp_path, monkeypatch):
    sys_root = tmp_path / "sys"
    (sys_root / "kernel").mkdir(parents=True)
    (sys_root / "kernel/randomize_va_space").write_text("0", encoding="ascii")
    (sys_root / "kernel/dmesg_restrict").write_text("0", encoding="ascii")
    monkeypatch.setattr("jarvis.host_audit.platform.system", lambda: "Linux")

    checks = security_checks(
        proc_root=tmp_path / "proc",
        sys_root=sys_root,
        effective_uid=0,
    )

    assert [check.status for check in checks[:3]] == ["review", "review", "review"]
    assert checks[3].status == "unknown"


def test_security_check_flags_exposed_private_data(tmp_path, monkeypatch):
    import stat

    data_dir = tmp_path / "data"
    data_dir.mkdir(mode=0o755)
    user_file = data_dir / "users.json"
    user_file.write_text("{}", encoding="utf-8")
    user_file.chmod(0o644)
    monkeypatch.setattr("jarvis.host_audit.platform.system", lambda: "Linux")
    monkeypatch.setattr("jarvis.host_audit.config.DATA_DIR", data_dir)
    monkeypatch.setattr("jarvis.host_audit.config.USERS_FILE", user_file)
    monkeypatch.setattr("jarvis.host_audit.config.RECOVERY_FILE", data_dir / "deleted.json")
    monkeypatch.setattr("jarvis.host_audit.config.AI_KEY_FILE", data_dir / "api-key")

    checks = security_checks(
        proc_root=tmp_path / "proc",
        sys_root=tmp_path / "sys",
        effective_uid=1000,
    )
    permission_check = next(item for item in checks if item.name == "Local data permissions")
    assert permission_check.status == "review"
    assert "users.json" in permission_check.detail
    assert stat.S_IMODE(user_file.stat().st_mode) == 0o644


def test_document_extraction_rejects_high_expansion_archive(tmp_path):
    document = tmp_path / "large-expansion.docx"
    with zipfile.ZipFile(document, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"a" * (10 * 1024 * 1024 + 1))

    assert document.stat().st_size < 10 * 1024 * 1024
    try:
        LocalJarvisApp._extract_file_text(document)
    except ValueError as exc:
        assert "expands beyond" in str(exc)
    else:
        raise AssertionError("expanded document should have been rejected")
