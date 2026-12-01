from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jarvis.assistant import Session, handle
from jarvis.assistant.speech import Speaker
from jarvis.local_security import inspect_ip, os_security_report, ssh_security_report


def test_ip_inspection_explains_subnet_and_ipv6():
    ipv4 = inspect_ip("192.168.1.10/24")
    assert "Address: 192.168.1.10" in ipv4
    assert "Classification: private IPv4 (RFC 1918)" in ipv4
    assert "Network: 192.168.1.0/24" in ipv4
    assert "Broadcast: 192.168.1.255" in ipv4
    assert "Usable host addresses: 254" in ipv4

    ipv6 = inspect_ip("2001:4860:4860::8888/64")
    assert "Address: 2001:4860:4860::8888" in ipv6
    assert "Version: IPv6" in ipv6
    assert "Network: 2001:4860:4860::/64" in ipv6
    assert "Broadcast:" not in ipv6
    assert "globally routable" in ipv6


def test_ip_inspection_distinguishes_special_and_small_networks():
    documentation_ip = inspect_ip("203.0.113.14")
    assert "non-global/special-use (not RFC 1918 private)" in documentation_ip

    unique_local = inspect_ip("fd12:3456::1")
    assert "unique-local IPv6 (ULA)" in unique_local

    point_to_point = inspect_ip("192.0.2.0/31")
    assert "Broadcast: none (point-to-point /31 subnet)" in point_to_point
    assert "Usable host addresses: 2" in point_to_point

    single_host = inspect_ip("192.0.2.10/32")
    assert "Broadcast: none (/32 single-address route)" in single_host
    assert "Usable host addresses: 1" in single_host


def test_ip_inspection_rejects_invalid_or_oversized_input():
    for candidate in ("not-an-ip", "192.0.2.1/99", "x" * 129):
        try:
            inspect_ip(candidate)
        except ValueError:
            pass
        else:
            raise AssertionError(f"invalid IP input accepted: {candidate!r}")


def test_os_report_is_local_and_includes_platform():
    report = os_security_report()
    assert "Local operating system information:" in report
    assert "- OS:" in report
    assert "no changes" in report


def test_os_report_includes_linux_distribution_when_available(monkeypatch):
    monkeypatch.setattr("jarvis.local_security.platform.system", lambda: "Linux")
    monkeypatch.setattr("jarvis.local_security.platform.release", lambda: "test-kernel")
    monkeypatch.setattr(
        "jarvis.local_security.platform.freedesktop_os_release",
        lambda: {"PRETTY_NAME": "Test Linux"},
    )
    assert "Test Linux (Linux test-kernel)" in os_security_report()


def test_ssh_report_checks_permissions_without_reading_key(tmp_path):
    ssh_home = tmp_path / ".ssh"
    ssh_home.mkdir(mode=0o700)
    config = ssh_home / "config"
    config.write_text("Host example\n  IdentityFile ~/.ssh/id_ed25519\n", encoding="utf-8")
    private_key = ssh_home / "id_ed25519"
    private_key.write_text("never read", encoding="utf-8")
    if os.name != "nt":
        ssh_home.chmod(0o700)
        config.chmod(0o600)
        private_key.chmod(0o644)

    with patch("jarvis.local_security.shutil.which", return_value="/usr/bin/ssh"):
        report = ssh_security_report(tmp_path)

    assert "SSH client: available" in report
    assert "config: private" in report
    assert "id_ed25519: review" in report
    assert "no connection is attempted" in report
    assert "never read" not in report


def test_ssh_report_flags_files_owned_by_another_user(tmp_path):
    ssh_home = tmp_path / ".ssh"
    ssh_home.mkdir(mode=0o700)
    if os.name == "nt":
        return
    with patch("jarvis.local_security.os.geteuid", return_value=os.geteuid() + 1):
        report = ssh_security_report(tmp_path)
    assert "SSH directory: review: owned by a different user" in report


def test_ssh_report_detects_dangling_key_symlink_and_missing_client(tmp_path):
    ssh_home = tmp_path / ".ssh"
    ssh_home.mkdir()
    (ssh_home / "id_rsa").symlink_to(ssh_home / "missing-key")

    with patch("jarvis.local_security.shutil.which", return_value=None):
        report = ssh_security_report(tmp_path)

    assert "SSH client: not found on PATH" in report
    assert "id_rsa: review: symbolic link" in report
    assert "remote access" in report


def test_os_ssh_and_ip_commands_work_through_assistant(user):
    session = Session(user, Speaker(enabled=False))
    assert "Local operating system information" in handle("os security", session)
    assert "Local SSH client and file checks" in handle("ssh security", session)
    assert "Network: 203.0.113.0/24" in handle("ip info 203.0.113.14/24", session)
    assert "Could not inspect IP address" in handle("ip info invalid-address", session)
