export interface UserInfo {
  uid: string;
  name: string;
  age: number;
  location: string;
  ip: string;
  port: number;
  lang: string;
  isLocalMode: boolean;
}

export interface UserPreferences {
  theme: string;
  language: string;
  browser: string;
  tor_search: boolean;
  system_monitor: boolean;
  proxy_url: string;
  recent_commands: string[];
  network_iocs: string[];
  work_mode: string;
  personality: string;
  profile_name: string;
  profile_nickname: string;
  profile_about: string;
  profile_created_at: string;
  include_memory_online: boolean;
  include_knowledge_online: boolean;
  accent_color: string;
  text_size: 'compact' | 'comfortable' | 'large';
  speech_enabled: boolean;
  speech_rate: number;
  speech_volume: number;
  terms_accepted?: boolean;
  terms_accepted_at?: string | null;
}

export interface GroundingSource {
  title: string;
  uri: string;
}

export interface ChatItem {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  openUrl?: string;
  sources?: GroundingSource[];
}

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

export interface CourseLesson {
  number: number;
  title: string;
  learn: string;
  practice: string;
  question: string;
  answers: [string, string, string];
  correct: number;
  explanation: string;
}

export interface SecurityCheck {
  name: string;
  status: 'ok' | 'review' | 'unknown' | 'info';
  detail: string;
}

export interface IocMatch {
  indicator: string;
  event_type: string;
  source: string;
  destination: string;
  protocol: string;
  timestamp: string;
}

export interface SuricataSummary {
  events_seen: number;
  flow_events: number;
  protocols: Record<string, number>;
  matches: IocMatch[];
  alert_timestamps?: string[];
  offlineInsights?: string[];
}

export interface KnowledgeChunk {
  title: string;
  text: string;
}

export interface SecurityFinding {
  title: string;
  severity: 'critical' | 'high' | 'medium' | 'low' | 'info';
  detail: string;
  remediation: string;
}

export interface SecurityTriageReport {
  summary: string;
  overallSeverity: 'critical' | 'high' | 'medium' | 'low' | 'info';
  findings: SecurityFinding[];
  nextSteps: string[];
  mitreTechniques: string[];
  iso27001Controls?: string[];
  iso27003Guidance?: string;
}

export interface OfflineFinding {
  title: string;
  severity: 'high' | 'medium' | 'low' | 'info';
  isoControl: string;
  detail: string;
  remediation: string;
}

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
  explanation: string;
  remediationChecklist: string[];
}

export type IsoStatusValue = 'compliant' | 'in_progress' | 'gap' | 'not_applicable';

export interface EvaluatedIsoControl {
  id: string;
  standard: 'ISO/IEC 27001:2022' | 'ISO/IEC 27003:2017';
  theme: 'Clauses 4-10' | 'A.5 Organizational' | 'A.6 People' | 'A.7 Physical' | 'A.8 Technological';
  title: string;
  rule: string;
  iso27003Guidance: string;
  requiredEvidence: string[];
  autoSignal: 'pass' | 'attention' | 'manual';
  autoDetail: string;
  userStatus: IsoStatusValue;
  notes: string;
  updatedAt: string | null;
}

export interface Iso27003Phase {
  clause: string;
  title: string;
  purpose: string;
  implementationSteps: string[];
  deliverables: string[];
  linked27001: string[];
}

export interface IsoComplianceResponse {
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
}

export const LANGUAGE_OPTIONS: Array<{ code: string; label: string }> = [
  { code: 'en', label: 'English' },
  { code: 'uk', label: 'Українська' },
  { code: 'es', label: 'Español' },
  { code: 'fr', label: 'Français' },
  { code: 'de', label: 'Deutsch' },
  { code: 'it', label: 'Italiano' },
  { code: 'pt', label: 'Português' },
  { code: 'pl', label: 'Polski' },
  { code: 'tr', label: 'Türkçe' },
  { code: 'ar', label: 'العربية' },
  { code: 'ja', label: '日本語' },
];

export const WORK_MODES = [
  'General',
  'Developer',
  'Writer',
  'Researcher',
  'Student',
  'Cybersecurity learner',
  'Gaming',
] as const;

export const PROFILE_DESCRIPTIONS: Record<string, string> = {
  General: 'Balanced help for everyday questions and tasks.',
  Developer: 'Practical coding help, debugging, architecture, and examples.',
  Writer: 'Drafting, editing, tone, structure, and clearer language.',
  Researcher: 'Evidence-based analysis with uncertainty and source awareness.',
  Student: 'Step-by-step explanations that build understanding.',
  'Cybersecurity learner': 'Defensive security and safe, authorized lab guidance.',
  Gaming: 'Game help, PC settings, troubleshooting, and performance.',
};

export const PERSONALITIES = ['Gentleman', 'Analyst', 'Witty Butler', 'Executive'] as const;
