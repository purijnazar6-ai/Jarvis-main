import { runSecurityChecks, SecurityCheck } from './security.js';

export type IsoTheme = 'Clauses 4-10' | 'A.5 Organizational' | 'A.6 People' | 'A.7 Physical' | 'A.8 Technological';

export type IsoStatusValue = 'compliant' | 'in_progress' | 'gap' | 'not_applicable';

export interface IsoControlRule {
  id: string;
  standard: 'ISO/IEC 27001:2022' | 'ISO/IEC 27003:2017';
  theme: IsoTheme;
  title: string;
  rule: string;
  iso27003Guidance: string;
  requiredEvidence: string[];
  hostCheckNames?: string[];
}

export interface Iso27003Phase {
  clause: string;
  title: string;
  purpose: string;
  implementationSteps: string[];
  deliverables: string[];
  linked27001: string[];
}

export const ISO_27001_RULES: IsoControlRule[] = [
  {
    id: 'Clause 4',
    standard: 'ISO/IEC 27001:2022',
    theme: 'Clauses 4-10',
    title: 'Context of the organization & ISMS scope',
    rule: 'Determine internal/external issues, interested parties, legal requirements, and establish clear ISMS boundaries.',
    iso27003Guidance: 'ISO/IEC 27003 4.1–4.4: Document physical, logical, and organizational boundaries and interfaces with third parties.',
    requiredEvidence: ['ISMS Scope Statement', 'Interested Parties & Requirements Register'],
  },
  {
    id: 'Clause 6.1',
    standard: 'ISO/IEC 27001:2022',
    theme: 'Clauses 4-10',
    title: 'Risk assessment, Risk Treatment Plan & Statement of Applicability',
    rule: 'Define repeatable risk criteria, identify asset-threat-vulnerability pairs, choose treatment options, and justify Annex A inclusions/exclusions in the SoA.',
    iso27003Guidance: 'ISO/IEC 27003 6.1.2–6.1.3: Obtain risk owner sign-off on residual risks and maintain traceability between risks and Annex A controls.',
    requiredEvidence: ['Risk Assessment Methodology', 'Risk Register & Treatment Plan', 'Statement of Applicability (SoA)'],
  },
  {
    id: 'Clause 9 & 10',
    standard: 'ISO/IEC 27001:2022',
    theme: 'Clauses 4-10',
    title: 'Performance evaluation, internal audit & continual improvement',
    rule: 'Measure security control effectiveness, run periodic internal audits and management reviews, and correct nonconformities with root-cause analysis.',
    iso27003Guidance: 'ISO/IEC 27003 9.1–10.2: Define measurable KPIs/KRIs (e.g., patch SLA, audit pass rate) and verify corrective action effectiveness.',
    requiredEvidence: ['Security Metrics Report', 'Internal Audit Findings', 'Corrective Action Log'],
  },
  {
    id: 'A.5.1',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.5 Organizational',
    title: 'Policies for information security',
    rule: 'Establish, approve, publish, communicate, and periodically review an overarching information security policy and topic-specific policies.',
    iso27003Guidance: 'ISO/IEC 27003 5.2: Align policies with business objectives, assign policy owners, and record acknowledgment by staff.',
    requiredEvidence: ['Approved InfoSec Policy', 'Annual Review & Acknowledgment Records'],
  },
  {
    id: 'A.5.7',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.5 Organizational',
    title: 'Threat intelligence',
    rule: 'Collect, normalize, and analyze threat intelligence (IOCs, CVEs, attacker TTPs) to inform preventive and detective controls.',
    iso27003Guidance: 'Combine strategic, tactical (MITRE ATT&CK), and operational (IP/domain IOCs) intelligence into detection rules.',
    requiredEvidence: ['IOC Watchlist & Feed Sources', 'Suricata/SIEM Threat Correlation Logs'],
  },
  {
    id: 'A.5.15',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.5 Organizational',
    title: 'Access control',
    rule: 'Enforce need-to-know and least-privilege access rules across physical and logical assets based on business and security requirements.',
    iso27003Guidance: 'Define access control matrix per role, require formal approval for access grants, and review privileges periodically.',
    requiredEvidence: ['Access Control Policy', 'Quarterly Privilege Review Log'],
  },
  {
    id: 'A.5.17',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.5 Organizational',
    title: 'Authentication information',
    rule: 'Protect allocation, storage, and rotation of passwords, API keys, and SSH private keys; prohibit hardcoded or shared credentials.',
    iso27003Guidance: 'Enforce minimum complexity/length, secure secret storage (vaults/env), file permission 0600 on private keys, and immediate revocation on exposure.',
    requiredEvidence: ['Secret Hygiene Scan Results', 'SSH Key Permission Audit'],
    hostCheckNames: ['SSH key permissions'],
  },
  {
    id: 'A.5.24',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.5 Organizational',
    title: 'Information security incident management planning',
    rule: 'Establish incident response roles, triage severity criteria, escalation runbooks, and evidence preservation procedures.',
    iso27003Guidance: 'ISO/IEC 27003 8.1/8.2: Run tabletop exercises, keep contact trees offline-accessible, and log lessons learned.',
    requiredEvidence: ['Incident Response Runbook', 'Triage & Containment Reports'],
  },
  {
    id: 'A.6.3',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.6 People',
    title: 'Information security awareness, education and training',
    rule: 'Provide regular role-relevant security awareness and defensive training (phishing, credential hygiene, safe operations).',
    iso27003Guidance: 'ISO/IEC 27003 7.2–7.3: Track training completion and verify comprehension via assessments.',
    requiredEvidence: ['Defensive Course Quiz Completion', 'Training Curriculum Records'],
  },
  {
    id: 'A.7.4',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.7 Physical',
    title: 'Physical security monitoring & endpoint locking',
    rule: 'Monitor and protect facilities and unattended endpoints against unauthorized physical access or tampering.',
    iso27003Guidance: 'Enforce screen lock timeouts, restricted server room access, and physical tamper monitoring.',
    requiredEvidence: ['Screen-Lock Policy Config', 'Physical Access Logs'],
  },
  {
    id: 'A.8.2',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.8 Technological',
    title: 'Privileged access rights',
    rule: 'Restrict and closely monitor privileged/root accounts; separate routine operator work from administrative elevation.',
    iso27003Guidance: 'Run services and routine shells as non-root users; use audited sudo/MFA for elevation.',
    requiredEvidence: ['Service Non-Root Execution Check', 'Sudoers / Privileged Account Inventory'],
    hostCheckNames: ['User privilege'],
  },
  {
    id: 'A.8.5',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.8 Technological',
    title: 'Secure authentication',
    rule: 'Implement strong authentication mechanisms (MFA, scrypt/Argon2 password hashing, lockout/throttling against brute force).',
    iso27003Guidance: 'Use modern salted memory-hard hashing (scrypt/Argon2id), enforce MFA on remote access, and throttle failed logins.',
    requiredEvidence: ['Auth Configuration & Brute-Force Protection Verification'],
  },
  {
    id: 'A.8.8',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.8 Technological',
    title: 'Management of technical vulnerabilities',
    rule: 'Identify vulnerabilities in systems and dependencies, assess exposure, and apply security patches/kernel mitigations promptly.',
    iso27003Guidance: 'Maintain software inventory, subscribe to CVE advisories, and verify kernel mitigations (ASLR, ptrace restriction).',
    requiredEvidence: ['ASLR & Kernel Mitigation Baseline', 'Vulnerability & Patch Tracker'],
    hostCheckNames: ['Address randomization', 'Process tracing'],
  },
  {
    id: 'A.8.9',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.8 Technological',
    title: 'Configuration management',
    rule: 'Establish, document, verify, and monitor secure baseline configurations for OS, kernels, networks, and applications.',
    iso27003Guidance: 'Harden system sysctl parameters, disable unnecessary services/ports, and review baseline drift regularly.',
    requiredEvidence: ['Hardened Baseline Configuration Checklist', 'Read-Only Host Audit Snapshot'],
    hostCheckNames: ['Address randomization', 'Process tracing'],
  },
  {
    id: 'A.8.12',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.8 Technological',
    title: 'Data leakage prevention',
    rule: 'Detect and prevent unauthorized disclosure or exfiltration of sensitive data, secrets, and user records.',
    iso27003Guidance: 'Isolate tenant/user data stores, scan outbound artifacts/repos for secrets, and restrict external AI sharing unless explicitly approved.',
    requiredEvidence: ['Tenant/Session Data Isolation Check', 'Offline Secret Scan Logs'],
    hostCheckNames: ['Local data isolation'],
  },
  {
    id: 'A.8.13',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.8 Technological',
    title: 'Information backup',
    rule: 'Maintain regular, integrity-checked, isolated backups of critical data and test restoration procedures periodically.',
    iso27003Guidance: 'Follow 3-2-1 backup strategy with offline/immutable copy and documented restore drill results.',
    requiredEvidence: ['Backup Schedule Policy', 'Restore Verification Log'],
  },
  {
    id: 'A.8.15',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.8 Technological',
    title: 'Logging',
    rule: 'Produce, protect, and retain logs recording user actions, exceptions, faults, and security events; restrict log tampering.',
    iso27003Guidance: 'Restrict unprivileged access to sensitive kernel logs (dmesg_restrict=1) and centralize synchronized UTC timestamps.',
    requiredEvidence: ['Kernel Log Access Policy (dmesg_restrict)', 'Suricata EVE / Auth Log Samples'],
    hostCheckNames: ['Kernel log access'],
  },
  {
    id: 'A.8.16',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.8 Technological',
    title: 'Monitoring activities',
    rule: 'Monitor networks, systems, and applications for anomalous behavior, IOC matches, and policy violations.',
    iso27003Guidance: 'Correlate network telemetry (e.g., Suricata EVE JSONL) with IOC watchlists and alert triage playbooks.',
    requiredEvidence: ['Suricata EVE IOC Analysis Reports', 'System Resource Telemetry'],
  },
  {
    id: 'A.8.20',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.8 Technological',
    title: 'Networks security',
    rule: 'Secure, segment, and filter networks and network devices; close unneeded ports and classify internal vs external CIDRs.',
    iso27003Guidance: 'Enforce host firewalls (ufw/nftables), segment RFC1918/lab networks, and inspect ingress/egress flows.',
    requiredEvidence: ['Firewall & Port Exposure Review', 'Network Segmentation / CIDR Map'],
  },
  {
    id: 'A.8.24',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.8 Technological',
    title: 'Use of cryptography',
    rule: 'Define and enforce strong cryptographic algorithms, TLS in transit, and proper key lifecycle/permission management.',
    iso27003Guidance: 'Use modern ciphers (AES-GCM, ChaCha20, SHA-256+, Ed25519), disable weak hashes (MD5/SHA1), and protect private key files.',
    requiredEvidence: ['Cryptographic Standard Policy', 'TLS & Key Permission Checks'],
  },
  {
    id: 'A.8.28',
    standard: 'ISO/IEC 27001:2022',
    theme: 'A.8 Technological',
    title: 'Secure coding',
    rule: 'Apply secure coding principles (input validation, parameterized queries, avoiding unsafe eval/exec, output encoding) across development.',
    iso27003Guidance: 'Perform static code security reviews before merge and remediate injection, XSS, and secret-exposure patterns.',
    requiredEvidence: ['Static Code Security Review Reports', 'Secure Coding Checklist'],
  },
];

