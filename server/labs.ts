// SPDX-License-Identifier: MIT

export interface SecurityLabScenario {
  id: string;
  number: number;
  title: string;
  category: 'Container Security' | 'SOC & Network' | 'Secrets Hygiene' | 'Secure Coding' | 'ISO 27001/27003';
  difficulty: 'Foundational' | 'Intermediate' | 'Advanced';
  isoControls: string[];
  mitreRef: string;
  objective: string;
  artifactType: 'docker' | 'eve' | 'secrets' | 'code' | 'iso';
  artifact: string;
  question: string;
  options: [string, string, string];
  correctIndex: number;
  explanation: string;
  remediationChecklist: string[];
}

export const SECURITY_LABS: SecurityLabScenario[] = [
  {
    id: 'lab-docker-breakout',
    number: 1,
    title: 'Container Breakout & Docker Socket Hardening',
    category: 'Container Security',
    difficulty: 'Intermediate',
    isoControls: ['A.8.2', 'A.8.9', 'A.8.20'],
    mitreRef: 'T1611 (Escape to Host)',
    objective:
      'Audit this Compose definition and identify the two settings that grant root-equivalent host breakout capability, then inspect it with the Docker Hardening Auditor.',
    artifactType: 'docker',
    artifact: `services:
  api:
    image: node:latest
    privileged: true
    network_mode: host
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
    environment:
      API_SECRET: "hardcoded-prod-secret-991"`,
    question:
      'Which combination fixes the highest-severity container escape risks in this manifest?',
    options: [
      'Keep privileged: true but change image tag to node:22',
      'Remove privileged: true and /var/run/docker.sock mount, drop ALL capabilities, set read_only: true and no-new-privileges: true',
      'Set restart: always and expose port 2375 without TLS',
    ],
    correctIndex: 1,
    explanation:
      'privileged: true and mounting /var/run/docker.sock allow trivial container-to-host root escalation. Hardening requires dropping all Linux capabilities, disabling privilege escalation, and passing secrets only via runtime env/secrets.',
    remediationChecklist: [
      'Pin an explicit base image version (e.g. node:22-alpine) instead of :latest',
      'Run container as a dedicated non-root USER in Dockerfile',
      'Set cap_drop: ["ALL"], security_opt: ["no-new-privileges:true"], and read_only: true',
    ],
  },
  {
    id: 'lab-suricata-c2',
    number: 2,
    title: 'Suricata C2 Beacon & DNS Tunnel Triage',
    category: 'SOC & Network',
    difficulty: 'Intermediate',
    isoControls: ['A.8.16', 'A.5.7', 'A.8.20'],
    mitreRef: 'T1071 (Application Layer Protocol)',
    objective:
      'Trace the affected internal workstation zone and outbound indicator across DNS, HTTP, and TLS telemetry without disrupting clean segments.',
    artifactType: 'eve',
    artifact: `{"timestamp":"2026-12-01T06:10:01Z","event_type":"dns","src_ip":"192.168.1.42","dest_ip":"1.1.1.1","proto":"UDP","dns":{"rrname":"malicious.example.org"}}
{"timestamp":"2026-12-01T06:10:08Z","event_type":"tls","src_ip":"192.168.1.42","dest_ip":"203.0.113.50","proto":"TCP","tls":{"sni":"c2.example.org"}}
{"timestamp":"2026-12-01T06:11:19Z","event_type":"alert","src_ip":"192.168.1.42","dest_ip":"203.0.113.50","proto":"TCP"}`,
    question:
      'After confirming repeated DNS + TLS IOC hits from 192.168.1.42 to 203.0.113.50, what is the safest first containment action?',
    options: [
      'Delete all Suricata logs immediately to save disk space',
      'Isolate 192.168.1.42 from lateral network access, block 203.0.113.50 / c2.example.org at egress firewall, and preserve logs as evidence',
      'Reboot the DNS resolver without notifying the host owner',
    ],
    correctIndex: 1,
    explanation:
      'ISO/IEC 27001 A.5.24–A.5.28 & A.8.16 require isolating compromised endpoints, blocking verified C2 egress indicators, and preserving forensic logs intact.',
    remediationChecklist: [
      'Quarantine host 192.168.1.42 on Corp LAN VLAN',
      'Add egress DNS sinkhole / firewall block for malicious.example.org and 203.0.113.50',
      'Capture volatile process & persistence state before re-imaging',
    ],
  },
  {
    id: 'lab-secret-leak',
    number: 3,
    title: 'Credential Leak & .dockerignore Hygiene',
    category: 'Secrets Hygiene',
    difficulty: 'Foundational',
    isoControls: ['A.5.17', 'A.8.12', 'A.8.9'],
    mitreRef: 'T1552 (Unsecured Credentials)',
    objective:
      'Identify exposed credentials in a leaked container build context and verify how to prevent future image-layer leaks.',
    artifactType: 'secrets',
    artifact: `NODE_ENV=production
DATABASE_URL=postgres://admin:S3cur3P@ss99@db.internal:5432/prod
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
GEMINI_API_KEY=AIzaSyDummyExampleKey12345678901234567`,
    question:
      'If this .env file was accidentally copied into a Docker build before adding .dockerignore, what is required?',
    options: [
      'Only delete .env locally and rebuild the image',
      'Rotate every exposed credential immediately, purge affected image layers from registries, and add .env* to .dockerignore and .gitignore',
      'Compress the image with gzip so strings are hidden',
    ],
    correctIndex: 1,
    explanation:
      'Any credential ever committed or baked into a container image layer must be treated as compromised: rotate credentials first, then block future leaks with .dockerignore and runtime secret injection.',
    remediationChecklist: [
      'Revoke and rotate PostgreSQL password, AWS IAM key, and API keys immediately',
      'Add .env and .env.* (except .env.example) to .dockerignore and .gitignore',
      'Run the Offline Secret Scanner in CI prior to container builds',
    ],
  },
  {
    id: 'lab-cmd-injection',
    number: 4,
    title: 'Eliminating OS Command Injection in Node APIs',
    category: 'Secure Coding',
    difficulty: 'Intermediate',
    isoControls: ['A.8.28', 'A.8.26'],
    mitreRef: 'T1059 (Command and Scripting Interpreter)',
    objective:
      'Review this Express route statically (never execute untrusted input) and eliminate shell metacharacter injection.',
    artifactType: 'code',
    artifact: `app.get('/ping', (req, res) => {
  const host = String(req.query.host || '');
  exec('ping -c 1 ' + host, (err, stdout) => {
    if (err) return res.status(500).send(err.message);
    res.send(stdout);
  });
});`,
    question:
      'Which defensive change eliminates OS command injection here?',
    options: [
      'Replace exec() shell concatenation with strict IPv4/hostname allowlist validation and execFile("ping", ["-c", "1", host]) with shell: false',
      'Only strip semicolons from req.query.host before passing to exec()',
      'Switch from HTTP GET to HTTP POST',
    ],
    correctIndex: 0,
    explanation:
      'Blacklisting semicolons can be bypassed with backticks, $(), pipes, or newlines. Using an argument-array API (execFile with shell: false) plus strict input allowlisting removes shell interpretation entirely.',
    remediationChecklist: [
      'Validate host strictly against an IP/hostname allowlist',
      'Never spawn a shell with concatenated user input',
      'Apply least privilege and container cap_drop so processes lack raw socket excess',
    ],
  },
  {
    id: 'lab-iso-audit',
    number: 5,
    title: 'ISO/IEC 27001 & 27003 Audit Gap Closure',
    category: 'ISO 27001/27003',
    difficulty: 'Advanced',
    isoControls: ['Clause 9', 'Clause 10', 'A.8.15', 'A.5.17'],
    mitreRef: 'ISMS Corrective Action (PDCA)',
    objective:
      'Close open Linux baseline and ISMS operational gaps under ISO/IEC 27003 Clauses 9–10 and export an auditable Statement of Applicability.',
    artifactType: 'iso',
    artifact: `[REVIEW] SSH key permissions: ~/.ssh permissions 0755 allow group/other access
[GAP] A.8.15 Logging: Audit log retention policy undocumented
[GAP] A.8.9 Configuration management: Container runs without read_only or USER`,
    question:
      'Under ISO/IEC 27003 Clause 10 (Improvement), how should these three findings be closed?',
    options: [
      'Mark all three controls Not Applicable without justification',
      'Fix root causes (chmod 700 ~/.ssh, document log retention, harden container config), record evidence notes, re-verify signals, and update the Statement of Applicability',
      'Disable SSH checks in the monitoring dashboard',
    ],
    correctIndex: 1,
    explanation:
      'ISO/IEC 27003 Clause 10 requires addressing nonconformity root causes, verifying effectiveness of corrective actions, and updating ISMS documentation & Statement of Applicability evidence.',
    remediationChecklist: [
      'Enforce chmod 700 ~/.ssh and chmod 600 ~/.ssh/id_*',
      'Document centralized log retention & tampering protection under A.8.15',
      'Export updated Statement of Applicability (.md) after re-verifying host checks',
    ],
  },
];

export function verifyLabAnswer(
  labId: string,
  answerIndex: number,
): { found: boolean; correct: boolean; message: string; checklist?: string[] } {
  const lab = SECURITY_LABS.find((l) => l.id === labId);
  if (!lab) {
    return { found: false, correct: false, message: 'Lab scenario not found.' };
  }
  const correct = answerIndex === lab.correctIndex;
  return {
    found: true,
    correct,
    message: correct
      ? `Verified — ${lab.explanation}`
      : `Not quite. Review the artifact closely: ${lab.explanation}`,
    checklist: correct ? lab.remediationChecklist : undefined,
  };
}
