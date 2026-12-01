import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  ClipboardCheck,
  Download,
  Layers,
  RefreshCw,
  Search,
  Sparkles,
} from 'lucide-react';
import { apiJson } from '../api';
import {
  EvaluatedIsoControl,
  IsoComplianceResponse,
  IsoStatusValue,
  SecurityTriageReport,
} from '../types';
import { TriageReportView } from './TriageReportView';

interface IsoCompliancePanelProps {
  token: string;
  offline: boolean;
  aiConfigured: boolean;
  onAskAssistant: (prompt: string) => void;
}

function StatusLabel({ status }: { status: IsoStatusValue }) {
  const cls =
    status === 'compliant'
      ? 'sev-ok'
      : status === 'gap'
        ? 'sev-high'
        : status === 'in_progress'
          ? 'sev-medium'
          : 'sev-info';
  const text =
    status === 'compliant'
      ? 'COMPLIANT'
      : status === 'gap'
        ? 'GAP'
        : status === 'in_progress'
          ? 'IN PROGRESS'
          : 'N/A';
  return <span className={`sev-label ${cls}`}>{text}</span>;
}

export const IsoCompliancePanel: React.FC<IsoCompliancePanelProps> = ({
  token,
  offline,
  aiConfigured,
  onAskAssistant,
}) => {
  const [data, setData] = useState<IsoComplianceResponse | null>(null);
  const [subTab, setSubTab] = useState<'27001' | '27003'>('27001');
  const [themeFilter, setThemeFilter] = useState<string>('All');
  const [search, setSearch] = useState('');
  const [editingNotes, setEditingNotes] = useState<Record<string, string>>({});
  const [savingId, setSavingId] = useState<string | null>(null);
  const [selectedPhaseClause, setSelectedPhaseClause] = useState('Clause 4');

  const [aiBusy, setAiBusy] = useState(false);
  const [aiError, setAiError] = useState('');
  const [aiReport, setAiReport] = useState<SecurityTriageReport | null>(null);

  const loadIso = async () => {
    try {
      const payload = await apiJson<IsoComplianceResponse>('/api/security/iso', token);
      setData(payload);
      const nextNotes: Record<string, string> = {};
      for (const c of payload.controls) nextNotes[c.id] = c.notes;
      setEditingNotes(nextNotes);
    } catch {
      // keep prior state on transient failure
    }
  };

  useEffect(() => {
    loadIso();
  }, [token]);

  const updateControl = async (
    control: EvaluatedIsoControl,
    status: IsoStatusValue,
    notes: string,
  ) => {
    setSavingId(control.id);
    try {
      const updated = await apiJson<IsoComplianceResponse>('/api/security/iso/status', token, {
        method: 'PUT',
        body: { controlId: control.id, status, notes },
      });
      setData(updated);
    } finally {
      setSavingId(null);
    }
  };

  const handleExportSoa = async () => {
    const { markdown } = await apiJson<{ markdown: string }>('/api/security/iso/export-soa', token);
    const blob = new Blob([markdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `iso-27001-soa-${new Date().toISOString().slice(0, 10)}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleAiGapPlan = async () => {
    if (!data) return;
    setAiError('');
    setAiReport(null);
    if (offline) {
      setAiError('Switch workspace mode from Offline Only to Gemini AI to generate an ISO remediation plan.');
      return;
    }
    if (!aiConfigured) {
      setAiError('GEMINI_API_KEY is not configured on the server.');
      return;
    }
    setAiBusy(true);
    try {
      const snapshot = data.controls
        .map(
          (c) =>
            `${c.id} (${c.title}) | Status: ${c.userStatus} | Host Auto Signal: ${c.autoSignal} (${c.autoDetail}) | Notes: ${c.notes || 'none'}`,
        )
        .join('\n');
      const { report } = await apiJson<{ report: SecurityTriageReport }>(
        '/api/ai/security-analyze',
        token,
        { method: 'POST', body: { kind: 'iso_gap', content: snapshot } },
      );
      setAiReport(report);
    } catch (err) {
      setAiError((err as Error).message || 'Network error contacting Gemini.');
    } finally {
      setAiBusy(false);
    }
  };

  if (!data) {
    return (
      <div className="subview-scroll">
        <div className="card">
          <div className="muted-copy">Loading ISO/IEC 27001 &amp; ISO/IEC 27003 ruleset...</div>
        </div>
      </div>
    );
  }

  const themes = [
    'All',
    'Clauses 4-10',
    'A.5 Organizational',
    'A.6 People',
    'A.7 Physical',
    'A.8 Technological',
  ];

  const filteredControls = data.controls.filter((c) => {
    if (themeFilter !== 'All' && c.theme !== themeFilter) return false;
    if (!search.trim()) return true;
    const q = search.trim().toLowerCase();
    return (
      c.id.toLowerCase().includes(q) ||
      c.title.toLowerCase().includes(q) ||
      c.rule.toLowerCase().includes(q) ||
      c.iso27003Guidance.toLowerCase().includes(q)
    );
  });

  const activePhase =
    data.phases.find((p) => p.clause === selectedPhaseClause) ?? data.phases[0];

  return (
    <div className="subview-scroll">
      <div className="card">
        <div className="card-header-row">
          <div>
            <h3 className="card-title">
              <ClipboardCheck size={17} /> ISO/IEC 27001:2022 &amp; ISO/IEC 27003:2017 ISMS
            </h3>
            <div className="muted-copy">
              Offline-ready control rules, automated Linux baseline mapping, Statement of Applicability export, and Gemini Risk Treatment planning.
            </div>
          </div>
          <div className="row-gap">
            <button type="button" className="btn btn-sm" onClick={loadIso}>
              <RefreshCw size={13} /> Refresh Signals
            </button>
            <button type="button" className="btn btn-sm" onClick={handleExportSoa}>
              <Download size={13} /> Export SoA (.md)
            </button>
            <button
              type="button"
              className="btn btn-sm btn-accent"
              onClick={handleAiGapPlan}
              disabled={aiBusy}
            >
              <Sparkles size={13} /> {aiBusy ? 'Planning...' : 'ISO Remediation Plan (Gemini)'}
            </button>
          </div>
        </div>

        <div className="stat-strip">
          <div className="stat-cell">
            <span className="stat-label">Compliant</span>
            <span className="stat-value mono-text sev-ok">
              {data.summary.compliant} / {data.summary.total}
            </span>
          </div>
          <div className="stat-cell">
            <span className="stat-label">In Progress</span>
            <span className="stat-value mono-text sev-medium">{data.summary.inProgress}</span>
          </div>
          <div className="stat-cell">
            <span className="stat-label">Open Gaps</span>
            <span className="stat-value mono-text sev-high">{data.summary.gap}</span>
          </div>
          <div className="stat-cell">
            <span className="stat-label">Host Auto-Pass</span>
            <span className="stat-value mono-text">
              {data.summary.hostAutoPass} pass · {data.summary.hostAutoAttention} review
            </span>
          </div>
        </div>

        <div className="row-between">
          <div className="segmented" role="group" aria-label="ISO Standard View">
            <button
              type="button"
              className={`segmented-btn ${subTab === '27001' ? 'active' : ''}`}
              onClick={() => setSubTab('27001')}
            >
              ISO/IEC 27001:2022 Rules ({data.controls.length})
            </button>
            <button
              type="button"
              className={`segmented-btn ${subTab === '27003' ? 'active' : ''}`}
              onClick={() => setSubTab('27003')}
            >
              ISO/IEC 27003:2017 ISMS Guide ({data.phases.length} Clauses)
            </button>
          </div>

          {subTab === '27001' && (
            <div className="row-gap" style={{ minWidth: 260 }}>
              <Search size={14} className="muted-copy" />
              <input
                className="input"
                style={{ width: 240, padding: '5px 10px' }}
                placeholder="Filter controls (e.g. A.8.15, logging)..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
          )}
        </div>

        {aiError && <div className="error-banner">{aiError}</div>}
        {aiReport && (
          <TriageReportView report={aiReport} heading="GEMINI ISO 27003 RISK TREATMENT PLAN" />
        )}
      </div>

      {subTab === '27001' ? (
        <div className="card">
          <div className="row-gap">
            <div className="segmented" role="group" aria-label="Control Theme Filter">
              {themes.map((th) => (
                <button
                  key={th}
                  type="button"
                  className={`segmented-btn ${themeFilter === th ? 'active' : ''}`}
                  onClick={() => setThemeFilter(th)}
                >
                  {th}
                </button>
              ))}
            </div>
          </div>

          <div className="hairline-list">
            {filteredControls.map((ctrl) => (
              <div key={ctrl.id} className="hairline-item" style={{ gap: 8, padding: '14px 0' }}>
                <div className="row-between">
                  <div className="row-gap">
                    <span className="mono-label">{ctrl.id}</span>
                    <strong>{ctrl.title}</strong>
                    <span className="inline-meta">· {ctrl.theme}</span>
                  </div>
                  <div className="row-gap">
                    <span className="inline-meta mono-text">
                      Host: {ctrl.autoSignal.toUpperCase()}
                    </span>
                    <StatusLabel status={ctrl.userStatus} />
                  </div>
                </div>

                <div className="body-copy">{ctrl.rule}</div>
                <div className="muted-copy">
                  <strong style={{ color: 'var(--text)' }}>ISO/IEC 27003:</strong> {ctrl.iso27003Guidance}
                </div>
                <div className="inline-meta mono-text">
                  Signal: {ctrl.autoDetail} · Evidence: {ctrl.requiredEvidence.join('; ')}
                </div>

                <div className="row-gap">
                  <select
                    className="select compact-select"
                    value={ctrl.userStatus}
                    disabled={savingId === ctrl.id}
                    onChange={(e) =>
                      updateControl(
                        ctrl,
                        e.target.value as IsoStatusValue,
                        editingNotes[ctrl.id] ?? ctrl.notes,
                      )
                    }
                    aria-label={`Compliance status for ${ctrl.id}`}
                  >
                    <option value="compliant">Compliant</option>
                    <option value="in_progress">In Progress</option>
                    <option value="gap">Gap</option>
                    <option value="not_applicable">Not Applicable</option>
                  </select>

                  <input
                    className="input"
                    style={{ flex: 1, minWidth: 220, padding: '5px 10px', fontSize: '0.84rem' }}
                    placeholder="Evidence location, ticket ID, or justification..."
                    value={editingNotes[ctrl.id] ?? ''}
                    onChange={(e) =>
                      setEditingNotes({ ...editingNotes, [ctrl.id]: e.target.value })
                    }
                  />
                  <button
                    type="button"
                    className="btn btn-sm"
                    disabled={savingId === ctrl.id}
                    onClick={() =>
                      updateControl(ctrl, ctrl.userStatus, editingNotes[ctrl.id] ?? '')
                    }
                  >
                    <CheckCircle2 size={13} /> Save Note
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="card">
          <div className="course-layout" style={{ borderTop: 'none', paddingTop: 0 }}>
            <div className="course-nav">
              {data.phases.map((p) => (
                <button
                  key={p.clause}
                  type="button"
                  className={`course-nav-item ${activePhase.clause === p.clause ? 'active' : ''}`}
                  onClick={() => setSelectedPhaseClause(p.clause)}
                >
                  <span className="mono-text">{p.clause}</span>
                  <span className="course-nav-title">{p.title}</span>
                </button>
              ))}
            </div>

            {activePhase && (
              <div className="course-detail">
                <div className="card-header-row">
                  <h4 className="lesson-heading">
                    <Layers size={16} style={{ verticalAlign: 'middle', marginRight: 6 }} />
                    ISO/IEC 27003:2017 — {activePhase.clause}: {activePhase.title}
                  </h4>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() =>
                      onAskAssistant(
                        `Help me implement ISO/IEC 27003 ${activePhase.clause} ("${activePhase.title}") for a Linux-based environment. Include a practical checklist and deliverable template.`,
                      )
                    }
                  >
                    <Sparkles size={13} /> Ask Assistant for Template
                  </button>
                </div>

                <div className="stack-xs">
                  <div className="mono-label">PURPOSE</div>
                  <div className="body-copy">{activePhase.purpose}</div>
                </div>

                <div className="stack-xs">
                  <div className="mono-label">IMPLEMENTATION STEPS</div>
                  <ol className="clean-ol">
                    {activePhase.implementationSteps.map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ol>
                </div>

                <div className="stack-xs">
                  <div className="mono-label">REQUIRED DELIVERABLES</div>
                  <div className="inline-meta mono-text">
                    {activePhase.deliverables.join(' · ')}
                  </div>
                </div>

                <div className="stack-xs">
                  <div className="mono-label">LINKED ISO/IEC 27001 CONTROLS</div>
                  <div className="inline-meta mono-text">
                    {activePhase.linked27001.join(' · ')}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
