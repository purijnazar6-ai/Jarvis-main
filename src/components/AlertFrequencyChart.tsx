// SPDX-License-Identifier: MIT
import React, { useMemo } from 'react';
import { Activity, Play } from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { IocMatch } from '../types';

interface AlertFrequencyChartProps {
  matches: IocMatch[];
  alertTimestamps: string[];
  onRunSampleTelemetry: () => void;
}

interface HourlyPoint {
  hourLabel: string;
  alerts: number;
  iocMatches: number;
  totalSignals: number;
}

function floorHourMs(ms: number): number {
  const d = new Date(ms);
  d.setMinutes(0, 0, 0);
  return d.getTime();
}

function formatHourLabel(ms: number): string {
  const d = new Date(ms);
  return `${String(d.getHours()).padStart(2, '0')}:00`;
}

export const AlertFrequencyChart: React.FC<AlertFrequencyChartProps> = ({
  matches,
  alertTimestamps,
  onRunSampleTelemetry,
}) => {
  const { points, totalAlerts, totalIocMatches, peakBucket, windowNote } = useMemo(() => {
    const parsedAlerts: number[] = [];
    for (const ts of alertTimestamps) {
      const t = Date.parse(ts);
      if (!Number.isNaN(t)) parsedAlerts.push(t);
    }

    const parsedMatches: number[] = [];
    for (const m of matches) {
      const t = Date.parse(m.timestamp);
      if (!Number.isNaN(t)) parsedMatches.push(t);
    }

    const allTs = [...parsedAlerts, ...parsedMatches];
    const nowHour = floorHourMs(Date.now());
    const minWindowStart = nowHour - 23 * 3600_000;

    let anchorHour = nowHour;
    let note = 'Last 24h (live window)';
    if (allTs.length > 0) {
      const hasRecent = allTs.some((t) => t >= minWindowStart && t <= nowHour + 3600_000);
      if (!hasRecent) {
        anchorHour = floorHourMs(Math.max(...allTs));
        note = '24h window anchored to latest parsed log event';
      }
    }

    const buckets = new Map<number, HourlyPoint>();
    const orderedKeys: number[] = [];
    for (let i = 23; i >= 0; i--) {
      const hrMs = anchorHour - i * 3600_000;
      orderedKeys.push(hrMs);
      buckets.set(hrMs, {
        hourLabel: formatHourLabel(hrMs),
        alerts: 0,
        iocMatches: 0,
        totalSignals: 0,
      });
    }

    for (const t of parsedAlerts) {
      const b = buckets.get(floorHourMs(t));
      if (b) {
        b.alerts += 1;
        b.totalSignals += 1;
      }
    }

    for (const t of parsedMatches) {
      const b = buckets.get(floorHourMs(t));
      if (b) {
        b.iocMatches += 1;
        b.totalSignals += 1;
      }
    }

    const series = orderedKeys.map((k) => buckets.get(k)!);
    let peak: HourlyPoint | null = null;
    for (const p of series) {
      if (!peak || p.totalSignals > peak.totalSignals) peak = p;
    }

    return {
      points: series,
      totalAlerts: parsedAlerts.length,
      totalIocMatches: parsedMatches.length,
      peakBucket: peak && peak.totalSignals > 0 ? peak : null,
      windowNote: note,
    };
  }, [matches, alertTimestamps]);

  return (
    <div className="card">
      <div className="card-header-row">
        <div>
          <h3 className="card-title">
            <Activity size={17} /> 24-Hour Security Alert Frequency
          </h3>
          <div className="muted-copy">
            Hourly Recharts trend of Suricata alerts &amp; IOC matches · {windowNote} (
            {totalAlerts} alerts · {totalIocMatches} IOC hits
            {peakBucket ? ` · Peak ${peakBucket.hourLabel} (${peakBucket.totalSignals})` : ''}).
          </div>
        </div>
        <button type="button" className="btn btn-sm" onClick={onRunSampleTelemetry}>
          <Play size={13} /> Sample 24h Telemetry
        </button>
      </div>

      <div className="recharts-frame">
        <ResponsiveContainer width="100%" height={235}>
          <LineChart data={points} margin={{ top: 10, right: 16, left: -12, bottom: 2 }}>
            <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" opacity={0.45} />
            <XAxis
              dataKey="hourLabel"
              stroke="var(--muted)"
              tick={{ fontSize: 11, fill: 'var(--muted)', fontFamily: 'var(--font-mono)' }}
              interval={3}
            />
            <YAxis
              allowDecimals={false}
              stroke="var(--muted)"
              tick={{ fontSize: 11, fill: 'var(--muted)', fontFamily: 'var(--font-mono)' }}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: 'var(--panel)',
                border: '1px solid var(--border)',
                borderRadius: '7px',
                fontFamily: 'var(--font-mono)',
                fontSize: '12px',
                color: 'var(--text)',
              }}
              labelStyle={{ color: 'var(--accent)', fontWeight: 700 }}
            />
            <Legend
              wrapperStyle={{
                fontFamily: 'var(--font-mono)',
                fontSize: '11px',
                paddingTop: '4px',
              }}
            />
            <Line
              type="monotone"
              dataKey="totalSignals"
              name="Total Alerts & IOC Hits"
              stroke="#ff6b81"
              strokeWidth={2.2}
              dot={{ r: 2.5 }}
              activeDot={{ r: 5 }}
            />
            <Line
              type="monotone"
              dataKey="iocMatches"
              name="IOC Watchlist Matches"
              stroke="var(--accent)"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
            />
            <Line
              type="monotone"
              dataKey="alerts"
              name="Suricata Alerts"
              stroke="#ffc266"
              strokeWidth={1.8}
              strokeDasharray="4 3"
              dot={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};
