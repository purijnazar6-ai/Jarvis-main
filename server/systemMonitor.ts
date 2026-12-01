import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export interface SystemSnapshot {
  cpu_percent: number | null;
  memory_percent: number | null;
  memory_used_bytes: number | null;
  memory_total_bytes: number | null;
  disk_percent: number;
  disk_used_bytes: number;
  disk_total_bytes: number;
  network_receive_bytes_per_second: number | null;
  network_send_bytes_per_second: number | null;
  uptime_seconds: number | null;
  cpu_temperature_c: number | null;
  gpu_temperature_c: number | null;
  os_label: string;
  architecture: string;
  cpu_model: string;
  cores: number;
  node_version: string;
}

class SystemMonitor {
  private lastCpu: [number, number] | null = null;
  private lastNet: [number, number] | null = null;
  private lastSampleAt = Date.now();
  private lastTempAt = 0;
  private cpuTemp: number | null = null;
  private gpuTemp: number | null = null;

  constructor() {
    if (process.platform === 'linux') {
      this.lastCpu = this.readCpuTimes();
      this.lastNet = this.readNetworkBytes();
    }
  }

  private readCpuTimes(): [number, number] | null {
    try {
      const firstLine = fs.readFileSync('/proc/stat', 'ascii').split('\n')[0] ?? '';
      const fields = firstLine.trim().split(/\s+/);
      if (fields[0] !== 'cpu' || fields.length < 5) return null;
      const counters = fields.slice(1).map((v) => parseInt(v, 10) || 0);
      const total = counters.slice(0, 8).reduce((a, b) => a + b, 0);
      const idle = counters[3] + (counters[4] ?? 0);
      return [total, idle];
    } catch {
      return null;
    }
  }

  private readMemory(): [number | null, number | null] {
    if (process.platform === 'linux') {
      try {
        const lines = fs.readFileSync('/proc/meminfo', 'ascii').split('\n');
        const map: Record<string, number> = {};
        for (const line of lines) {
          const [key, rest] = line.split(':');
          if (!rest) continue;
          const k = key.trim();
          if (['MemTotal', 'MemAvailable', 'MemFree', 'Buffers', 'Cached'].includes(k)) {
            const kb = parseInt(rest.trim().split(/\s+/)[0] ?? '0', 10);
            map[k] = kb * 1024;
          }
        }
        const total = map.MemTotal ?? null;
        let available = map.MemAvailable ?? null;
        if (available === null && total !== null) {
          available = (map.MemFree ?? 0) + (map.Buffers ?? 0) + (map.Cached ?? 0);
        }
        return [total, available];
      } catch {
        // fallback below
      }
    }
    return [os.totalmem(), os.freemem()];
  }

  private readNetworkBytes(): [number, number] | null {
    try {
      const lines = fs.readFileSync('/proc/net/dev', 'ascii').split('\n').slice(2);
      let rx = 0;
      let tx = 0;
      let found = false;
      for (const line of lines) {
        const idx = line.indexOf(':');
        if (idx === -1) continue;
        const iface = line.slice(0, idx).trim();
        if (iface === 'lo') continue;
        const cols = line.slice(idx + 1).trim().split(/\s+/);
        if (cols.length < 9) continue;
        rx += parseInt(cols[0], 10) || 0;
        tx += parseInt(cols[8], 10) || 0;
        found = true;
      }
      return found ? [rx, tx] : null;
    } catch {
      return null;
    }
  }

  private readTemperatureValue(filePath: string): number | null {
    try {
      const raw = parseFloat(fs.readFileSync(filePath, 'ascii').trim());
      if (Number.isNaN(raw)) return null;
      const temp = Math.abs(raw) > 1000 ? raw / 1000 : raw;
      return temp >= -20 && temp <= 150 ? temp : null;
    } catch {
      return null;
    }
  }

  private readTemperatures(): [number | null, number | null] {
    const cpuVals: number[] = [];
    const gpuVals: number[] = [];
    try {
      for (const entry of fs.readdirSync('/sys/class/hwmon')) {
        if (!entry.startsWith('hwmon')) continue;
        const devDir = path.join('/sys/class/hwmon', entry);
        let name = '';
        try {
          name = fs.readFileSync(path.join(devDir, 'name'), 'ascii').trim().toLowerCase();
        } catch {
          name = '';
        }
        for (const f of fs.readdirSync(devDir)) {
          if (!f.startsWith('temp') || !f.endsWith('_input')) continue;
          const val = this.readTemperatureValue(path.join(devDir, f));
          if (val === null) continue;
          const prefix = f.slice(0, -'_input'.length);
          let label = '';
          try {
            label = fs.readFileSync(path.join(devDir, `${prefix}_label`), 'ascii').trim().toLowerCase();
          } catch {
            label = '';
          }
          const identity = `${name} ${label}`;
          if (['amdgpu', 'nouveau', 'nvidia', 'i915', 'xe', 'gpu'].some((t) => identity.includes(t))) {
            gpuVals.push(val);
          } else if (['cpu', 'core', 'package', 'tctl', 'tdie', 'coretemp', 'k10temp', 'zenpower'].some((t) => identity.includes(t))) {
            cpuVals.push(val);
          }
        }
      }
    } catch {
      // ignore missing hwmon
    }

    try {
      for (const entry of fs.readdirSync('/sys/class/thermal')) {
        if (!entry.startsWith('thermal_zone')) continue;
        const zoneDir = path.join('/sys/class/thermal', entry);
        try {
          const ztype = fs.readFileSync(path.join(zoneDir, 'type'), 'ascii').trim().toLowerCase();
          if (ztype.includes('cpu') || ztype.includes('x86_pkg')) {
            const val = this.readTemperatureValue(path.join(zoneDir, 'temp'));
            if (val !== null) cpuVals.push(val);
          }
        } catch {
          // ignore
        }
      }
    } catch {
      // ignore
    }

    return [
      cpuVals.length ? Math.max(...cpuVals) : null,
      gpuVals.length ? Math.max(...gpuVals) : null,
    ];
  }