export const ISO_27003_PHASES: Iso27003Phase[] = [
  {
    clause: 'Clause 4',
    title: 'Context of the Organization',
    purpose: 'Establish why the ISMS exists, who relies on it, and exact scope boundaries.',
    implementationSteps: [
      'Identify internal issues (tech stack, Linux hosts, developer workflows) and external factors (regulations, threat landscape).',
      'List interested parties (users, customers, regulators, partners) and their security/privacy expectations.',
      'Define ISMS scope boundaries including networks, endpoints, APIs, and exclusions.',
    ],
    deliverables: ['ISMS Scope Document', 'Interested Parties Matrix'],
    linked27001: ['Clause 4', 'A.5.31'],
  },
  {
    clause: 'Clause 5',
    title: 'Leadership & Policy Governance',
    purpose: 'Ensure management accountability, policy alignment, and clear security roles.',
    implementationSteps: [
      'Publish an Information Security Policy approved by leadership and aligned with organizational risk appetite.',
      'Assign explicit ISMS roles (Information Security Officer, System Owners, SOC Analysts) with conflict-of-interest checks.',
      'Ensure adequate budget and tooling resources for continuous security operations.',
    ],
    deliverables: ['Information Security Policy', 'Roles & Responsibilities (RACI)'],
    linked27001: ['A.5.1', 'A.5.15'],
  },
  {
    clause: 'Clause 6',
    title: 'Planning, Risk Assessment & Treatment (SoA)',
    purpose: 'Systematically assess information security risks and select Annex A controls to mitigate them.',
    implementationSteps: [
      'Define risk acceptance criteria and likelihood/impact scales.',
      'Assess risks to confidentiality, integrity, and availability of key assets.',
      'Select risk treatment options (mitigate, avoid, transfer, accept) and map controls into the Statement of Applicability (SoA).',
      'Set measurable security objectives with owners, deadlines, and verification methods.',
    ],
    deliverables: ['Risk Assessment Report', 'Risk Treatment Plan (RTP)', 'Statement of Applicability (SoA)'],
    linked27001: ['Clause 6.1', 'A.5.7', 'A.8.8'],
  },
  {
    clause: 'Clause 7',
    title: 'Support, Competence & Documented Information',
    purpose: 'Build human capability, security awareness, communication plans, and controlled documentation.',
    implementationSteps: [
      'Verify operator competence and deliver recurring defensive cybersecurity training (e.g., phishing, least privilege).',
      'Maintain version-controlled, integrity-protected security procedures and runbooks.',
      'Establish internal and external crisis communication procedures.',
    ],
    deliverables: ['Training & Quiz Logs', 'Controlled Runbook Repository'],
    linked27001: ['A.6.3', 'A.8.12'],
  },
  {
    clause: 'Clause 8',
    title: 'Operation & Control Execution',
    purpose: 'Execute planned security processes, change control, and risk treatments in day-to-day operations.',
    implementationSteps: [
      'Implement operational baselines (non-root execution, ASLR, dmesg_restrict, SSH key 0600, encrypted backups).',
      'Perform static code security audits and secret scans before releasing changes.',
      'Run periodic risk assessments when major architecture or threat changes occur.',
    ],
    deliverables: ['Host Baseline Reports', 'Static Code Audit Logs', 'Incident Triage Records'],
    linked27001: ['A.8.2', 'A.8.9', 'A.8.15', 'A.8.28'],
  },
  {
    clause: 'Clause 9',
    title: 'Performance Evaluation & Internal Audit',
    purpose: 'Verify whether controls actually work through telemetry, audits, and leadership reviews.',
    implementationSteps: [
      'Monitor host telemetry, Suricata EVE IOC matches, and compliance posture metrics.',
      'Conduct independent internal audits against ISO/IEC 27001 clauses and Annex A controls.',
      'Hold formal management reviews to evaluate audit results, incidents, and residual risk trends.',
    ],
    deliverables: ['KPI/Telemetry Dashboards', 'Internal Audit Report', 'Management Review Minutes'],
    linked27001: ['Clause 9 & 10', 'A.8.16'],
  },
  {
    clause: 'Clause 10',
    title: 'Improvement & Corrective Action',
    purpose: 'Eliminate root causes of security nonconformities and continuously strengthen the ISMS.',
    implementationSteps: [
      'React promptly to control failures or incidents to contain impact.',
      'Investigate root causes so similar nonconformities do not recur.',
      'Update risk assessments, SoA justifications, and hardening baselines based on lessons learned.',
    ],
    deliverables: ['Nonconformity & Corrective Action Register', 'Updated SoA & Baselines'],
    linked27001: ['Clause 9 & 10', 'A.5.24'],
  },
];

