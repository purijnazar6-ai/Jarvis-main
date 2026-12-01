// SPDX-License-Identifier: MIT
import React, { useEffect, useMemo, useRef, useState } from 'react';
import * as d3 from 'd3';
import { Flame, Play, Sparkles } from 'lucide-react';
import { IocMatch } from '../types';

export type NetworkZone =
  | 'Corp LAN (192.168/16)'
  | 'Internal Core (10/8)'
  | 'DMZ / App (172.16/12)'
  | 'Loopback / Host'
  | 'External / WAN';

const NETWORK_ZONES: NetworkZone[] = [
  'Corp LAN (192.168/16)',
  'Internal Core (10/8)',
  'DMZ / App (172.16/12)',
  'Loopback / Host',
  'External / WAN',
];

const EVENT_VECTORS = ['DNS', 'TLS', 'HTTP', 'FLOW', 'ALERT'] as const;

export function classifyIpZone(ip: string): NetworkZone {
  const s = ip.trim().toLowerCase();
  if (s === '::1' || s.startsWith('127.')) return 'Loopback / Host';
  if (s.startsWith('192.168.')) return 'Corp LAN (192.168/16)';
  if (s.startsWith('10.')) return 'Internal Core (10/8)';
  if (/^172\.(1[6-9]|2\d|3[01])\./.test(s)) return 'DMZ / App (172.16/12)';
  return 'External / WAN';
}

function classifyEventVector(eventType: string): (typeof EVENT_VECTORS)[number] {
  const norm = eventType.trim().toLowerCase();
  if (norm === 'dns') return 'DNS';
  if (norm === 'tls') return 'TLS';
  if (norm === 'http') return 'HTTP';
  if (norm === 'flow') return 'FLOW';
  return 'ALERT';
}

interface HeatCell {
  zone: NetworkZone;
  column: string;
  count: number;
  indicators: string[];
  protocols: string[];
}

interface ThreatHeatmapProps {
  matches: IocMatch[];
  configuredIocCount: number;
  onRunMultiZoneSample: () => void;
  onAskAssistant: (prompt: string) => void;
}

