"""Read-only, local checks for a small set of Linux security settings."""
from __future__ import annotations

import os
import platform
import stat
from dataclasses import dataclass
from pathlib import Path

from . import config


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str


def _read_integer(path: Path) -> int | None:
    try:
        return int(path.read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None


def security_checks(
    proc_root: Path = Path("/proc"),
    sys_root: Path = Path("/proc/sys"),
    effective_uid: int | None = None,
) -> tuple[Check, ...]:
    """Report a few local Linux defaults; never modifies or probes the host."""
    if platform.system() != "Linux":
        return (Check("Platform", "info", "Local checks currently support Linux only."),)

    checks: list[Check] = []
    uid = os.geteuid() if effective_uid is None else effective_uid
    checks.append(
        Check(
            "User privilege",
            "review" if uid == 0 else "ok",
            "Running as root; prefer a standard user for routine work."
            if uid == 0 else "Running as a non-root user.",
        )
    )

    aslr = _read_integer(sys_root / "kernel/randomize_va_space")
    checks.append(
        Check(
            "Address randomization",
            "ok" if aslr == 2 else "review" if aslr is not None else "unknown",
            "Full ASLR is enabled." if aslr == 2 else
            f"Setting is {aslr}; review the system policy." if aslr is not None else
            "Could not read the kernel setting.",
        )
    )

    dmesg = _read_integer(sys_root / "kernel/dmesg_restrict")
    checks.append(
        Check(
            "Kernel log access",
            "ok" if dmesg == 1 else "review" if dmesg is not None else "unknown",
            "Unprivileged kernel log access is restricted." if dmesg == 1 else
            "Unprivileged kernel log access is not restricted; review the system policy."
            if dmesg is not None else "Could not read the kernel setting.",
        )
    )

    ptrace = _read_integer(sys_root / "kernel/yama/ptrace_scope")
    if ptrace is not None:
        checks.append(
            Check(
                "Process tracing",
                "ok" if ptrace > 0 else "review",
                "Restricted by the kernel." if ptrace > 0 else
                "Unrestricted; review whether this is appropriate for this machine.",
            )
        )
    elif not (proc_root / "sys/kernel/yama/ptrace_scope").exists():
        checks.append(
            Check("Process tracing", "unknown", "Kernel setting is unavailable or unsupported.")
        )
    else:
        checks.append(
            Check("Process tracing", "unknown", "Could not read the kernel setting.")
        )

    sensitive_paths = (
        config.DATA_DIR,
        config.USERS_FILE,
        config.RECOVERY_FILE,
        config.AI_KEY_FILE,
        config.DATA_DIR / "memory",
        config.DATA_DIR / "knowledge",
    )
    exposed: list[str] = []
    for path in sensitive_paths:
        try:
            metadata = path.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            exposed.append(path.name)
            continue
        if stat.S_ISLNK(metadata.st_mode) or metadata.st_mode & 0o077:
            exposed.append(path.name)
    checks.append(
        Check(
            "Local data permissions",
            "review" if exposed else "ok",
            "Review owner-only access for: " + ", ".join(exposed)
            if exposed else "Sensitive local data is private or has not been created.",
        )
    )

    return tuple(checks)


def format_security_checks(checks: tuple[Check, ...]) -> str:
    lines = ["Read-only local checks (no changes or network scans):"]
    lines.extend(f"- [{check.status.upper()}] {check.name}: {check.detail}" for check in checks)
    lines.append(
        "This is a small baseline check, not a full security audit; it does not check "
        "updates, firewall rules, installed software, or vulnerabilities."
    )
    return "\n".join(lines)