export interface UserIsoState {
  status: IsoStatusValue;
  notes: string;
  updatedAt: string;
}

export interface EvaluatedIsoControl extends IsoControlRule {
  autoSignal: 'pass' | 'attention' | 'manual';
  autoDetail: string;
  userStatus: IsoStatusValue;
  notes: string;
  updatedAt: string | null;
}

export function evaluateIsoCompliance(
  userStates: Record<string, UserIsoState> = {},
  hostChecks?: SecurityCheck[],
): {
  controls: EvaluatedIsoControl[];
  phases: Iso27003Phase[];
  summary: {
    total: number;
    compliant: number;
    inProgress: number;
    gap: number;
    notApplicable: number;
    hostAutoPass: number;
    hostAutoAttention: number;
  };
} {
  const checks = hostChecks ?? runSecurityChecks();
  const checkMap = new Map(checks.map((c) => [c.name, c]));

  const controls: EvaluatedIsoControl[] = ISO_27001_RULES.map((rule) => {
    let autoSignal: 'pass' | 'attention' | 'manual' = 'manual';
    const matchedDetails: string[] = [];

    if (rule.hostCheckNames && rule.hostCheckNames.length > 0) {
      let anyReview = false;
      let anyOk = false;
      for (const name of rule.hostCheckNames) {
        const chk = checkMap.get(name);
        if (chk) {
          matchedDetails.push(`${chk.name}: [${chk.status.toUpperCase()}] ${chk.detail}`);
          if (chk.status === 'review') anyReview = true;
          else if (chk.status === 'ok') anyOk = true;
        }
      }
      if (anyReview) autoSignal = 'attention';
      else if (anyOk) autoSignal = 'pass';
    }

    const saved = userStates[rule.id];
    const inferredStatus: IsoStatusValue = saved
      ? saved.status
      : autoSignal === 'pass'
        ? 'compliant'
        : autoSignal === 'attention'
          ? 'gap'
          : 'in_progress';

    return {
      ...rule,
      autoSignal,
      autoDetail: matchedDetails.join(' | ') || 'Organizational/process verification required',
      userStatus: inferredStatus,
      notes: saved?.notes ?? '',
      updatedAt: saved?.updatedAt ?? null,
    };
  });

  const summary = {
    total: controls.length,
    compliant: controls.filter((c) => c.userStatus === 'compliant').length,
    inProgress: controls.filter((c) => c.userStatus === 'in_progress').length,
    gap: controls.filter((c) => c.userStatus === 'gap').length,
    notApplicable: controls.filter((c) => c.userStatus === 'not_applicable').length,
    hostAutoPass: controls.filter((c) => c.autoSignal === 'pass').length,
    hostAutoAttention: controls.filter((c) => c.autoSignal === 'attention').length,
  };

  return { controls, phases: ISO_27003_PHASES, summary };
}

