import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  Box,
  CheckCircle2,
  Code2,
  FileSearch,
  KeyRound,
  Network,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Terminal,
  Trash2,
  Upload,
} from 'lucide-react';
import { apiJson } from '../api';
import {
  CourseLesson,
  OfflineFinding,
  SecurityCheck,
  SecurityLabScenario,
  SecurityTriageReport,
  SuricataSummary,
} from '../types';
import { SeverityTag, TriageReportView } from './TriageReportView';
import { ThreatHeatmap } from './ThreatHeatmap';
import { AlertFrequencyChart } from './AlertFrequencyChart';

interface CybersecurityPanelProps {
  token: string;
  viewMode: 'security' | 'network' | 'course';
  offline: boolean;
  aiConfigured: boolean;
  iocs: string[];
  onUpdateIocs: (iocs: string[]) => void;
  onAskAssistant: (prompt: string) => void;
  prefilledArtifact?: string;
}

const SAMPLE_EVE = `{"timestamp":"2026-12-01T06:00:01.000Z","event_type":"flow","src_ip":"192.168.1.42","dest_ip":"93.184.216.34","proto":"TCP","flow":{"proto":"TCP"}}
{"timestamp":"2026-12-01T06:00:05.000Z","event_type":"dns","src_ip":"192.168.1.42","dest_ip":"1.1.1.1","proto":"UDP","dns":{"rrname":"malicious.example.org"}}
{"timestamp":"2026-12-01T06:00:09.000Z","event_type":"tls","src_ip":"192.168.1.42","dest_ip":"203.0.113.50","proto":"TCP","tls":{"sni":"c2.example.org"}}`;

function buildMultiZoneSampleEve(): string {
  const tsOffset = (hoursAgo: number, mins = 0) =>
    new Date(Date.now() - (hoursAgo * 60 + mins) * 60_000).toISOString();
  return [
    JSON.stringify({ timestamp: tsOffset(19, 15), event_type: 'dns', src_ip: '192.168.1.42', dest_ip: '1.1.1.1', proto: 'UDP', dns: { rrname: 'malicious.example.org' } }),
    JSON.stringify({ timestamp: tsOffset(15, 20), event_type: 'alert', src_ip: '172.16.8.12', dest_ip: '203.0.113.50', proto: 'TCP' }),
    JSON.stringify({ timestamp: tsOffset(12, 10), event_type: 'dns', src_ip: '192.168.1.88', dest_ip: '1.1.1.1', proto: 'UDP', dns: { rrname: 'malicious.example.org' } }),
    JSON.stringify({ timestamp: tsOffset(12, 35), event_type: 'tls', src_ip: '192.168.1.42', dest_ip: '203.0.113.50', proto: 'TCP', tls: { sni: 'c2.example.org' } }),
    JSON.stringify({ timestamp: tsOffset(7, 5), event_type: 'http', src_ip: '172.16.8.12', dest_ip: '203.0.113.50', proto: 'TCP', http: { hostname: 'c2.example.org' } }),
    JSON.stringify({ timestamp: tsOffset(4, 40), event_type: 'flow', src_ip: '172.16.8.12', dest_ip: '203.0.113.50', proto: 'TCP', flow: { proto: 'TCP' } }),
    JSON.stringify({ timestamp: tsOffset(4, 15), event_type: 'alert', src_ip: '10.20.4.18', dest_ip: '203.0.113.50', proto: 'TCP' }),
    JSON.stringify({ timestamp: tsOffset(2, 10), event_type: 'flow', src_ip: '10.20.4.18', dest_ip: '203.0.113.50', proto: 'TCP', flow: { proto: 'TCP' } }),
    JSON.stringify({ timestamp: tsOffset(1, 25), event_type: 'alert', src_ip: '192.168.1.42', dest_ip: '203.0.113.50', proto: 'TCP' }),
    JSON.stringify({ timestamp: tsOffset(1, 5), event_type: 'dns', src_ip: '127.0.0.1', dest_ip: '1.1.1.1', proto: 'UDP', dns: { rrname: 'malicious.example.org' } }),
    JSON.stringify({ timestamp: tsOffset(0, 12), event_type: 'tls', src_ip: '198.51.100.77', dest_ip: '203.0.113.50', proto: 'TCP', tls: { sni: 'c2.example.org' } }),
    JSON.stringify({ timestamp: tsOffset(0, 4), event_type: 'alert', src_ip: '192.168.1.42', dest_ip: '203.0.113.50', proto: 'TCP' }),
  ].join('\n');
}

const SAMPLE_CODE = `import express from 'express';
import { exec } from 'node:child_process';

const app = express();
app.get('/ping', (req, res) => {
  const host = String(req.query.host || '');
  exec('ping -c 1 ' + host, (err, stdout) => {
    if (err) return res.status(500).send(err.message);
    res.send(stdout);
  });
});`;

const SAMPLE_THREAT = `From: security-alert@micros0ft-support-login.example
Subject: Urgent: Mailbox Deactivation in 2 Hours
Body: Your session token expired. Re-authenticate immediately at https://login-verify.micros0ft-support-login.example/auth to avoid account lock.`;

const SAMPLE_DOCKER_VULNERABLE = `FROM node:latest
USER root
RUN curl -sSL https://get.example.invalid/install.sh | sh
ENV API_SECRET=super-secret-prod-token-123
# docker-compose snippet:
services:
  app:
    privileged: true
    network_mode: host
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock`;

