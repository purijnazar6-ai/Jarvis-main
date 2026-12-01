// SPDX-License-Identifier: MIT
import React from 'react';
import { SecurityTriageReport } from '../types';

export function SeverityTag({ severity }: { severity: string }) {
  const norm = severity.toLowerCase();
  const cls =
    norm === 'critical' || norm === 'high'
      ? 'sev-high'
      : norm === 'medium'
        ? 'sev-medium'
        : norm === 'low' || norm === 'ok'
          ? 'sev-ok'
          : 'sev-info';
  return <span className={`sev-label ${cls}`}>{norm.toUpperCase()}</span>;
}

export const TriageReportView: React.FC<{
  report: SecurityTriageReport;
  heading?: string;
}> = ({ report, heading = 'GEMINI SECURITY ASSESSMENT' }) => (
  <div className="triage-report">
    <div className="row-between">
      <div className="mono-label">{heading}</div>
      <SeverityTag severity={report.overallSeverity} />
    </div>
    <div className="body-copy">{report.summary}</div>

    {report.mitreTechniques.length > 0 && (
      <div className="inline-meta mono-text">
        MITRE ATT&amp;CK: {report.mitreTechniques.join(' · ')}
      </div>
    )}

    {report.iso27001Controls && report.iso27001Controls.length > 0 && (
      <div className="inline-meta mono-text">
        ISO/IEC 27001: {report.iso27001Controls.join(' · ')}
      </div>
    )}

    {report.iso27003Guidance && (
      <div className="remediation-line">
        <span className="mono-label">ISO/IEC 27003 Guidance:</span> {report.iso27003Guidance}
      </div>
    )}

    {report.findings.length > 0 && (
      <div className="hairline-list">
        {report.findings.map((f, idx) => (
          <div key={idx} className="hairline-item">
            <div className="row-between">
              <strong>{f.title}</strong>
              <SeverityTag severity={f.severity} />
            </div>
            <div className="muted-copy">{f.detail}</div>
            <div className="remediation-line">
              <span className="mono-label">Remediation:</span> {f.remediation}
            </div>
          </div>
        ))}
      </div>
    )}

    {report.nextSteps.length > 0 && (
      <div className="stack-xs">
        <div className="mono-label">NEXT STEPS</div>
        <ol className="clean-ol">
          {report.nextSteps.map((step, idx) => (
            <li key={idx}>{step}</li>
          ))}
        </ol>
      </div>
    )}
  </div>
);