export function formatIsoLookup(query: string, userStates: Record<string, UserIsoState> = {}): string {
  const q = query.trim().toLowerCase();
  const { controls, phases, summary } = evaluateIsoCompliance(userStates);

  if (q.includes('27003')) {
    const numMatch = q.match(/clause\s*(\d+)|(\b[4-9]\b|\b10\b)/);
    if (numMatch) {
      const target = `Clause ${numMatch[1] || numMatch[2]}`;
      const phase = phases.find((p) => p.clause.toLowerCase() === target.toLowerCase());
      if (phase) {
        return [
          `ISO/IEC 27003:2017 — ${phase.clause}: ${phase.title}`,
          `Purpose: ${phase.purpose}`,
          'Implementation steps:',
          ...phase.implementationSteps.map((s, i) => `${i + 1}. ${s}`),
          `Deliverables: ${phase.deliverables.join(', ')}`,
          `Linked ISO 27001 controls: ${phase.linked27001.join(', ')}`,
        ].join('\n');
      }
    }
    return [
      'ISO/IEC 27003:2017 — ISMS Implementation Guidance (Clauses 4–10):',
      ...phases.map((p) => `- ${p.clause} (${p.title}): ${p.purpose} [Deliverables: ${p.deliverables.join(', ')}]`),
      'Tip: ask "iso 27003 clause 6" for detailed step-by-step guidance.',
    ].join('\n');
  }

  // Specific control ID lookup (e.g. A.8.15 or Clause 6.1)
  const controlMatch = q.match(/\b(a\.\d+(?:\.\d+)?|clause\s*\d+(?:\.\d+)?)\b/i);
  if (controlMatch) {
    const idQuery = controlMatch[1].replace(/\s+/g, ' ').toLowerCase();
    const found = controls.find((c) => c.id.toLowerCase() === idQuery);
    if (found) {
      return [
        `${found.standard} — ${found.id}: ${found.title} (${found.theme})`,
        `Rule: ${found.rule}`,
        `ISO/IEC 27003 Guidance: ${found.iso27003Guidance}`,
        `Status: ${found.userStatus.toUpperCase()} (Auto signal: ${found.autoSignal})`,
        `Verification / Detail: ${found.autoDetail}`,
        `Required Evidence: ${found.requiredEvidence.join('; ')}`,
      ].join('\n');
    }
  }

  return [
    `ISO/IEC 27001:2022 & ISO/IEC 27003:2017 Posture (${summary.compliant}/${summary.total} compliant, ${summary.gap} gaps, ${summary.inProgress} in progress):`,
    ...controls.map(
      (c) => `- ${c.id} [${c.userStatus.toUpperCase()}] ${c.title} — ${c.rule}`,
    ),
    'Tip: ask "iso 27001 A.8.15", "iso 27003 clause 6", or "export soa".',
  ].join('\n');
}

export function exportStatementOfApplicability(userStates: Record<string, UserIsoState> = {}): string {
  const { controls, summary } = evaluateIsoCompliance(userStates);
  const date = new Date().toISOString().slice(0, 10);
  const header = [
    `# ISO/IEC 27001:2022 Statement of Applicability (SoA) & ISO/IEC 27003 Readiness`,
    `Generated: ${date}`,
    `Summary: ${summary.compliant} Compliant | ${summary.inProgress} In Progress | ${summary.gap} Gaps | ${summary.notApplicable} N/A (Total ${summary.total})`,
    '',
    '| Control | Theme | Title | Status | Automated Host Signal | Required Evidence / Notes |',
    '| --- | --- | --- | --- | --- | --- |',
  ];
  const rows = controls.map((c) => {
    const ev = c.notes ? `${c.notes} (Evidence: ${c.requiredEvidence.join(', ')})` : c.requiredEvidence.join(', ');
    return `| ${c.id} | ${c.theme} | ${c.title} | ${c.userStatus} | ${c.autoSignal} | ${ev.replace(/\|/g, '/')} |`;
  });
  return [...header, ...rows].join('\n');
}