export const ThreatHeatmap: React.FC<ThreatHeatmapProps> = ({
  matches,
  configuredIocCount,
  onRunMultiZoneSample,
  onAskAssistant,
}) => {
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [axisMode, setAxisMode] = useState<'vector' | 'indicator'>('vector');
  const [selectedCell, setSelectedCell] = useState<HeatCell | null>(null);
  const [hoveredCell, setHoveredCell] = useState<HeatCell | null>(null);

  const { columns, cells, maxCount, activeZonesCount } = useMemo(() => {
    const indicatorColumns = [...new Set(matches.map((m) => m.indicator))];
    const cols =
      axisMode === 'indicator' && indicatorColumns.length > 0
        ? indicatorColumns
        : [...EVENT_VECTORS];

    const map = new Map<
      string,
      { count: number; indicators: Set<string>; protocols: Set<string> }
    >();

    for (const z of NETWORK_ZONES) {
      for (const c of cols) {
        map.set(`${z}::${c}`, { count: 0, indicators: new Set(), protocols: new Set() });
      }
    }

    const activeZones = new Set<NetworkZone>();

    for (const m of matches) {
      // Attribute hit primarily to internal source zone if internal, else destination zone if internal, else External WAN
      const srcZone = classifyIpZone(m.source);
      const dstZone = classifyIpZone(m.destination);
      const zone =
        srcZone !== 'External / WAN'
          ? srcZone
          : dstZone !== 'External / WAN'
            ? dstZone
            : 'External / WAN';

      const col =
        axisMode === 'indicator' && indicatorColumns.length > 0
          ? m.indicator
          : classifyEventVector(m.event_type);

      const entry = map.get(`${zone}::${col}`);
      if (entry) {
        entry.count += 1;
        entry.indicators.add(m.indicator);
        if (m.protocol && m.protocol !== '—') entry.protocols.add(m.protocol);
        activeZones.add(zone);
      }
    }

    const built: HeatCell[] = [];
    let max = 0;
    for (const z of NETWORK_ZONES) {
      for (const c of cols) {
        const entry = map.get(`${z}::${c}`)!;
        if (entry.count > max) max = entry.count;
        built.push({
          zone: z,
          column: c,
          count: entry.count,
          indicators: [...entry.indicators],
          protocols: [...entry.protocols],
        });
      }
    }

    return {
      columns: cols,
      cells: built,
      maxCount: max,
      activeZonesCount: activeZones.size,
    };
  }, [matches, axisMode]);

  useEffect(() => {
    const svgEl = svgRef.current;
    if (!svgEl) return;

    const width = 760;
    const margin = { top: 28, right: 24, bottom: 38, left: 174 };
    const rowHeight = 42;
    const innerHeight = NETWORK_ZONES.length * rowHeight;
    const height = innerHeight + margin.top + margin.bottom;
    const innerWidth = width - margin.left - margin.right;

    const svg = d3.select(svgEl);
    svg.selectAll('*').remove();
    svg.attr('viewBox', `0 0 ${width} ${height}`).attr('role', 'img');

    const root = svg
      .append('g')
      .attr('transform', `translate(${margin.left},${margin.top})`);

    const x = d3.scaleBand<string>().domain(columns).range([0, innerWidth]).padding(0.1);
    const y = d3.scaleBand<NetworkZone>().domain(NETWORK_ZONES).range([0, innerHeight]).padding(0.14);

    const effectiveMax = Math.max(1, maxCount);
    const colorScale = d3
      .scaleLinear<string>()
      .domain([0, Math.max(0.5, effectiveMax * 0.45), effectiveMax])
      .range(['#173a5e', '#f5a623', '#ff5b73'])
      .clamp(true);

    // Top X axis
    const xAxis = root
      .append('g')
      .attr('class', 'heatmap-axis')
      .call(d3.axisTop(x).tickSize(0));
    xAxis.select('.domain').remove();
    xAxis
      .selectAll('text')
      .style('font-family', 'var(--font-mono)')
      .style('font-size', '11px')
      .style('fill', 'var(--muted)')
      .text((d) => (String(d).length > 18 ? `${String(d).slice(0, 16)}…` : String(d)));

    // Left Y axis (Network Zones)
    const yAxis = root
      .append('g')
      .attr('class', 'heatmap-axis')
      .call(d3.axisLeft(y).tickSize(0).tickPadding(10));
    yAxis.select('.domain').remove();
    yAxis
      .selectAll('text')
      .style('font-family', 'var(--font-mono)')
      .style('font-size', '11px')
      .style('fill', 'var(--text)');

    // Heatmap cells
    const groups = root
      .selectAll<SVGGElement, HeatCell>('g.heat-cell')
      .data(cells, (d) => `${d.zone}::${d.column}`)
      .join('g')
      .attr('class', 'heat-cell')
      .attr('transform', (d) => `translate(${x(d.column) ?? 0},${y(d.zone) ?? 0})`)
      .style('cursor', 'pointer')
      .on('mouseenter', function (_event, d) {
        d3.select(this).select('rect').attr('stroke', '#e8f1ff').attr('stroke-width', 1.6);
        setHoveredCell(d);
      })
      .on('mouseleave', function () {
        d3.select(this).select('rect').attr('stroke', 'var(--border)').attr('stroke-width', 1);
        setHoveredCell(null);
      })
      .on('click', (_event, d) => {
        setSelectedCell(d);
      });

    groups
      .append('rect')
      .attr('width', x.bandwidth())
      .attr('height', y.bandwidth())
      .attr('rx', 5)
      .attr('stroke', 'var(--border)')
      .attr('stroke-width', 1)
      .attr('fill', (d) => (d.count === 0 ? 'var(--bg)' : colorScale(d.count)));

    groups
      .append('text')
      .attr('x', x.bandwidth() / 2)
      .attr('y', y.bandwidth() / 2)
      .attr('dy', '0.35em')
      .attr('text-anchor', 'middle')
      .style('font-family', 'var(--font-mono)')
      .style('font-size', '12px')
      .style('font-weight', (d) => (d.count > 0 ? '700' : '500'))
      .style('fill', (d) => (d.count > 0 ? '#ffffff' : 'var(--muted)'))
      .style('pointer-events', 'none')
      .text((d) => String(d.count));

    // Bottom continuous color legend via D3
    const legendWidth = 170;
    const legendHeight = 8;
    const defs = svg.append('defs');
    const gradId = 'threat-heatmap-gradient';
    const grad = defs.append('linearGradient').attr('id', gradId);
    grad.append('stop').attr('offset', '0%').attr('stop-color', '#173a5e');
    grad.append('stop').attr('offset', '50%').attr('stop-color', '#f5a623');
    grad.append('stop').attr('offset', '100%').attr('stop-color', '#ff5b73');

    const legendG = root
      .append('g')
      .attr('transform', `translate(${innerWidth - legendWidth}, ${innerHeight + 16})`);

    legendG
      .append('text')
      .attr('x', -10)
      .attr('y', 7)
      .attr('text-anchor', 'end')
      .style('font-family', 'var(--font-mono)')
      .style('font-size', '10px')
      .style('fill', 'var(--muted)')
      .text('IOC HITS: 0');

    legendG
      .append('rect')
      .attr('width', legendWidth)
      .attr('height', legendHeight)
      .attr('rx', 3)
      .attr('stroke', 'var(--border)')
      .attr('fill', `url(#${gradId})`);

    legendG
      .append('text')
      .attr('x', legendWidth + 6)
      .attr('y', 7)
      .style('font-family', 'var(--font-mono)')
      .style('font-size', '10px')
      .style('fill', 'var(--muted)')
      .text(`${effectiveMax}+`);
  }, [cells, columns, maxCount]);

  const activeDetail = hoveredCell ?? selectedCell;

  return (
    <div className="card">
      <div className="card-header-row">
        <div>
          <h3 className="card-title">
            <Flame size={17} /> Threat Landscape Heatmap
          </h3>
          <div className="muted-copy">
            D3 matrix of detected IOC hits across network zones ({matches.length} total hits ·{' '}
            {activeZonesCount} active zone(s) · {configuredIocCount} watchlist IOCs).
          </div>
        </div>

        <div className="row-gap">
          <div className="segmented" role="group" aria-label="Heatmap Column Axis">
            <button
              type="button"
              className={`segmented-btn ${axisMode === 'vector' ? 'active' : ''}`}
              onClick={() => {
                setAxisMode('vector');
                setSelectedCell(null);
              }}
            >
              By Event Vector
            </button>
            <button
              type="button"
              className={`segmented-btn ${axisMode === 'indicator' ? 'active' : ''}`}
              onClick={() => {
                setAxisMode('indicator');
                setSelectedCell(null);
              }}
            >
              By Indicator
            </button>
          </div>
          <button type="button" className="btn btn-sm btn-accent" onClick={onRunMultiZoneSample}>
            <Play size={13} /> Sample Multi-Zone EVE
          </button>
        </div>
      </div>

      <div className="heatmap-frame">
        <svg ref={svgRef} className="heatmap-svg" aria-label="Threat Landscape Heatmap" />
      </div>

      <div className="row-between heatmap-footer">
        {activeDetail ? (
          <div className="inline-meta mono-text">
            <strong>{activeDetail.zone}</strong> · {activeDetail.column} →{' '}
            <strong style={{ color: 'var(--text)' }}>{activeDetail.count} hit(s)</strong>
            {activeDetail.indicators.length > 0 &&
              ` · IOCs: ${activeDetail.indicators.join(', ')}`}
            {activeDetail.protocols.length > 0 &&
              ` · Proto: ${activeDetail.protocols.join('/')}`}
          </div>
        ) : (
          <div className="inline-meta">
            Hover or click any zone cell to inspect matched indicators, or parse EVE telemetry in Network &amp; IOC.
          </div>
        )}

        {selectedCell && selectedCell.count > 0 && (
          <button
            type="button"
            className="btn btn-sm"
            onClick={() =>
              onAskAssistant(
                `Assess ${selectedCell.count} detected IOC hit(s) in zone "${selectedCell.zone}" via "${selectedCell.column}" (indicators: ${selectedCell.indicators.join(', ')}) and map containment steps to ISO/IEC 27001 A.8.16 and A.5.7.`,
              )
            }
          >
            <Sparkles size={13} /> Triage Zone
          </button>
        )}
      </div>
    </div>
  );
};
