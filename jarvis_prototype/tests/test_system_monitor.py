"""Tests for dependency-free local system monitoring."""
from __future__ import annotations

import tempfile
import unittest
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jarvis.system_monitor import (
    SystemMonitor,
    format_bytes,
    format_rate,
    format_uptime,
)


class SystemMonitorTests(unittest.TestCase):
    def _write_proc_files(
        self, proc_root: Path, cpu: str, receive: int, sent: int,
    ) -> None:
        (proc_root / "stat").write_text(f"cpu {cpu}\n", encoding="ascii")
        (proc_root / "meminfo").write_text(
            "MemTotal: 1000 kB\nMemAvailable: 250 kB\n", encoding="ascii",
        )
        (proc_root / "uptime").write_text("123456.0 0.0\n", encoding="ascii")
        network_dir = proc_root / "net"
        network_dir.mkdir(exist_ok=True)
        (network_dir / "dev").write_text(
            "Inter-| Receive | Transmit\n"
            " face |bytes packets errs drop fifo frame compressed multicast|bytes packets\n"
            f" eth0: {receive} 10 0 0 0 0 0 0 {sent} 10 0 0 0 0 0 0\n",
            encoding="ascii",
        )

    def test_linux_metrics_and_network_rates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            proc_root = root / "proc"
            proc_root.mkdir()
            self._write_proc_files(proc_root, "100 0 0 900 0", 1000, 2000)
            with (
                patch("jarvis.system_monitor.platform.system", return_value="Linux"),
                patch("jarvis.system_monitor.time.monotonic", side_effect=(100.0, 102.0)),
                patch(
                    "jarvis.system_monitor.shutil.disk_usage",
                    return_value=SimpleNamespace(total=1000, used=600, free=400),
                ),
            ):
                monitor = SystemMonitor(proc_root, root)
                self._write_proc_files(proc_root, "130 0 0 970 0", 1500, 2400)
                snapshot = monitor.sample()

            self.assertEqual(snapshot.cpu_percent, 30)
            self.assertEqual(snapshot.memory_percent, 75)
            self.assertEqual(snapshot.memory_used_bytes, 750 * 1024)
            self.assertEqual(snapshot.disk_percent, 60)
            self.assertEqual(snapshot.network_receive_bytes_per_second, 250)
            self.assertEqual(snapshot.network_send_bytes_per_second, 200)
            self.assertEqual(snapshot.uptime_seconds, 123456)

    def test_missing_procfs_keeps_disk_metrics_available(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch("jarvis.system_monitor.platform.system", return_value="Windows"),
                patch(
                    "jarvis.system_monitor.shutil.disk_usage",
                    return_value=SimpleNamespace(total=1000, used=600, free=400),
                ),
            ):
                snapshot = SystemMonitor(Path(directory), Path(directory)).sample()

        self.assertIsNone(snapshot.cpu_percent)
        self.assertIsNone(snapshot.memory_percent)
        self.assertIsNone(snapshot.network_receive_bytes_per_second)
        self.assertEqual(snapshot.disk_percent, 60)

    def test_formatters_handle_unavailable_values(self) -> None:
        self.assertEqual(format_bytes(None), "—")
        self.assertEqual(format_bytes(1024), "1.0 KB")
        self.assertEqual(format_rate(None), "—")
        self.assertEqual(format_uptime(None), "—")
        self.assertEqual(format_uptime(98765), "1d 3h 26m")


if __name__ == "__main__":
    unittest.main()
