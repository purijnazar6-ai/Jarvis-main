"""Read-only local OS, SSH client, and IP-address information."""
from __future__ import annotations

import ipaddress
import os
import platform
import shutil
import stat
from pathlib import Path

MAX_IP_INPUT_LENGTH = 128
_PRIVATE_KEY_NAMES = ("id_rsa", "id_ecdsa", "id_ed25519", "id_dsa")
_PRIVATE_IPV4_NETWORKS = tuple(
    ipaddress.ip_network(network)
    for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
_UNIQUE_LOCAL_IPV6 = ipaddress.ip_network("fc00::/7")


def os_security_report() -> str:
    """Summarize local OS/runtime information without probing other systems."""
    operating_system = f"{platform.system()} {platform.release()}"
    if platform.system() == "Linux" and hasattr(platform, "freedesktop_os_release"):
        try:
            release = platform.freedesktop_os_release()
        except OSError:
            release = {}
        distribution = release.get("PRETTY_NAME")
        if distribution:
            operating_system = f"{distribution} ({operating_system})"
    lines = [
        "Local operating system information:",
        f"- OS: {operating_system}",
        f"- Platform: {platform.platform()}",
        f"- Architecture: {platform.machine() or 'unknown'}",
        f"- Python: {platform.python_version()}",
    ]
    if hasattr(os, "geteuid"):
        is_root = os.geteuid() == 0
        lines.append(
            "- Privileges: running as root; use a standard account for routine work."
            if is_root else "- Privileges: running as a standard user."
        )
    else:
        lines.append("- Privileges: check your OS account settings; status is unavailable here.")
    lines.append("This report reads local system information only; it makes no changes.")
    return "\n".join(lines)


def _permission_status(path: Path, *, directory: bool) -> str:
    try:
        metadata = path.lstat()
    except FileNotFoundError:
        return "not present"
    except OSError:
        return "could not be inspected"
    if stat.S_ISLNK(metadata.st_mode):
        return "review: symbolic link"
    if directory and not stat.S_ISDIR(metadata.st_mode):
        return "review: not a directory"
    if not directory and not stat.S_ISREG(metadata.st_mode):
        return "review: not a regular file"
    if os.name == "nt":
        return "present; verify access in Windows security settings"
    if hasattr(os, "geteuid") and metadata.st_uid != os.geteuid():
        return "review: owned by a different user"
    permissions = stat.S_IMODE(metadata.st_mode)
    if permissions & 0o077:
        return f"review: permissions {permissions:04o} allow group/other access"
    return f"private: permissions {permissions:04o}"


def _existing_path(path: Path) -> bool:
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return True


def ssh_security_report(home: Path | None = None) -> str:
    """Check local SSH client availability and common ~/.ssh permissions only."""
    ssh_home = (home or Path.home()) / ".ssh"
    lines = ["Local SSH client and file checks (no connection is attempted):"]
    client = shutil.which("ssh")
    lines.append(f"- SSH client: {'available' if client else 'not found on PATH'}")
    lines.append(f"- SSH directory: {_permission_status(ssh_home, directory=True)}")

    config_path = ssh_home / "config"
    lines.append(f"- Client config: {_permission_status(config_path, directory=False)}")

    private_keys = [ssh_home / name for name in _PRIVATE_KEY_NAMES]
    present_keys = [path for path in private_keys if _existing_path(path)]
    if not present_keys:
        lines.append("- Common private keys: none found (key contents are never read).")
    else:
        lines.append("- Common private key permissions:")
        lines.extend(
            f"  - {path.name}: {_permission_status(path, directory=False)}"
            for path in present_keys
        )

    lines.append(
        "These checks cover the local SSH client directory only, not remote access "
        "or an SSH server's configuration."
    )
    return "\n".join(lines)


def inspect_ip(value: str) -> str:
    """Explain one IP address or CIDR interface without making network requests."""
    candidate = value.strip()
    if not candidate or len(candidate) > MAX_IP_INPUT_LENGTH:
        raise ValueError("Enter one IP address, optionally followed by a CIDR prefix.")
    try:
        interface = ipaddress.ip_interface(candidate)
    except ValueError as exc:
        raise ValueError("Enter a valid IPv4/IPv6 address, optionally with a CIDR prefix.") from exc

    address = interface.ip
    classifications: list[str] = []
    if address.is_loopback:
        classifications.append("loopback")
    elif address.is_link_local:
        classifications.append("link-local")
    elif address.is_multicast:
        classifications.append("multicast")
    elif address.is_unspecified:
        classifications.append("unspecified")
    elif address.is_reserved:
        classifications.append("reserved/special-use")
    elif address.version == 4 and any(
        address in network for network in _PRIVATE_IPV4_NETWORKS
    ):
        classifications.append("private IPv4 (RFC 1918)")
    elif address.version == 6 and address in _UNIQUE_LOCAL_IPV6:
        classifications.append("unique-local IPv6 (ULA)")
    elif address.is_global:
        classifications.append("globally routable")
    else:
        classifications.append("non-global/special-use (not RFC 1918 private)")

    lines = [
        "IP address information (local classification; no lookup or connection):",
        f"- Address: {address}",
        f"- Version: IPv{address.version}",
        f"- Classification: {', '.join(classifications)}",
        f"- Network: {interface.network}",
        f"- Prefix length: /{interface.network.prefixlen}",
    ]
    if address.version == 4:
        network = interface.network
        prefix = network.prefixlen
        if prefix <= 30:
            lines.append(f"- Broadcast: {network.broadcast_address}")
            lines.append(f"- Usable host addresses: {network.num_addresses - 2}")
        elif prefix == 31:
            lines.append("- Broadcast: none (point-to-point /31 subnet)")
            lines.append("- Usable host addresses: 2")
        else:
            lines.append("- Broadcast: none (/32 single-address route)")
            lines.append("- Usable host addresses: 1")
    lines.append(
        "Classification is informational; routability and reachability depend on "
        "network policy and current registries."
    )
    return "\n".join(lines)