const SAMPLE_DOCKER_HARDENED = `FROM node:22-alpine AS runner
WORKDIR /app
RUN addgroup -S butler -g 1001 && adduser -S butler -u 1001 -G butler
USER butler
HEALTHCHECK --interval=30s --timeout=4s CMD wget -qO- http://127.0.0.1:3000/api/meta || exit 1
# docker-compose hardening:
services:
  butler:
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    ports:
      - "127.0.0.1:3000:3000"`;

function OfflineFindingsView({
  label,
  findings,
}: {
  label: string;
  findings: OfflineFinding[];
}) {
  return (
    <div className="triage-report">
      <div className="row-between">
        <div className="mono-label">{label}</div>
        <span className="inline-meta mono-text">{findings.length} finding(s)</span>
      </div>
      <div className="hairline-list">
        {findings.map((f, idx) => (
          <div key={idx} className="hairline-item">
            <div className="row-between">
              <strong>{f.title}</strong>
              <div className="row-gap">
                <span className="inline-meta mono-text">{f.isoControl}</span>
                <SeverityTag severity={f.severity} />
              </div>
            </div>
            <div className="muted-copy">{f.detail}</div>
            <div className="remediation-line">
              <span className="mono-label">Remediation:</span> {f.remediation}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export const CybersecurityPanel: React.FC<CybersecurityPanelProps> = ({
  token,
  viewMode,
  offline,
  aiConfigured,
  iocs,
  onUpdateIocs,
  onAskAssistant,
  prefilledArtifact,
}) => {
  const [checks, setChecks] = useState<SecurityCheck[]>([]);
  const [osReport, setOsReport] = useState('');
  const [sshReport, setSshReport] = useState('');
  const [loadingChecks, setLoadingChecks] = useState(false);

  const [securitySubTab, setSecuritySubTab] = useState<'lab' | 'labs' | 'course'>(
    viewMode === 'course' ? 'course' : 'lab',
  );

  useEffect(() => {
    if (viewMode === 'course') {
      setSecuritySubTab('course');
    } else if (viewMode === 'security') {
      setSecuritySubTab((prev) => (prev === 'labs' ? 'labs' : 'lab'));
    }
  }, [viewMode]);

  const [lessons, setLessons] = useState<CourseLesson[]>([]);
  const [selectedLesson, setSelectedLesson] = useState(1);
  const [completedLessons, setCompletedLessons] = useState<number[]>([]);
  const [quizReply, setQuizReply] = useState<{ correct: boolean; message: string } | null>(null);

  // Interactive Cybersecurity Labs state
  const [labs, setLabs] = useState<SecurityLabScenario[]>([]);
  const [selectedLabId, setSelectedLabId] = useState('');
  const [completedLabs, setCompletedLabs] = useState<string[]>([]);
  const [labReply, setLabReply] = useState<{
    correct: boolean;
    message: string;
    checklist?: string[];
  } | null>(null);

  const [ipInput, setIpInput] = useState('192.168.1.10/24');
  const [ipReport, setIpReport] = useState('');
  const [ipError, setIpError] = useState('');

  const [newIoc, setNewIoc] = useState('');
  const [iocError, setIocError] = useState('');
  const [eveText, setEveText] = useState('');
  const [eveSummary, setEveSummary] = useState<SuricataSummary | null>(null);
  const [eveError, setEveError] = useState('');

  // Gemini structured triage states
  const [hostReport, setHostReport] = useState<SecurityTriageReport | null>(null);
  const [hostAiBusy, setHostAiBusy] = useState(false);
  const [hostAiError, setHostAiError] = useState('');

  const [codeText, setCodeText] = useState('');
  const [codeReport, setCodeReport] = useState<SecurityTriageReport | null>(null);
  const [codeAiBusy, setCodeAiBusy] = useState(false);
  const [codeAiError, setCodeAiError] = useState('');
  const [offlineCodeFindings, setOfflineCodeFindings] = useState<OfflineFinding[] | null>(null);

  // Docker & Container Hardening Auditor state
  const [dockerInput, setDockerInput] = useState('');
  const [dockerFindings, setDockerFindings] = useState<OfflineFinding[] | null>(null);
  const [dockerError, setDockerError] = useState('');
  const [dockerReport, setDockerReport] = useState<SecurityTriageReport | null>(null);
  const [dockerAiBusy, setDockerAiBusy] = useState(false);
  const [dockerAiError, setDockerAiError] = useState('');

  // Offline Secret & Password Hygiene states
  const [secretInput, setSecretInput] = useState('');
  const [secretFindings, setSecretFindings] = useState<OfflineFinding[] | null>(null);
  const [secretError, setSecretError] = useState('');

  const [passwordInput, setPasswordInput] = useState('');
  const [passwordReport, setPasswordReport] = useState('');
  const [passwordError, setPasswordError] = useState('');

  const [threatText, setThreatText] = useState('');
  const [threatReport, setThreatReport] = useState<SecurityTriageReport | null>(null);
  const [threatAiBusy, setThreatAiBusy] = useState(false);
  const [threatAiError, setThreatAiError] = useState('');

  const [eveReport, setEveReport] = useState<SecurityTriageReport | null>(null);
  const [eveAiBusy, setEveAiBusy] = useState(false);
  const [eveAiError, setEveAiError] = useState('');

  useEffect(() => {
    if (prefilledArtifact) {
      setCodeText(prefilledArtifact);
    }
  }, [prefilledArtifact]);

  const loadSecurityData = async () => {
    setLoadingChecks(true);
    try {
      const [secData, courseData, labsData] = await Promise.all([
        apiJson<{ checks?: SecurityCheck[]; osReport?: string; sshReport?: string }>(
          '/api/security/checks',
          token,
        ),
        apiJson<{ lessons?: CourseLesson[] }>('/api/security/course', token),
        apiJson<{ labs?: SecurityLabScenario[] }>('/api/security/labs', token),
      ]);
      setChecks(secData.checks || []);
      setOsReport(secData.osReport || '');
      setSshReport(secData.sshReport || '');
      setLessons(courseData.lessons || []);
      const fetchedLabs = labsData.labs || [];
      setLabs(fetchedLabs);
      if (fetchedLabs.length > 0) {
        setSelectedLabId((prev) => prev || fetchedLabs[0].id);
      }
    } catch {
      // keep existing UI state on transient failure
    } finally {
      setLoadingChecks(false);
    }
  };

  useEffect(() => {
    loadSecurityData();
  }, [token]);

  const runGeminiAnalyze = async (
    kind: 'code_review' | 'suricata_eve' | 'host_audit' | 'threat_text',
    content: string,
    setBusy: (b: boolean) => void,
    setErr: (e: string) => void,
    setReport: (r: SecurityTriageReport | null) => void,
  ) => {
    setErr('');
    setReport(null);
    if (offline) {
      setErr('Switch workspace mode from Offline Only to Gemini AI to run AI triage.');
      return;
    }
    if (!aiConfigured) {
      setErr('GEMINI_API_KEY is not configured on the server.');
      return;
    }
    setBusy(true);
    try {
      const { report } = await apiJson<{ report: SecurityTriageReport }>(
        '/api/ai/security-analyze',
        token,
        { method: 'POST', body: { kind, content } },
      );
      setReport(report);
    } catch (err) {
      setErr((err as Error).message || 'Network error while contacting Gemini.');
    } finally {
      setBusy(false);
    }
  };

  const inspectIpAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    setIpError('');
    setIpReport('');
    try {
      const { report } = await apiJson<{ report: string }>('/api/security/inspect-ip', token, {
        method: 'POST',
        body: { address: ipInput },
      });
      setIpReport(report);
    } catch (err) {
      setIpError((err as Error).message || 'Invalid IP');
    }
  };

  const submitQuiz = async (answer: string) => {
    try {
      const result = await apiJson<{ correct: boolean; message: string }>(
        '/api/security/course/quiz',
        token,
        { method: 'POST', body: { lesson: selectedLesson, answer } },
      );
      setQuizReply(result);
      if (result.correct && !completedLessons.includes(selectedLesson)) {
        setCompletedLessons((prev) => [...prev, selectedLesson]);
      }
    } catch {
      // ignore transient error
    }
  };

  const addIoc = () => {
    setIocError('');
    const val = newIoc.trim().toLowerCase().replace(/\.+$/, '');
    if (!val) return;
    if (iocs.includes(val)) {
      setNewIoc('');
      return;
    }
    onUpdateIocs([...iocs, val]);
    setNewIoc('');
  };

  const analyzeEve = async (content: string) => {
    setEveError('');
    setEveSummary(null);
    try {
      const d = await apiJson<SuricataSummary>('/api/security/analyze-eve', token, {
        method: 'POST',
        body: { jsonl: content, iocs },
      });
      setEveSummary(d);
    } catch (err) {
      setEveError((err as Error).message || 'Failed to parse EVE JSONL');
    }
  };

  const handleEveFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    const text = await file.text();
    setEveText(text);
    analyzeEve(text);
  };

  const handleCodeFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    const text = await file.text();
    setCodeText(text.slice(0, 14000));
  };

  const runOfflineCodeScan = async () => {
    setCodeAiError('');
    setOfflineCodeFindings(null);
    try {
      const { findings } = await apiJson<{ findings?: OfflineFinding[] }>(
        '/api/security/offline-scan',
        token,
        { method: 'POST', body: { kind: 'code', content: codeText } },
      );
      setOfflineCodeFindings(findings || []);
    } catch (err) {
      setCodeAiError((err as Error).message || 'Offline code scan failed.');
    }
  };

  const runSecretScan = async () => {
    setSecretError('');
    setSecretFindings(null);
    try {
      const { findings } = await apiJson<{ findings?: OfflineFinding[] }>(
        '/api/security/offline-scan',
        token,
        { method: 'POST', body: { kind: 'secrets', content: secretInput } },
      );
      setSecretFindings(findings || []);
    } catch (err) {
      setSecretError((err as Error).message || 'Offline secret scan failed.');
    }
  };

  const runDockerAudit = async (sourceText = dockerInput) => {
    setDockerError('');
    setDockerFindings(null);
    try {
      const { findings } = await apiJson<{ findings?: OfflineFinding[] }>(
        '/api/security/offline-scan',
        token,
        { method: 'POST', body: { kind: 'docker', content: sourceText } },
      );
      setDockerFindings(findings || []);
    } catch (err) {
      setDockerError((err as Error).message || 'Offline Docker hardening audit failed.');
    }
  };

  const handleDockerFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    const text = (await file.text()).slice(0, 16000);
    setDockerInput(text);
    runDockerAudit(text);
  };

  const submitLabAnswer = async (labId: string, answerIndex: number) => {
    try {
      const res = await apiJson<{
        found: boolean;
        correct: boolean;
        message: string;
        checklist?: string[];
      }>('/api/security/labs/verify', token, {
        method: 'POST',
        body: { labId, answerIndex },
      });
      setLabReply({ correct: res.correct, message: res.message, checklist: res.checklist });
      if (res.correct && !completedLabs.includes(labId)) {
        setCompletedLabs((prev) => [...prev, labId]);
      }
    } catch {
      // ignore transient error
    }
  };

  const openLabArtifactInScanner = async (lab: SecurityLabScenario) => {
    if (lab.artifactType === 'docker') {
      setDockerInput(lab.artifact);
      setSecuritySubTab('lab');
      await runDockerAudit(lab.artifact);
      return;
    }
    if (lab.artifactType === 'code') {
      setCodeText(lab.artifact);
      setSecuritySubTab('lab');
      return;
    }
    if (lab.artifactType === 'secrets') {
      setSecretInput(lab.artifact);
      setSecuritySubTab('lab');
      return;
    }
    if (lab.artifactType === 'eve') {
      const mergedIocs = [...new Set([...iocs, 'malicious.example.org', 'c2.example.org', '203.0.113.50'])];
      if (mergedIocs.length !== iocs.length) onUpdateIocs(mergedIocs);
      setEveText(lab.artifact);
      setSecuritySubTab('lab');
      await analyzeEve(lab.artifact);
      return;
    }
    onAskAssistant(
      `Walk me step-by-step through remediating this ISO/IEC 27001 & 27003 audit finding:\n\n${lab.artifact}`,
    );
  };

  const runPasswordCheck = async (e: React.FormEvent) => {
    e.preventDefault();
    setPasswordError('');
    setPasswordReport('');
    try {
      const { report } = await apiJson<{ report?: string }>('/api/security/offline-scan', token, {
        method: 'POST',
        body: { kind: 'password', content: passwordInput },
      });
      setPasswordReport(report || '');
    } catch (err) {
      setPasswordError((err as Error).message || 'Password entropy check failed.');
    }
  };

  const activeLesson = lessons.find((l) => l.number === selectedLesson);
  const activeLab = labs.find((l) => l.id === selectedLabId) ?? labs[0];

  if (viewMode === 'network') {
    return (
      <div className="subview-scroll">
        <div className="card">
          <div className="card-header-row">
            <h3 className="card-title">
              <Network size={17} /> IOC Watchlist &amp; Suricata EVE Triage
            </h3>
            <span className="inline-meta mono-text">
              {iocs.length} active IOCs · Read-only local parser
            </span>
          </div>
          <div className="muted-copy">
            Inspect Suricata EVE JSONL logs locally against your IPv4, IPv6, and DNS IOC watchlist, then escalate matched traffic to Gemini AI for SOC triage.
          </div>

          <div className="row-gap">
            <input
              className="input mono-text"
              placeholder="Add IOC (e.g. 203.0.113.50 or malicious.example.org)"
              value={newIoc}
              onChange={(e) => setNewIoc(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  addIoc();
                }
              }}
            />
            <button type="button" className="btn btn-accent" onClick={addIoc}>
              <Plus size={15} /> Add IOC
            </button>
          </div>
          {iocError && <div className="error-banner">{iocError}</div>}

          <div className="ioc-list">
            {iocs.length === 0 ? (
              <span className="muted-copy">No IOCs configured yet.</span>
            ) : (
              iocs.map((ioc) => (
                <div key={ioc} className="ioc-item">
                  <span className="mono-text">{ioc}</span>
                  <button
                    type="button"
                    className="icon-btn-danger"
                    onClick={() => onUpdateIocs(iocs.filter((x) => x !== ioc))}
                    aria-label={`Remove ${ioc}`}
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="card">
          <div className="card-header-row">
            <h3 className="card-title">Suricata EVE JSONL Telemetry</h3>
            <div className="row-gap">
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => {
                  const next = [...new Set([...iocs, 'malicious.example.org', '203.0.113.50'])];
                  onUpdateIocs(next);
                  setEveText(SAMPLE_EVE);
                  analyzeEve(SAMPLE_EVE);
                }}
              >
                Load Sample EVE
              </button>
              <label className="btn btn-sm" style={{ margin: 0 }}>
                <Upload size={14} /> Upload .jsonl
                <input type="file" accept=".json,.jsonl,.log,.txt" hidden onChange={handleEveFile} />
              </label>
            </div>
          </div>

          <textarea
            className="textarea mono-text"
            rows={6}
            value={eveText}
            onChange={(e) => setEveText(e.target.value)}
            placeholder="Paste Suricata EVE JSON Lines here..."
          />

          <div className="row-gap">
            <button
              type="button"
              className="btn btn-accent"
              onClick={() => analyzeEve(eveText)}
              disabled={!eveText.trim()}
            >
              Parse EVE Log Locally
            </button>
            <button
              type="button"
              className="btn"
              disabled={!eveText.trim() || eveAiBusy}
              onClick={() => {
                const payload = eveSummary
                  ? `Parsed summary:\n${JSON.stringify(eveSummary, null, 2)}\n\nRaw EVE:\n${eveText}`
                  : eveText;
                runGeminiAnalyze('suricata_eve', payload, setEveAiBusy, setEveAiError, setEveReport);
              }}
            >
              <Sparkles size={14} /> {eveAiBusy ? 'Triaging with Gemini...' : 'AI SOC Triage (Gemini)'}
            </button>
          </div>
          {eveError && <div className="error-banner">{eveError}</div>}
          {eveAiError && <div className="error-banner">{eveAiError}</div>}

          {eveSummary && (
            <div className="stack-sm">
              <div className="stat-strip">
                <div className="stat-cell">
                  <span className="stat-label">Events</span>
                  <span className="stat-value mono-text">{eveSummary.events_seen}</span>
                </div>
                <div className="stat-cell">
                  <span className="stat-label">Flows</span>
                  <span className="stat-value mono-text">{eveSummary.flow_events}</span>
                </div>
                <div className="stat-cell">
                  <span className="stat-label">IOC Matches</span>
                  <span className="stat-value mono-text">{eveSummary.matches.length}</span>
                </div>
                <div className="stat-cell">
                  <span className="stat-label">Protocols</span>
                  <span className="stat-value mono-text">
                    {Object.entries(eveSummary.protocols)
                      .map(([k, v]) => `${k}:${v}`)
                      .join(' · ') || '—'}
                  </span>
                </div>
              </div>

              {eveSummary.offlineInsights && eveSummary.offlineInsights.length > 0 && (
                <div className="hairline-list">
                  {eveSummary.offlineInsights.map((ins, i) => (
                    <div key={i} className="hairline-item">
                      <span className="muted-copy">{ins}</span>
                    </div>
                  ))}
                </div>
              )}

              {eveSummary.matches.length > 0 && (
                <table className="table-wrap mono-text">
                  <thead>
                    <tr>
                      <th>Indicator</th>
                      <th>Event</th>
                      <th>Source</th>
                      <th>Destination</th>
                      <th>Proto</th>
                      <th>Timestamp</th>
                    </tr>
                  </thead>
                  <tbody>
                    {eveSummary.matches.map((m, idx) => (
                      <tr key={idx}>
                        <td>{m.indicator}</td>
                        <td>{m.event_type}</td>
                        <td>{m.source}</td>
                        <td>{m.destination}</td>
                        <td>{m.protocol}</td>
                        <td>{m.timestamp}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}

          {eveReport && <TriageReportView report={eveReport} />}
        </div>
      </div>
    );
  }

  const securityHeaderSwitch = (
    <div className="row-between">
      <div className="segmented" role="group" aria-label="Security Lab Subviews">
        <button
          type="button"
          className={`segmented-btn ${securitySubTab === 'lab' ? 'active' : ''}`}
          onClick={() => setSecuritySubTab('lab')}
        >
          Security Lab &amp; Offline Tools
        </button>
        <button
          type="button"
          className={`segmented-btn ${securitySubTab === 'labs' ? 'active' : ''}`}
          onClick={() => setSecuritySubTab('labs')}
        >
          Hands-On Labs ({labs.length})
        </button>
        <button
          type="button"
          className={`segmented-btn ${securitySubTab === 'course' ? 'active' : ''}`}
          onClick={() => setSecuritySubTab('course')}
        >
          Defensive Course ({lessons.length} Lessons)
        </button>
      </div>
    </div>
  );

  if (securitySubTab === 'labs') {
    return (
      <div className="subview-scroll">
        {securityHeaderSwitch}
        <div className="card">
          <div className="card-header-row">
            <h3 className="card-title">
              <Terminal size={17} /> Practical Cybersecurity Scenario Labs
            </h3>
            <span className="inline-meta mono-text">
              {completedLabs.length}/{labs.length} scenarios verified · Defensive blue-team exercises
            </span>
          </div>
          <div className="course-layout">
            <div className="course-nav">
              {labs.map((lab) => {
                const done = completedLabs.includes(lab.id);
                return (
                  <button
                    key={lab.id}
                    type="button"
                    className={`course-nav-item ${activeLab?.id === lab.id ? 'active' : ''}`}
                    onClick={() => {
                      setSelectedLabId(lab.id);
                      setLabReply(null);
                    }}
                  >
                    <span className="mono-text">{String(lab.number).padStart(2, '0')}</span>
                    <span className="course-nav-title">{lab.title}</span>
                    {done && <CheckCircle2 size={14} className="accent-copy" />}
                  </button>
                );
              })}
            </div>

            {activeLab && (
              <div className="course-detail">
                <div className="card-header-row">
                  <div className="stack-xs">
                    <h4 className="lesson-heading">
                      Lab {activeLab.number}: {activeLab.title}
                    </h4>
                    <span className="inline-meta mono-text">
                      {activeLab.category} · {activeLab.difficulty} · {activeLab.mitreRef} · {activeLab.isoControls.join(', ')}
                    </span>
                  </div>
                  <div className="row-gap">
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => openLabArtifactInScanner(activeLab)}
                    >
                      <Box size={13} /> Open Artifact in Scanner
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() =>
                        onAskAssistant(
                          `Guide me through Cybersecurity Lab ${activeLab.number} ("${activeLab.title}") step by step. Objective: ${activeLab.objective}`,
                        )
                      }
                    >
                      <Sparkles size={13} /> Ask Assistant Coach
                    </button>
                  </div>
                </div>

                <div className="stack-xs">
                  <div className="mono-label">SCENARIO OBJECTIVE</div>
                  <div className="body-copy">{activeLab.objective}</div>
                </div>

                <div className="stack-xs">
                  <div className="mono-label">INSPECTABLE ARTIFACT ({activeLab.artifactType.toUpperCase()})</div>
                  <div className="mono-box">{activeLab.artifact}</div>
                </div>

                <div className="divider" />

                <div className="stack-xs">
                  <div className="mono-label">REMEDIATION DECISION</div>
                  <div className="body-copy">{activeLab.question}</div>
                </div>

                <div className="stack-xs">
                  {activeLab.options.map((opt, idx) => {
                    const letter = ['A', 'B', 'C'][idx];
                    return (
                      <button
                        key={letter}
                        type="button"
                        className="btn btn-left"
                        onClick={() => submitLabAnswer(activeLab.id, idx)}
                      >
                        <strong className="mono-text">{letter}.</strong> {opt}
                      </button>
                    );
                  })}
                </div>

                {labReply && (
                  <div className="stack-sm">
                    <div className={labReply.correct ? 'success-banner' : 'error-banner'}>
                      {labReply.message}
                    </div>
                    {labReply.checklist && labReply.checklist.length > 0 && (
                      <div className="stack-xs">
                        <div className="mono-label">HARDENING VERIFICATION CHECKLIST</div>
                        <ol className="clean-ol">
                          {labReply.checklist.map((step, i) => (
                            <li key={i}>{step}</li>
                          ))}
                        </ol>
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  if (securitySubTab === 'course') {
    return (
      <div className="subview-scroll">
        {securityHeaderSwitch}
        <div className="card">
          <div className="card-header-row">
            <h3 className="card-title">
              <BookOpen size={17} /> Defensive Cybersecurity Curriculum
            </h3>
            <span className="inline-meta mono-text">
              {completedLessons.length}/{lessons.length} quizzes passed
            </span>
          </div>
          <div className="course-layout">
            <div className="course-nav">
              {lessons.map((l) => {
                const done = completedLessons.includes(l.number);
                return (
                  <button
                    key={l.number}
                    type="button"
                    className={`course-nav-item ${selectedLesson === l.number ? 'active' : ''}`}
                    onClick={() => {
                      setSelectedLesson(l.number);
                      setQuizReply(null);
                    }}
                  >
                    <span className="mono-text">{String(l.number).padStart(2, '0')}</span>
                    <span className="course-nav-title">{l.title}</span>
                    {done && <CheckCircle2 size={14} className="accent-copy" />}
                  </button>
                );
              })}
            </div>

            {activeLesson && (
              <div className="course-detail">
                <div className="card-header-row">
                  <h4 className="lesson-heading">
                    Lesson {activeLesson.number}: {activeLesson.title}
                  </h4>
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() =>
                      onAskAssistant(
                        `Explain Cybersecurity Lesson ${activeLesson.number} ("${activeLesson.title}") in practical defensive terms with safe Linux verification commands.`,
                      )
                    }
                  >
                    <Sparkles size={13} /> Ask Gemini Tutor
                  </button>
                </div>

                <div className="stack-xs">
                  <div className="mono-label">CONCEPT</div>
                  <div className="body-copy">{activeLesson.learn}</div>
                </div>

                <div className="stack-xs">
                  <div className="mono-label">DEFENSIVE PRACTICE</div>
                  <div className="muted-copy">{activeLesson.practice}</div>
                </div>

                <div className="divider" />

                <div className="stack-xs">
                  <div className="mono-label">KNOWLEDGE CHECK</div>
                  <div className="body-copy">{activeLesson.question}</div>
                </div>

                <div className="stack-xs">
                  {activeLesson.answers.map((ans, idx) => {
                    const letter = ['a', 'b', 'c'][idx];
                    return (
                      <button
                        key={letter}
                        type="button"
                        className="btn btn-left"
                        onClick={() => submitQuiz(letter)}
                      >
                        <strong className="mono-text">{letter.toUpperCase()}.</strong> {ans}
                      </button>
                    );
                  })}
                </div>

                {quizReply && (
                  <div className={quizReply.correct ? 'success-banner' : 'error-banner'}>
                    {quizReply.message}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  // Default: Security Lab
  const okCount = checks.filter((c) => c.status === 'ok').length;
  const reviewCount = checks.filter((c) => c.status === 'review').length;

  const runMultiZoneHeatmapSample = async () => {
    const sampleIndicators = ['malicious.example.org', 'c2.example.org', '203.0.113.50'];
    const mergedIocs = [...new Set([...iocs, ...sampleIndicators])];
    if (mergedIocs.length !== iocs.length) {
      onUpdateIocs(mergedIocs);
    }
    const sampleJsonl = buildMultiZoneSampleEve();
    setEveText(sampleJsonl);
    try {
      const d = await apiJson<SuricataSummary>('/api/security/analyze-eve', token, {
        method: 'POST',
        body: { jsonl: sampleJsonl, iocs: mergedIocs },
      });
      setEveSummary(d);
    } catch (err) {
      setEveError((err as Error).message || 'Failed to parse sample telemetry');
    }
  };

  return (
    <div className="subview-scroll">
      {securityHeaderSwitch}
      <ThreatHeatmap
        matches={eveSummary?.matches ?? []}
        configuredIocCount={iocs.length}
        onRunMultiZoneSample={runMultiZoneHeatmapSample}
        onAskAssistant={onAskAssistant}
      />
      <AlertFrequencyChart
        matches={eveSummary?.matches ?? []}
        alertTimestamps={eveSummary?.alert_timestamps ?? []}
        onRunSampleTelemetry={runMultiZoneHeatmapSample}
      />
      <div className="card">
        <div className="card-header-row">
          <h3 className="card-title">
            <ShieldCheck size={17} /> Host Hardening Posture
          </h3>
          <div className="row-gap">
            <span className="inline-meta mono-text">
              {okCount} ok · {reviewCount} review · {checks.length} checks
            </span>
            <button
              type="button"
              className="btn btn-sm"
              onClick={loadSecurityData}
              disabled={loadingChecks}
            >
              <RefreshCw size={13} /> Refresh
            </button>
            <button
              type="button"
              className="btn btn-sm btn-accent"
              disabled={hostAiBusy || checks.length === 0}
              onClick={() => {
                const artifact = [
                  'HOST CHECKS:',
                  ...checks.map((c) => `- ${c.name} [${c.status}]: ${c.detail}`),
                  '',
                  osReport,
                  '',
                  sshReport,
                ].join('\n');
                runGeminiAnalyze('host_audit', artifact, setHostAiBusy, setHostAiError, setHostReport);
              }}
            >
              <Sparkles size={13} /> {hostAiBusy ? 'Analyzing...' : 'Analyze Hardening with Gemini'}
            </button>
          </div>
        </div>

        <div className="hairline-list">
          {checks.map((chk) => (
            <div key={chk.name} className="check-row">
              <div>
                <strong>{chk.name}</strong>
                <div className="muted-copy">{chk.detail}</div>
              </div>
              <SeverityTag severity={chk.status} />
            </div>
          ))}
        </div>

        {hostAiError && <div className="error-banner">{hostAiError}</div>}
        {hostReport && <TriageReportView report={hostReport} />}

        <div className="panel-grid-2">
          <div className="mono-box">{osReport}</div>
          <div className="mono-box">{sshReport}</div>
        </div>
      </div>

      <div className="panel-grid-2">
        <div className="card">
          <div className="card-header-row">
            <h3 className="card-title">
              <Code2 size={17} /> Static Code Security Auditor
            </h3>
            <div className="row-gap">
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setCodeText(SAMPLE_CODE)}
              >
                Sample
              </button>
              <label className="btn btn-sm" style={{ margin: 0 }}>
                <Upload size={13} /> File
                <input
                  type="file"
                  accept=".ts,.tsx,.js,.jsx,.py,.sh,.go,.rs,.c,.cpp,.sql,.json,.yml,.yaml"
                  hidden
                  onChange={handleCodeFile}
                />
              </label>
            </div>
          </div>
          <div className="muted-copy">
            Run deterministic offline pattern rules locally or deeper static defensive review via Gemini AI. Code is never executed.
          </div>
          <textarea
            className="textarea mono-text"
            rows={7}
            placeholder="Paste source code or config to audit for vulnerabilities..."
            value={codeText}
            onChange={(e) => setCodeText(e.target.value)}
          />
          <div className="row-between">
            <div className="row-gap">
              <button
                type="button"
                className="btn"
                disabled={!codeText.trim()}
                onClick={runOfflineCodeScan}
              >
                <ShieldCheck size={14} /> Offline Rule Scan
              </button>
              <button
                type="button"
                className="btn btn-accent"
                disabled={!codeText.trim() || codeAiBusy}
                onClick={() =>
                  runGeminiAnalyze('code_review', codeText, setCodeAiBusy, setCodeAiError, setCodeReport)
                }
              >
                <ShieldAlert size={15} /> {codeAiBusy ? 'Auditing...' : 'Gemini Security Review'}
              </button>
            </div>
            <span className="inline-meta mono-text">{codeText.length} chars</span>
          </div>
          {codeAiError && <div className="error-banner">{codeAiError}</div>}
          {offlineCodeFindings && (
            <OfflineFindingsView
              label="OFFLINE STATIC RULE SCAN (NO AI REQUIRED)"
              findings={offlineCodeFindings}
            />
          )}
          {codeReport && <TriageReportView report={codeReport} />}
        </div>

        <div className="stack-md">
          <div className="card">
            <div className="card-header-row">
              <h3 className="card-title">
                <AlertTriangle size={17} /> Threat &amp; Phishing Triage
              </h3>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setThreatText(SAMPLE_THREAT)}
              >
                Sample
              </button>
            </div>
            <textarea
              className="textarea mono-text"
              rows={5}
              placeholder="Paste suspicious email headers, alert text, or log lines for defensive triage..."
              value={threatText}
              onChange={(e) => setThreatText(e.target.value)}
            />
            <div>
              <button
                type="button"
                className="btn btn-accent"
                disabled={!threatText.trim() || threatAiBusy}
                onClick={() =>
                  runGeminiAnalyze(
                    'threat_text',
                    threatText,
                    setThreatAiBusy,
                    setThreatAiError,
                    setThreatReport,
                  )
                }
              >
                <FileSearch size={15} /> {threatAiBusy ? 'Triaging...' : 'Triage Threat with Gemini'}
              </button>
            </div>
            {threatAiError && <div className="error-banner">{threatAiError}</div>}
            {threatReport && <TriageReportView report={threatReport} />}
          </div>

          <div className="card">
            <h3 className="card-title">
              <Search size={17} /> Local IP &amp; CIDR Inspector
            </h3>
            <form onSubmit={inspectIpAddress} className="row-gap">
              <input
                className="input mono-text"
                value={ipInput}
                onChange={(e) => setIpInput(e.target.value)}
                placeholder="e.g. 192.168.1.10/24 or 2001:db8::1"
              />
              <button type="submit" className="btn btn-accent">
                Inspect
              </button>
            </form>
            {ipError && <div className="error-banner">{ipError}</div>}
            {ipReport && <div className="mono-box">{ipReport}</div>}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-header-row">
          <h3 className="card-title">
            <Box size={17} /> Docker &amp; Container Hardening Auditor
          </h3>
          <div className="row-gap">
            <span className="inline-meta mono-text">CIS Docker · ISO A.8.2 · A.8.9</span>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setDockerInput(SAMPLE_DOCKER_VULNERABLE)}
            >
              Vulnerable Sample
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setDockerInput(SAMPLE_DOCKER_HARDENED)}
            >
              Hardened Sample
            </button>
            <label className="btn btn-sm" style={{ margin: 0 }}>
              <Upload size={13} /> Upload Dockerfile / Compose
              <input
                type="file"
                accept=".yml,.yaml,.txt,.conf,Dockerfile"
                hidden
                onChange={handleDockerFile}
              />
            </label>
          </div>
        </div>
        <div className="muted-copy">
          Inspect Dockerfiles and Compose manifests offline for privileged mode, mounted docker.sock, host namespaces, root users, :latest tags, missing cap_drop/read_only, and leaked credentials.
        </div>
        <textarea
          className="textarea mono-text"
          rows={7}
          value={dockerInput}
          onChange={(e) => setDockerInput(e.target.value)}
          placeholder="Paste a Dockerfile or docker-compose.yml snippet to audit locally..."
        />
        <div className="row-between">
          <div className="row-gap">
            <button
              type="button"
              className="btn btn-accent"
              disabled={!dockerInput.trim()}
              onClick={() => runDockerAudit()}
            >
              <ShieldCheck size={14} /> Audit Container Config Offline
            </button>
            <button
              type="button"
              className="btn"
              disabled={!dockerInput.trim() || dockerAiBusy}
              onClick={() =>
                runGeminiAnalyze(
                  'code_review',
                  `Review this Dockerfile / Docker Compose configuration against CIS Docker Benchmark and ISO/IEC 27001 A.8.2 & A.8.9:\n\n${dockerInput}`,
                  setDockerAiBusy,
                  setDockerAiError,
                  setDockerReport,
                )
              }
            >
              <Sparkles size={14} /> {dockerAiBusy ? 'Auditing...' : 'Gemini Container Review'}
            </button>
          </div>
          <span className="inline-meta mono-text">{dockerInput.length} chars</span>
        </div>
        {dockerError && <div className="error-banner">{dockerError}</div>}
        {dockerAiError && <div className="error-banner">{dockerAiError}</div>}
        {dockerFindings && (
          <OfflineFindingsView
            label="OFFLINE DOCKER & CONTAINER AUDIT (CIS / ISO 27001)"
            findings={dockerFindings}
          />
        )}
        {dockerReport && <TriageReportView report={dockerReport} />}
      </div>

      <div className="panel-grid-2">
        <div className="card">
          <div className="card-header-row">
            <h3 className="card-title">
              <KeyRound size={17} /> Offline Secret &amp; Credential Leak Scanner
            </h3>
            <span className="inline-meta mono-text">ISO A.5.17 · A.8.12</span>
          </div>
          <div className="muted-copy">
            Scan .env files, config snippets, or logs locally for AWS keys, private keys, JWTs, API tokens, or hardcoded passwords without leaving the host.
          </div>
          <textarea
            className="textarea mono-text"
            rows={4}
            value={secretInput}
            onChange={(e) => setSecretInput(e.target.value)}
            placeholder="Paste config, .env snippet, or log excerpt to scan offline..."
          />
          <div>
            <button
              type="button"
              className="btn btn-accent"
              disabled={!secretInput.trim()}
              onClick={runSecretScan}
            >
              <ShieldCheck size={14} /> Scan Secrets Locally
            </button>
          </div>
          {secretError && <div className="error-banner">{secretError}</div>}
          {secretFindings && (
            <OfflineFindingsView
              label="OFFLINE SECRET EXPOSURE SCAN"
              findings={secretFindings}
            />
          )}
        </div>

        <div className="card">
          <div className="card-header-row">
            <h3 className="card-title">
              <ShieldCheck size={17} /> Offline Password Entropy Auditor
            </h3>
            <span className="inline-meta mono-text">ISO A.5.17 · NIST SP 800-63B</span>
          </div>
          <div className="muted-copy">
            Evaluate passphrase entropy bits, character sets, and common-pattern hygiene locally in memory (never logged or sent to AI).
          </div>
          <form onSubmit={runPasswordCheck} className="row-gap">
            <input
              type="password"
              className="input mono-text"
              value={passwordInput}
              onChange={(e) => setPasswordInput(e.target.value)}
              placeholder="Enter candidate passphrase to score offline..."
            />
            <button type="submit" className="btn btn-accent" disabled={!passwordInput}>
              Check Entropy
            </button>
          </form>
          {passwordError && <div className="error-banner">{passwordError}</div>}
          {passwordReport && <div className="mono-box">{passwordReport}</div>}
        </div>
      </div>
    </div>
  );
};