  private readDisk(): { total: number; used: number; percent: number } {
    try {
      const stat = fs.statfsSync('/');
      const total = stat.blocks * stat.bsize;
      const avail = stat.bavail * stat.bsize;
      const used = Math.max(0, total - avail);
      return {
        total,
        used,
        percent: total > 0 ? (used / total) * 100 : 0,
      };
    } catch {
      return { total: 0, used: 0, percent: 0 };
    }
  }

  public sample(): SystemSnapshot {
    const now = Date.now();
    const elapsedSec = (now - this.lastSampleAt) / 1000;

    let cpuPercent: number | null = null;
    if (process.platform === 'linux') {
      const currentCpu = this.readCpuTimes();
      if (this.lastCpu && currentCpu) {
        const totalDelta = currentCpu[0] - this.lastCpu[0];
        const idleDelta = currentCpu[1] - this.lastCpu[1];
        if (totalDelta > 0 && idleDelta >= 0) {
          cpuPercent = Math.max(0, Math.min(100, ((totalDelta - idleDelta) / totalDelta) * 100));
        }
      }
      if (currentCpu) this.lastCpu = currentCpu;
    }

    let rxRate: number | null = null;
    let txRate: number | null = null;
    if (process.platform === 'linux') {
      const currentNet = this.readNetworkBytes();
      if (this.lastNet && currentNet && elapsedSec > 0) {
        const dRx = currentNet[0] - this.lastNet[0];
        const dTx = currentNet[1] - this.lastNet[1];
        if (dRx >= 0 && dTx >= 0) {
          rxRate = dRx / elapsedSec;
          txRate = dTx / elapsedSec;
        }
      }
      if (currentNet) this.lastNet = currentNet;
    }
    this.lastSampleAt = now;

    const [memTotal, memAvail] = this.readMemory();
    const memUsed = memTotal !== null && memAvail !== null ? memTotal - memAvail : null;
    const memPercent = memTotal && memUsed !== null ? (memUsed / memTotal) * 100 : null;

    const disk = this.readDisk();
    if (process.platform === 'linux' && now - this.lastTempAt >= 5000) {
      [this.cpuTemp, this.gpuTemp] = this.readTemperatures();
      this.lastTempAt = now;
    }

    const cpus = os.cpus();
    const cpuModel = cpus[0]?.model?.trim() || os.arch();
    let osLabel = `${os.type()} ${os.release()}`;
    if (process.platform === 'linux') {
      try {
        const osRel = fs.readFileSync('/etc/os-release', 'utf-8');
        const match = osRel.match(/^PRETTY_NAME="(.+)"$/m);
        if (match?.[1]) osLabel = match[1];
      } catch {
        // ignore
      }
    }

    return {
      cpu_percent: cpuPercent,
      memory_percent: memPercent,
      memory_used_bytes: memUsed,
      memory_total_bytes: memTotal,
      disk_percent: disk.percent,
      disk_used_bytes: disk.used,
      disk_total_bytes: disk.total,
      network_receive_bytes_per_second: rxRate,
      network_send_bytes_per_second: txRate,
      uptime_seconds: os.uptime(),
      cpu_temperature_c: this.cpuTemp,
      gpu_temperature_c: this.gpuTemp,
      os_label: osLabel,
      architecture: os.arch(),
      cpu_model: cpuModel,
      cores: cpus.length || 1,
      node_version: process.version,
    };
  }
}

export const systemMonitor = new SystemMonitor();

export function formatBytes(size: number | null): string {
  if (size === null || Number.isNaN(size)) return '—';
  let value = size;
  const units = ['B', 'KB', 'MB', 'GB', 'TB'] as const;
  for (const unit of units) {
    if (value < 1024 || unit === 'TB') {
      return unit === 'B' ? `${value.toFixed(0)} ${unit}` : `${value.toFixed(1)} ${unit}`;
    }
    value /= 1024;
  }
  return `${value.toFixed(1)} TB`;
}
