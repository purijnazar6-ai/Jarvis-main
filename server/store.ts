import crypto from 'node:crypto';

export const MIN_AGE = 18;
export const MAX_ATTEMPTS = 3;

export const NAME_RE = /^[\p{L}]+(?:[ '-][\p{L}]+)*$/u;
export const SPECIALS = "!@#$%^&*()-_=+[]{}|;:'\",.<>?/`~";

export interface User {
  uid: string;
  name: string;
  age: number;
  location: string;
  ip: string;
  port: number;
  salt: string;
  pwHash: string;
  lang: string;
  failed: number;
  lockedUntil: number;
}

export interface RecoveryRecord {
  name: string;
  salt: string;
  pwHash: string;
  failed: number;
  resurrected: boolean;
  recoverable: boolean;
}

export interface KnowledgeChunk {
  title: string;
  text: string;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  timestamp?: string;
  openUrl?: string;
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
  terms_accepted: boolean;
  terms_accepted_at: string | null;
  iso_control_states: Record<string, { status: 'compliant' | 'in_progress' | 'gap' | 'not_applicable'; notes: string; updatedAt: string }>;
}

export interface SessionState {
  token: string;
  uid: string;
  offline: boolean;
  workMode: string;
  history: ChatMessage[];
  stopwatchStart: number | null;
}

export interface FeedbackEntry {
  id: string;
  uid: string;
  category: string;
  message: string;
  createdAt: string;
}

export const AVAILABLE_THEMES = [
  'Dark',
  'Light',
  'Ocean',
  'Forest',
  'SOC Blue',
  'Terminal',
  'Red Team',
  'Graphite',
  'Arctic',
  'Sakura',
] as const;

export function defaultPreferences(lang = 'en', profileName = 'Local user'): UserPreferences {
  return {
    theme: 'SOC Blue',
    language: lang,
    browser: 'System default',
    tor_search: false,
    system_monitor: true,
    proxy_url: '',
    recent_commands: [],
    network_iocs: [],
    work_mode: 'Cybersecurity learner',
    personality: 'Analyst',
    profile_name: profileName,
    profile_nickname: '',
    profile_about: '',
    profile_created_at: new Date().toISOString().slice(0, 10),
    include_memory_online: false,
    include_knowledge_online: false,
    accent_color: '',
    text_size: 'comfortable',
    speech_enabled: false,
    speech_rate: 175,
    speech_volume: 1.0,
    terms_accepted: false,
    terms_accepted_at: null,
    iso_control_states: {},
  };
}

// In-memory store (replaces local JSON files for ephemeral container compatibility)
export const users = new Map<string, User>();
export const recoveryRecords = new Map<string, RecoveryRecord>();
export const sessions = new Map<string, SessionState>();
export const userNotes = new Map<string, string[]>();
export const userMemories = new Map<string, string[]>();
export const userKnowledge = new Map<string, KnowledgeChunk[]>();
export const userPreferences = new Map<string, UserPreferences>();
export const feedbackEntries: FeedbackEntry[] = [];

// Seed built-in local-mode user (matching LocalJarvisApp in gui.py)
export const LOCAL_USER: User = {
  uid: 'local-mode',
  name: 'Local user',
  age: 25,
  location: 'local',
  ip: '127.0.0.1',
  port: 8080,
  salt: '',
  pwHash: '',
  lang: 'en',
  failed: 0,
  lockedUntil: 0,
};

userPreferences.set(LOCAL_USER.uid, defaultPreferences('en', 'Local user'));

// Crypto helpers matching auth.py scrypt
export function hashPassword(password: string, saltHex: string): string {
  const salt = Buffer.from(saltHex, 'hex');
  return crypto.scryptSync(password, salt, 32, { N: 16384, r: 8, p: 1 }).toString('hex');
}

export function verifyPassword(password: string, saltHex: string, expectedHashHex: string): boolean {
  if (!saltHex || !expectedHashHex) return false;
  const candidate = Buffer.from(hashPassword(password, saltHex), 'hex');
  const expected = Buffer.from(expectedHashHex, 'hex');
  if (candidate.length !== expected.length) return false;
  return crypto.timingSafeEqual(candidate, expected);
}

export function validateName(value: string): string | null {
  return NAME_RE.test(value.trim()) ? null : 'name_bad';
}

export function validateIp(value: string): string | null {
  const trimmed = value.trim();
  // IPv4 or IPv6 check
  const ipv4 = /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;
  const ipv6 = /^([0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4}$/;
  return ipv4.test(trimmed) || ipv6.test(trimmed) ? null : 'ip_bad';
}

export function validatePort(value: string | number): string | null {
  const n = typeof value === 'number' ? value : Number(value);
  return Number.isInteger(n) && n >= 1 && n <= 65535 ? null : 'port_bad';
}

export function passwordError(value: string): string | null {
  if (value.length < 8) return 'pw_short';
  if (!/\d/.test(value)) return 'pw_digit';
  if (!/[A-Z]/.test(value)) return 'pw_upper';
  if (!/[a-z]/.test(value)) return 'pw_lower';
  if (![...value].some((c) => SPECIALS.includes(c))) return 'pw_special';
  return null;
}

export function getOrCreatePreferences(uid: string, lang = 'en', name = 'Local user'): UserPreferences {
  let prefs = userPreferences.get(uid);
  if (!prefs) {
    prefs = defaultPreferences(lang, name);
    userPreferences.set(uid, prefs);
  }
  return prefs;
}

export function getNotes(uid: string): string[] {
  return userNotes.get(uid) ?? [];
}

export function addNote(uid: string, text: string): void {
  const list = userNotes.get(uid) ?? [];
  const now = new Date();
  const stamp = `${now.toISOString().slice(0, 10)} ${now.toTimeString().slice(0, 5)}`;
  list.push(`${stamp} ${text.trim()}`);
  userNotes.set(uid, list);
}

export function clearNotes(uid: string): void {
  userNotes.delete(uid);
}

export function getMemories(uid: string): string[] {
  return userMemories.get(uid) ?? [];
}

export function rememberDetail(uid: string, detail: string): boolean {
  const normalized = detail.replace(/\s+/g, ' ').trim().slice(0, 400);
  if (!normalized) return false;
  const list = [...(userMemories.get(uid) ?? [])];
  if (!list.some((item) => item.toLowerCase() === normalized.toLowerCase())) {
    list.push(normalized);
  }
  userMemories.set(uid, list.slice(-30));
  return true;
}

export function forgetAllMemories(uid: string): void {
  userMemories.delete(uid);
}

// Local Knowledge Base (RAG) ported from rag.py
const CHUNK_CHARS = 900;
const MAX_CHUNKS = 100;

export function addKnowledgeText(uid: string, rawTitle: string, rawText: string): number {
  const title = rawTitle.replace(/\s+/g, ' ').trim().slice(0, 120);
  const text = rawText.trim().slice(0, 12000);
  if (!title || !text) return 0;

  const chunks: string[] = [];
  let remaining = text;
  while (remaining.length > 0) {
    if (remaining.length <= CHUNK_CHARS) {
      chunks.push(remaining);
      break;
    }
    let splitAt = remaining.lastIndexOf(' ', CHUNK_CHARS);
    if (splitAt < Math.floor(CHUNK_CHARS / 2)) {
      splitAt = CHUNK_CHARS;
    }
    chunks.push(remaining.slice(0, splitAt).trim());
    remaining = remaining.slice(Math.max(splitAt - 100, 1)).trim();
  }

  const existing = [...(userKnowledge.get(uid) ?? [])];
  for (const chunk of chunks) {
    if (chunk) existing.push({ title, text: chunk });
  }
  userKnowledge.set(uid, existing.slice(-MAX_CHUNKS));
  return chunks.length;
}

export function listKnowledgeTitles(uid: string): string[] {
  const docs = userKnowledge.get(uid) ?? [];
  return [...new Set(docs.map((d) => d.title))];
}

export function getKnowledgeChunks(uid: string): KnowledgeChunk[] {
  return userKnowledge.get(uid) ?? [];
}

export function searchKnowledge(uid: string, query: string, limit = 3): KnowledgeChunk[] {
  const tokenize = (s: string): string[] =>
    (s.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []);

  const terms = tokenize(query);
  if (terms.length === 0) return [];
  const docs = userKnowledge.get(uid) ?? [];
  if (docs.length === 0) return [];

  const queryTerms = new Set(terms);
  const docTokens = docs.map((d) => {
    const counts = new Map<string, number>();
    for (const tok of tokenize(d.text)) {
      counts.set(tok, (counts.get(tok) ?? 0) + 1);
    }
    return counts;
  });

  const frequencies = new Map<string, number>();
  for (const counts of docTokens) {
    for (const tok of counts.keys()) {
      frequencies.set(tok, (frequencies.get(tok) ?? 0) + 1);
    }
  }

  const scored: Array<{ score: number; doc: KnowledgeChunk }> = [];
  docs.forEach((doc, idx) => {
    const counts = docTokens[idx];
    let score = 0;
    for (const term of queryTerms) {
      const tf = counts.get(term) ?? 0;
      if (tf > 0) {
        const df = frequencies.get(term) ?? 0;
        score += (1 + docs.length / (1 + df)) * tf;
      }
    }
    if (score > 0) scored.push({ score, doc });
  });

  scored.sort((a, b) => b.score - a.score);
  return scored.slice(0, Math.max(1, Math.min(limit, 5))).map((s) => s.doc);
}

export function clearKnowledge(uid: string): void {
  userKnowledge.delete(uid);
}

export function findUserByUid(uid: string): User | null {
  if (uid === LOCAL_USER.uid) return LOCAL_USER;
  for (const u of users.values()) {
    if (u.uid === uid) return u;
  }
  return null;
}

export function createSession(uid: string, offline?: boolean): SessionState {
  const token = crypto.randomBytes(24).toString('hex');
  const prefs = getOrCreatePreferences(uid);
  const aiAvailable = Boolean(
    (process.env.GEMINI_API_KEY || '').trim() || (process.env.ANTHROPIC_API_KEY || '').trim(),
  );
  const resolvedOffline = typeof offline === 'boolean' ? offline : !aiAvailable;
  const session: SessionState = {
    token,
    uid,
    offline: resolvedOffline,
    workMode: prefs.work_mode || 'Cybersecurity learner',
    history: [],
    stopwatchStart: null,
  };
  sessions.set(token, session);
  return session;
}

export function setIsoControlState(
  uid: string,
  controlId: string,
  status: 'compliant' | 'in_progress' | 'gap' | 'not_applicable',
  notes: string,
) {
  const prefs = getOrCreatePreferences(uid);
  prefs.iso_control_states = {
    ...prefs.iso_control_states,
    [controlId]: {
      status,
      notes: notes.trim().slice(0, 500),
      updatedAt: new Date().toISOString().slice(0, 10),
    },
  };
  return prefs.iso_control_states;
}
