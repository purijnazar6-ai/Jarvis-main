"""Local system metrics from Linux procfs/sysfs and Python's standard library."""
from __future__ import annotations

import os
import platform
import shutil
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SystemSnapshot:
    cpu_percent: float | None
    memory_percent: float | None
    memory_used_bytes: int | None
    memory_total_bytes: int | None
    disk_percent: float
    disk_used_bytes: int
    disk_total_bytes: int
    network_receive_bytes_per_second: float | None
    network_send_bytes_per_second: float | None
    uptime_seconds: float | None
    cpu_temperature_c: float | None = None
    gpu_temperature_c: float | None = None


class SystemMonitor:
    """Sample CPU, memory, disk, network rates, and uptime without extra packages."""

    def __init__(
        self,
        proc_root: Path = Path("/proc"),
        disk_path: Path = Path("/"),
    ) -> None:
        self.proc_root = proc_root
        self.disk_path = disk_path
        self._linux = platform.system() == "Linux"
        self._last_cpu = self._read_cpu_times() if self._linux else None
        self._last_network = self._read_network_bytes() if self._linux else None
        self._last_sample_at = time.monotonic()
        self._last_temperature_sample_at = 0.0
        self._cpu_temperature_c: float | None = None
        self._gpu_temperature_c: float | None = None

    def sample(self) -> SystemSnapshot:
        now = time.monotonic()
        cpu_times = self._read_cpu_times() if self._linux else None
        cpu_percent = self._cpu_percent(self._last_cpu, cpu_times)
        if cpu_times is not None:
            self._last_cpu = cpu_times

        network_bytes = self._read_network_bytes() if self._linux else None
        elapsed = now - self._last_sample_at
        receive_rate, send_rate = self._network_rates(
            self._last_network, network_bytes, elapsed,
        )
        if network_bytes is not None:
            self._last_network = network_bytes
        self._last_sample_at = now

        memory_total, memory_available = self._read_memory() if self._linux else (None, None)
        if memory_total and memory_available is not None:
            memory_used = memory_total - memory_available
            memory_percent = memory_used / memory_total * 100
        else:
            memory_used, memory_percent = None, None

        disk = shutil.disk_usage(self.disk_path)
        uptime = self._read_uptime() if self._linux else None
        if self._linux and now - self._last_temperature_sample_at >= 5:
            self._cpu_temperature_c, self._gpu_temperature_c = self._read_temperatures()
            self._last_temperature_sample_at = now
        return SystemSnapshot(
            cpu_percent=cpu_percent,
            memory_percent=memory_percent,
            memory_used_bytes=memory_used,
            memory_total_bytes=memory_total,
            disk_percent=disk.used / disk.total * 100 if disk.total else 0.0,
            disk_used_bytes=disk.used,
            disk_total_bytes=disk.total,
            network_receive_bytes_per_second=receive_rate,
            network_send_bytes_per_second=send_rate,
            uptime_seconds=uptime,
            cpu_temperature_c=self._cpu_temperature_c,
            gpu_temperature_c=self._gpu_temperature_c,
        )

    @staticmethod
    def _temperature_value(path: Path) -> float | None:
        try:
            value = float(path.read_text(encoding="ascii").strip())
        except (OSError, ValueError):
            return None
        # Linux hwmon and thermal sysfs normally report millidegrees Celsius.
        temperature = value / 1000 if abs(value) > 1000 else value
        return temperature if -20 <= temperature <= 150 else None

    @classmethod
    def _hwmon_temperature_values(cls) -> tuple[list[float], list[float]]:
        cpu_values: list[float] = []
        gpu_values: list[float] = []
        for device in Path("/sys/class/hwmon").glob("hwmon*"):
            try:
                name = (device / "name").read_text(encoding="ascii").strip().lower()
            except OSError:
                name = ""
            for input_path in device.glob("temp*_input"):
                value = cls._temperature_value(input_path)
                if value is None:
                    continue
                prefix = input_path.name.removesuffix("_input")
                try:
                    label = (device / f"{prefix}_label").read_text(encoding="ascii").strip().lower()
                except OSError:
                    label = ""
                identity = f"{name} {label}"
                if any(token in identity for token in (
                    "amdgpu", "nouveau", "nvidia", "i915", "xe", "gpu",
                )):
                    gpu_values.append(value)
                elif any(token in identity for token in (
                    "cpu", "core", "package", "tctl", "tdie", "coretemp", "k10temp", "zenpower",
                )):
                    cpu_values.append(value)
        return cpu_values, gpu_values

    @classmethod
    def _read_cpu_temperature(cls) -> float | None:
        cpu_values, _ = cls._hwmon_temperature_values()
        for zone in Path("/sys/class/thermal").glob("thermal_zone*"):
            try:
                zone_type = (zone / "type").read_text(encoding="ascii").strip().lower()
            except OSError:
                continue
            if "cpu" in zone_type or "x86_pkg" in zone_type:
                value = cls._temperature_value(zone / "temp")
                if value is not None:
                    cpu_values.append(value)
        return max(cpu_values) if cpu_values else None

    @classmethod
    def _read_gpu_temperature(cls) -> float | None:
        _, gpu_values = cls._hwmon_temperature_values()
        return max(gpu_values) if gpu_values else None

    @classmethod
    def _read_temperatures(cls) -> tuple[float | None, float | None]:
        """Read all temperature sensors in one sysfs traversal."""
        cpu_values, gpu_values = cls._hwmon_temperature_values()
        for zone in Path("/sys/class/thermal").glob("thermal_zone*"):
            try:
                zone_type = (zone / "type").read_text(encoding="ascii").strip().lower()
            except OSError:
                continue
            if "cpu" in zone_type or "x86_pkg" in zone_type:
                value = cls._temperature_value(zone / "temp")
                if value is not None:
                    cpu_values.append(value)
        return (
            max(cpu_values) if cpu_values else None,
            max(gpu_values) if gpu_values else None,
        )

    def _read_cpu_times(self) -> tuple[int, int] | None:
        try:
            lines = (self.proc_root / "stat").read_text(encoding="ascii").splitlines()
            if not lines:
                return None
            first_line = lines[0]
            fields = first_line.split()
            if fields[0] != "cpu" or len(fields) < 5:
                return None
            counters = [int(value) for value in fields[1:]]
            total = sum(counters[:8])
            idle = counters[3] + (counters[4] if len(counters) > 4 else 0)
            return total, idle
        except FileNotFoundError:
            return None

    @staticmethod
    def _cpu_percent(
        previous: tuple[int, int] | None,
        current: tuple[int, int] | None,
    ) -> float | None:
        if previous is None or current is None:
            return None
        total_delta = current[0] - previous[0]
        idle_delta = current[1] - previous[1]
        if total_delta <= 0 or idle_delta < 0:
            return None
        return max(0.0, min(100.0, (total_delta - idle_delta) / total_delta * 100))

    def _read_memory(self) -> tuple[int | None, int | None]:
        try:
            values: dict[str, int] = {}
            for line in (self.proc_root / "meminfo").read_text(encoding="ascii").splitlines():
                key, raw_value = line.split(":", maxsplit=1)
                parts = raw_value.split()
                if key in {"MemTotal", "MemAvailable", "MemFree", "Buffers", "Cached"}:
                    values[key] = int(parts[0]) * 1024
        except FileNotFoundError:
            return None, None

        total = values.get("MemTotal")
        available = values.get("MemAvailable")
        if available is None and total is not None:
            available = sum(values.get(key, 0) for key in ("MemFree", "Buffers", "Cached"))
        return total, available

    def _read_network_bytes(self) -> tuple[int, int] | None:
        try:
            lines = (self.proc_root / "net/dev").read_text(encoding="ascii").splitlines()
        except FileNotFoundError:
            return None

        received = sent = 0
        found_interface = False
        for line in lines[2:]:
            interface, separator, raw_counters = line.partition(":")
            if not separator or interface.strip() == "lo":
                continue
            counters = raw_counters.split()
            if len(counters) < 9:
                continue
            received += int(counters[0])
            sent += int(counters[8])
            found_interface = True
        return (received, sent) if found_interface else None

    @staticmethod
    def _network_rates(
        previous: tuple[int, int] | None,
        current: tuple[int, int] | None,
        elapsed: float,
    ) -> tuple[float | None, float | None]:
        if previous is None or current is None or elapsed <= 0:
            return None, None
        received_delta = current[0] - previous[0]
        sent_delta = current[1] - previous[1]
        if received_delta < 0 or sent_delta < 0:
            return None, None
        return received_delta / elapsed, sent_delta / elapsed

    def _read_uptime(self) -> float | None:
        try:
            return float((self.proc_root / "uptime").read_text(encoding="ascii").split()[0])
        except FileNotFoundError:
            return None


def format_bytes(size: int | float | None) -> str:
    if size is None:
        return "—"
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def format_rate(rate: float | None) -> str:
    return f"{format_bytes(rate)}/s" if rate is not None else "—"


def format_temperature(temperature_c: float | None) -> str:
    return f"{temperature_c:.0f} °C" if temperature_c is not None else "N/A"


def format_uptime(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    total_minutes = int(seconds // 60)
    days, remaining_minutes = divmod(total_minutes, 24 * 60)
    hours, minutes = divmod(remaining_minutes, 60)
    if days:
        return f"{days}d {hours}h {minutes}m"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def processor_count() -> int:
    return os.cpu_count() or 1
