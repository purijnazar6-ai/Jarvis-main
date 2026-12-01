import crypto from 'node:crypto';
import path from 'node:path';
import express, { Request, Response, NextFunction } from 'express';
import {
  addKnowledgeText,
  AVAILABLE_THEMES,
  clearKnowledge,
  clearNotes,
  createSession,
  feedbackEntries,
  findUserByUid,
  forgetAllMemories,
  getKnowledgeChunks,
  getMemories,
  getNotes,
  getOrCreatePreferences,
  hashPassword,
  listKnowledgeTitles,
  LOCAL_USER,
  MAX_ATTEMPTS,
  MIN_AGE,
  passwordError,
  RecoveryRecord,
  recoveryRecords,
  rememberDetail,
  searchKnowledge,
  sessions,
  SessionState,
  setIsoControlState,
  User,
  users,
  validateIp,
  validateName,
  validatePort,
  verifyPassword,
} from './server/store.js';
import {
  LANGUAGE_NAMES,
  normalizeLanguage,
  PERSONALITIES,
  PROFILE_DESCRIPTIONS,
  t,
  WORK_MODES,
} from './server/i18n.js';
import {
  analyzeCodeOffline,
  analyzeDockerConfigOffline,
  analyzeEveOfflineInsights,
  analyzeSuricataEveContent,
  checkQuiz,
  evaluatePasswordOffline,
  getCourseLessons,
  inspectIp,
  normalizeIoc,
  osSecurityReport,
  runSecurityChecks,
  scanSecretsOffline,
  sshSecurityReport,
} from './server/security.js';
import { SECURITY_LABS, verifyLabAnswer } from './server/labs.js';
import {
  evaluateIsoCompliance,
  exportStatementOfApplicability,
  IsoStatusValue,
} from './server/isoStandards.js';
import { systemMonitor } from './server/systemMonitor.js';
import { detectAiTaskMode, handleAssistantInput, tryLocalSkill } from './server/skills.js';
import { takeDueReminders } from './server/reminders.js';
import { isAnyAiConfigured, streamAi } from './server/ai.js';
import { analyzeSecurityArtifact, GroundingSource, isGeminiConfigured } from './server/gemini.js';

const app = express();
app.use(express.json({ limit: '6mb' }));

interface AuthedRequest extends Request {
  session?: SessionState;
}

function requireSession(req: AuthedRequest, res: Response, next: NextFunction): void {
  const header = req.headers.authorization || '';
  const token = header.startsWith('Bearer ') ? header.slice(7).trim() : '';
  const session = token ? sessions.get(token) : undefined;
  if (!session) {
    res.status(401).json({ error: 'Authentication required.' });
    return;
  }
  req.session = session;
  next();
}

function sanitizeUser(user: User) {
  return {
    uid: user.uid,
    name: user.name,
    age: user.age,
    location: user.location,
    ip: user.ip,
    port: user.port,
    lang: user.lang,
    isLocalMode: user.uid === LOCAL_USER.uid,
  };
}

function requireTermsAcceptance(req: Request, res: Response): string | null {
  const body = req.body as {
    lang?: unknown;
    terms_accepted?: unknown;
    terms_accepted_at?: unknown;
  };
  const acceptedAt =
    body?.terms_accepted === true && typeof body.terms_accepted_at === 'string'
      ? body.terms_accepted_at.trim()
      : '';
  if (acceptedAt && Number.isFinite(Date.parse(acceptedAt))) {
    return acceptedAt.slice(0, 40);
  }

  const lang = normalizeLanguage(typeof body?.lang === 'string' ? body.lang : undefined);
  res.status(428).json({ error: t(lang, 'terms_required') });
  return null;
}

// ---------------------------------------------------------------------------
// Auth & Account Lifecycle
// ---------------------------------------------------------------------------
app.post('/api/auth/local', (req, res) => {
  const termsAcceptedAt = requireTermsAcceptance(req, res);
  if (!termsAcceptedAt) return;

  const lang = normalizeLanguage(typeof req.body?.lang === 'string' ? req.body.lang : undefined);
  const prefs = getOrCreatePreferences(LOCAL_USER.uid, lang, 'Local user');
  prefs.terms_accepted = true;
  prefs.terms_accepted_at = termsAcceptedAt;
  if (typeof req.body?.lang === 'string') {
    prefs.language = lang;
    LOCAL_USER.lang = lang;
  }
  const session = createSession(LOCAL_USER.uid);
  res.json({
    token: session.token,
    user: sanitizeUser(LOCAL_USER),
    preferences: prefs,
    offline: session.offline,
    workMode: session.workMode,
    aiConfigured: isAnyAiConfigured(),
    geminiConfigured: isGeminiConfigured(),
  });
});

app.post('/api/auth/register', (req, res) => {
  const termsAcceptedAt = requireTermsAcceptance(req, res);
  if (!termsAcceptedAt) return;

  const name = String(req.body?.name ?? '').trim();
  const age = Number(req.body?.age);
  const location = String(req.body?.location ?? '').trim();
  const ip = String(req.body?.ip ?? '').trim();
  const portRaw = String(req.body?.port ?? '').trim();
  const password = String(req.body?.password ?? '');
  const lang = normalizeLanguage(typeof req.body?.lang === 'string' ? req.body.lang : 'en');

  const nameErr = validateName(name);
  if (nameErr) return res.status(400).json({ error: t(lang, nameErr) });
  if (!Number.isInteger(age)) return res.status(400).json({ error: t(lang, 'age_bad') });
  if (age < MIN_AGE) return res.status(403).json({ error: t(lang, 'underage') });
  if (!location) return res.status(400).json({ error: t(lang, 'location_empty') });
  const ipErr = validateIp(ip);
  if (ipErr) return res.status(400).json({ error: t(lang, ipErr) });
  const portErr = validatePort(portRaw);
  if (portErr) return res.status(400).json({ error: t(lang, portErr) });
  const pwErr = passwordError(password);
  if (pwErr) return res.status(400).json({ error: t(lang, pwErr) });

  const key = name.toLowerCase();
  if (users.has(key) || recoveryRecords.has(key)) {
    return res.status(409).json({ error: t(lang, 'exists') });
  }

  const salt = crypto.randomBytes(16).toString('hex');
  const user: User = {
    uid: crypto.randomBytes(6).toString('hex'),
    name,
    age,
    location,
    ip,
    port: Number(portRaw),
    salt,
    pwHash: hashPassword(password, salt),
    lang,
    failed: 0,
    lockedUntil: 0,
  };
  users.set(key, user);
  const prefs = getOrCreatePreferences(user.uid, lang, name);
  prefs.terms_accepted = true;
  prefs.terms_accepted_at = termsAcceptedAt;
  const session = createSession(user.uid);

  res.status(201).json({
    message: t(lang, 'registered', { n: user.name }),
    token: session.token,
    user: sanitizeUser(user),
    preferences: prefs,
    offline: session.offline,
    workMode: session.workMode,
    aiConfigured: isAnyAiConfigured(),
    geminiConfigured: isGeminiConfigured(),
  });
});

app.post('/api/auth/login', (req, res) => {
  const termsAcceptedAt = requireTermsAcceptance(req, res);
  if (!termsAcceptedAt) return;

  const name = String(req.body?.name ?? '').trim();
  const password = String(req.body?.password ?? '');
  const lang = normalizeLanguage(typeof req.body?.lang === 'string' ? req.body.lang : 'en');
  const key = name.toLowerCase();
  const user = users.get(key);

  if (!user) {
    hashPassword(password || 'dummy', '00'.repeat(16));
    return res.status(401).json({ error: t(lang, 'login_fail', { left: MAX_ATTEMPTS }) });
  }

  if (verifyPassword(password, user.salt, user.pwHash)) {
    user.failed = 0;
    user.lockedUntil = 0;
    const prefs = getOrCreatePreferences(user.uid, user.lang, user.name);
    prefs.terms_accepted = true;
    prefs.terms_accepted_at = termsAcceptedAt;
    const session = createSession(user.uid);
    return res.json({
      token: session.token,
      user: sanitizeUser(user),
      preferences: prefs,
      offline: session.offline,
      workMode: session.workMode,
      aiConfigured: isAnyAiConfigured(),
      geminiConfigured: isGeminiConfigured(),
    });
  }

  user.failed += 1;
  if (user.failed >= MAX_ATTEMPTS) {
    const existingRec = recoveryRecords.get(key);
    if (!existingRec) {
      recoveryRecords.set(key, {
        name: user.name,
        salt: user.salt,
        pwHash: user.pwHash,
        failed: 0,
        resurrected: false,
        recoverable: true,
      });
    } else {
      existingRec.salt = '';
      existingRec.pwHash = '';
      existingRec.recoverable = false;
    }
    clearNotes(user.uid);
    forgetAllMemories(user.uid);
    clearKnowledge(user.uid);
    users.delete(key);
    return res.status(401).json({
      deleted: true,
      recoverable: !existingRec,
      error: t(lang, existingRec ? 'account_deleted_forever' : 'account_deleted_recoverable'),
    });
  }

  const left = MAX_ATTEMPTS - user.failed;
  const warning = left === 1 ? ` ${t(lang, 'last_login_attempt')}` : '';
  return res.status(401).json({
    error: `${t(lang, 'login_fail', { left })}${warning}`,
  });
});

app.post('/api/auth/resurrect', (req, res) => {
  const termsAcceptedAt = requireTermsAcceptance(req, res);
  if (!termsAcceptedAt) return;

  const name = String(req.body?.name ?? '').trim();
  const password = String(req.body?.password ?? '');
  const age = Number(req.body?.age);
  const location = String(req.body?.location ?? '').trim();
  const ip = String(req.body?.ip ?? '').trim();
  const portRaw = String(req.body?.port ?? '').trim();
  const lang = normalizeLanguage(typeof req.body?.lang === 'string' ? req.body.lang : 'en');

  const key = name.toLowerCase();
  const record: RecoveryRecord | undefined = recoveryRecords.get(key);
  if (!record || !record.recoverable) {
    hashPassword(password || 'dummy', '00'.repeat(16));
    return res.status(401).json({ error: t(lang, 'account_deleted_forever') });
  }

  if (!verifyPassword(password, record.salt, record.pwHash)) {
    record.failed += 1;
    if (record.failed >= MAX_ATTEMPTS) {
      record.salt = '';
      record.pwHash = '';
      record.recoverable = false;
      return res.status(401).json({ error: t(lang, 'account_deleted_forever') });
    }
    const left = MAX_ATTEMPTS - record.failed;
    const warning = left === 1 ? ` ${t(lang, 'last_recovery_attempt')}` : '';
    return res.status(401).json({ error: `${t(lang, 'recovery_fail', { left })}${warning}` });
  }

  if (!Number.isInteger(age) || age < MIN_AGE) {
    return res.status(400).json({ error: t(lang, 'underage') });
  }
  if (!location) return res.status(400).json({ error: t(lang, 'location_empty') });
  const ipErr = validateIp(ip);
  if (ipErr) return res.status(400).json({ error: t(lang, ipErr) });
  const portErr = validatePort(portRaw);
  if (portErr) return res.status(400).json({ error: t(lang, portErr) });

  const user: User = {
    uid: crypto.randomBytes(6).toString('hex'),
    name: record.name,
    age,
    location,
    ip,
    port: Number(portRaw),
    salt: record.salt,
    pwHash: record.pwHash,
    lang,
    failed: 0,
    lockedUntil: 0,
  };
  users.set(key, user);
  record.salt = '';
  record.pwHash = '';
  record.failed = 0;
  record.recoverable = false;
  record.resurrected = true;

  const prefs = getOrCreatePreferences(user.uid, lang, user.name);
  prefs.terms_accepted = true;
  prefs.terms_accepted_at = termsAcceptedAt;
  const session = createSession(user.uid);
  res.json({
    message: t(lang, 'account_resurrected', { n: user.name }),
    token: session.token,
    user: sanitizeUser(user),
    preferences: prefs,
    offline: session.offline,
    workMode: session.workMode,
    aiConfigured: isAnyAiConfigured(),
    geminiConfigured: isGeminiConfigured(),
  });
});

app.post('/api/auth/logout', requireSession, (req: AuthedRequest, res) => {
  if (req.session) sessions.delete(req.session.token);
  res.json({ ok: true });
});

app.delete('/api/auth/account', requireSession, (req: AuthedRequest, res) => {
  const session = req.session!;
  const user = findUserByUid(session.uid);
  if (!user || user.uid === LOCAL_USER.uid) {
    return res.status(400).json({ error: 'Local guest session cannot be deleted.' });
  }
  const key = user.name.toLowerCase();
  users.delete(key);
  const rec = recoveryRecords.get(key);
  if (rec) {
    rec.salt = '';
    rec.pwHash = '';
    rec.recoverable = false;
  }
  clearNotes(user.uid);
  forgetAllMemories(user.uid);
  clearKnowledge(user.uid);
  sessions.delete(session.token);
  res.json({ ok: true });
});

// ---------------------------------------------------------------------------
// Assistant Session, Chat, Modes & Preferences
// ---------------------------------------------------------------------------
app.get('/api/meta', (_req, res) => {
  res.json({
    themes: AVAILABLE_THEMES,
    languages: LANGUAGE_NAMES,
    workModes: WORK_MODES,
    profileDescriptions: PROFILE_DESCRIPTIONS,
    personalities: PERSONALITIES,
    aiConfigured: isAnyAiConfigured(),
    geminiConfigured: isGeminiConfigured(),
  });
});

app.post('/api/assistant/message', requireSession, async (req: AuthedRequest, res) => {
  const session = req.session!;
  const text = String(req.body?.text ?? '');
  try {
    const result = await handleAssistantInput(text, session);
    const prefs = getOrCreatePreferences(session.uid);
    res.json({
      reply: result.reply,
      openUrl: result.openUrl,
      timer: result.timer,
      recent_commands: prefs.recent_commands,
      notes_count: getNotes(session.uid).length,
      memories_count: getMemories(session.uid).length,
    });
  } catch (err) {
    res.status(502).json({ error: (err as Error).message || 'AI request failed.' });
  }
});

app.post('/api/assistant/stream', requireSession, async (req: AuthedRequest, res) => {
  const session = req.session!;
  const text = String(req.body?.text ?? '');
  const useSearchGrounding = Boolean(req.body?.useGrounding);
  const prefs = getOrCreatePreferences(session.uid);
  const lang = prefs.language || 'en';

  res.setHeader('Content-Type', 'text/event-stream; charset=utf-8');
  res.setHeader('Cache-Control', 'no-cache, no-transform');
  res.setHeader('Connection', 'keep-alive');
  res.flushHeaders?.();

  const sendEvent = (payload: Record<string, unknown>) => {
    res.write(`data: ${JSON.stringify(payload)}\n\n`);
  };

  try {
    const local = await tryLocalSkill(text, session);
    if (local) {
      sendEvent({
        done: true,
        reply: local.reply,
        openUrl: local.openUrl,
        timer: local.timer,
        sources: local.sources,
        recent_commands: prefs.recent_commands,
      });
      res.end();
      return;
    }

    if (session.offline) {
      sendEvent({
        done: true,
        reply: t(lang, 'offline_unknown'),
        recent_commands: prefs.recent_commands,
      });
      res.end();
      return;
    }

    const { taskMode, prompt } = detectAiTaskMode(text);
    let full = '';
    let collectedSources: GroundingSource[] = [];
    for await (const item of streamAi(prompt, session, taskMode, { useSearchGrounding })) {
      if (item.chunk) {
        full += item.chunk;
        sendEvent({ chunk: item.chunk });
      }
      if (item.sources) {
        collectedSources = item.sources;
      }
    }
    sendEvent({
      done: true,
      reply: full.trim(),
      sources: collectedSources,
      recent_commands: prefs.recent_commands,
    });
    res.end();
  } catch (err) {
    sendEvent({
      error: (err as Error).message || 'AI streaming request failed.',
    });
    res.end();
  }
});

app.post('/api/assistant/clear-chat', requireSession, (req: AuthedRequest, res) => {
  req.session!.history = [];
  res.json({ ok: true });
});

app.post('/api/assistant/mode', requireSession, (req: AuthedRequest, res) => {
  const session = req.session!;
  if (typeof req.body?.offline === 'boolean') {
    session.offline = req.body.offline;
  }
  if (typeof req.body?.workMode === 'string' && (WORK_MODES as readonly string[]).includes(req.body.workMode)) {
    session.workMode = req.body.workMode;
    const prefs = getOrCreatePreferences(session.uid);
    prefs.work_mode = req.body.workMode;
  }
  res.json({ offline: session.offline, workMode: session.workMode });
});

app.get('/api/preferences', requireSession, (req: AuthedRequest, res) => {
  res.json(getOrCreatePreferences(req.session!.uid));
});

app.put('/api/preferences', requireSession, (req: AuthedRequest, res) => {
  const session = req.session!;
  const prefs = getOrCreatePreferences(session.uid);
  const body = req.body ?? {};

  if (typeof body.theme === 'string' && (AVAILABLE_THEMES as readonly string[]).includes(body.theme)) {
    prefs.theme = body.theme;
  }
  if (typeof body.language === 'string') {
    prefs.language = normalizeLanguage(body.language);
  }
  if (typeof body.work_mode === 'string' && (WORK_MODES as readonly string[]).includes(body.work_mode)) {
    prefs.work_mode = body.work_mode;
    session.workMode = body.work_mode;
  }
  if (typeof body.personality === 'string' && (PERSONALITIES as readonly string[]).includes(body.personality)) {
    prefs.personality = body.personality;
  }
  if (typeof body.profile_name === 'string' && body.profile_name.trim()) {
    prefs.profile_name = body.profile_name.trim().slice(0, 60);
  }
  if (typeof body.profile_nickname === 'string') {
    prefs.profile_nickname = body.profile_nickname.trim().replace(/^@+/, '').slice(0, 30);
  }
  if (typeof body.profile_about === 'string') {
    prefs.profile_about = body.profile_about.trim().slice(0, 160);
  }
  if (typeof body.system_monitor === 'boolean') {
    prefs.system_monitor = body.system_monitor;
  }
  if (typeof body.include_memory_online === 'boolean') {
    prefs.include_memory_online = body.include_memory_online;
  }
  if (typeof body.include_knowledge_online === 'boolean') {
    prefs.include_knowledge_online = body.include_knowledge_online;
  }
  if (typeof body.tor_search === 'boolean') {
    prefs.tor_search = body.tor_search;
  }
  if (typeof body.accent_color === 'string') {
    prefs.accent_color = /^#[0-9a-fA-F]{6}$/.test(body.accent_color) ? body.accent_color : '';
  }
  if (body.text_size === 'compact' || body.text_size === 'comfortable' || body.text_size === 'large') {
    prefs.text_size = body.text_size;
  }
  if (typeof body.speech_enabled === 'boolean') {
    prefs.speech_enabled = body.speech_enabled;
  }
  if (typeof body.speech_rate === 'number') {
    prefs.speech_rate = Math.min(300, Math.max(80, Math.round(body.speech_rate)));
  }
  if (typeof body.speech_volume === 'number') {
    prefs.speech_volume = Math.min(1, Math.max(0, body.speech_volume));
  }
  if (typeof body.terms_accepted === 'boolean') {
    prefs.terms_accepted = body.terms_accepted;
    prefs.terms_accepted_at = body.terms_accepted
      ? typeof body.terms_accepted_at === 'string' && body.terms_accepted_at
        ? body.terms_accepted_at.slice(0, 40)
        : new Date().toISOString()
      : null;
  }
  if (Array.isArray(body.network_iocs)) {
    const valid: string[] = [];
    for (const item of body.network_iocs) {
      if (typeof item === 'string') {
        try {
          const norm = normalizeIoc(item);
          if (!valid.includes(norm)) valid.push(norm);
        } catch {
          // ignore
        }
      }
    }
    prefs.network_iocs = valid.slice(0, 500);
  }

  res.json(prefs);
});

// ---------------------------------------------------------------------------
// Memory, Notes, Knowledge Base (RAG), Feedback
// ---------------------------------------------------------------------------
app.get('/api/memory', requireSession, (req: AuthedRequest, res) => {
  res.json({ items: getMemories(req.session!.uid), notes: getNotes(req.session!.uid) });
});

app.post('/api/memory', requireSession, (req: AuthedRequest, res) => {
  const detail = String(req.body?.detail ?? '');
  const saved = rememberDetail(req.session!.uid, detail);
  res.json({ saved, items: getMemories(req.session!.uid) });
});

app.delete('/api/memory', requireSession, (req: AuthedRequest, res) => {
  forgetAllMemories(req.session!.uid);
  res.json({ items: [] });
});

app.get('/api/knowledge', requireSession, (req: AuthedRequest, res) => {
  const uid = req.session!.uid;
  res.json({ titles: listKnowledgeTitles(uid), chunks: getKnowledgeChunks(uid) });
});

app.post('/api/knowledge', requireSession, (req: AuthedRequest, res) => {
  const uid = req.session!.uid;
  const title = String(req.body?.title ?? '');
  const text = String(req.body?.text ?? '');
  const chunksAdded = addKnowledgeText(uid, title, text);
  res.json({ chunksAdded, titles: listKnowledgeTitles(uid), chunks: getKnowledgeChunks(uid) });
});

app.post('/api/knowledge/search', requireSession, (req: AuthedRequest, res) => {
  const query = String(req.body?.query ?? '');
  const matches = searchKnowledge(req.session!.uid, query, 5);
  res.json({ matches });
});

app.delete('/api/knowledge', requireSession, (req: AuthedRequest, res) => {
  clearKnowledge(req.session!.uid);
  res.json({ titles: [], chunks: [] });
});

app.post('/api/feedback', requireSession, (req: AuthedRequest, res) => {
  const category = String(req.body?.category ?? 'General').slice(0, 60);
  const message = String(req.body?.message ?? '').trim().slice(0, 2000);
  if (!message) return res.status(400).json({ error: 'Feedback message cannot be empty.' });
  const entry = {
    id: crypto.randomBytes(6).toString('hex'),
    uid: req.session!.uid,
    category,
    message,
    createdAt: new Date().toISOString(),
  };
  feedbackEntries.push(entry);
  res.status(201).json({ entry });
});

// ---------------------------------------------------------------------------
// System Monitor & Cybersecurity Suite
// ---------------------------------------------------------------------------
app.get('/api/system/metrics', requireSession, (req: AuthedRequest, res) => {
  const prefs = getOrCreatePreferences(req.session!.uid);
  if (!prefs.system_monitor) {
    return res.json({ disabled: true });
  }
  res.json({ disabled: false, snapshot: systemMonitor.sample() });
});

app.get('/api/reminders/due', requireSession, (req: AuthedRequest, res) => {
  res.json({ reminders: takeDueReminders(req.session!.uid) });
});

app.get('/api/security/checks', requireSession, (_req, res) => {
  res.json({
    checks: runSecurityChecks(),
    osReport: osSecurityReport(),
    sshReport: sshSecurityReport(),
  });
});

app.post('/api/security/inspect-ip', requireSession, (req, res) => {
  const address = String(req.body?.address ?? '');
  try {
    res.json({ report: inspectIp(address) });
  } catch (err) {
    res.status(400).json({ error: (err as Error).message });
  }
});

app.post('/api/security/analyze-eve', requireSession, (req: AuthedRequest, res) => {
  const jsonl = String(req.body?.jsonl ?? '');
  const prefs = getOrCreatePreferences(req.session!.uid);
  const iocs = Array.isArray(req.body?.iocs) ? req.body.iocs.map(String) : prefs.network_iocs;
  try {
    const summary = analyzeSuricataEveContent(jsonl, iocs);
    const offlineInsights = analyzeEveOfflineInsights(summary, jsonl);
    res.json({ ...summary, offlineInsights });
  } catch (err) {
    res.status(400).json({ error: (err as Error).message });
  }
});

app.get('/api/security/course', requireSession, (req: AuthedRequest, res) => {
  const prefs = getOrCreatePreferences(req.session!.uid);
  const lessons = getCourseLessons(prefs.language);
  res.json({ lessons });
});

app.post('/api/security/course/quiz', requireSession, (req: AuthedRequest, res) => {
  const prefs = getOrCreatePreferences(req.session!.uid);
  const number = Number(req.body?.lesson);
  const answer = String(req.body?.answer ?? '');
  res.json(checkQuiz(number, answer, prefs.language));
});

app.get('/api/security/iso', requireSession, (req: AuthedRequest, res) => {
  const prefs = getOrCreatePreferences(req.session!.uid);
  const evaluation = evaluateIsoCompliance(prefs.iso_control_states || {});
  res.json(evaluation);
});

app.put('/api/security/iso/status', requireSession, (req: AuthedRequest, res) => {
  const session = req.session!;
  const controlId = String(req.body?.controlId ?? '').trim();
  const status = req.body?.status as IsoStatusValue;
  const notes = String(req.body?.notes ?? '');
  if (!controlId || !['compliant', 'in_progress', 'gap', 'not_applicable'].includes(status)) {
    return res.status(400).json({ error: 'Valid controlId and status are required.' });
  }
  const states = setIsoControlState(session.uid, controlId, status, notes);
  res.json(evaluateIsoCompliance(states));
});

app.get('/api/security/iso/export-soa', requireSession, (req: AuthedRequest, res) => {
  const prefs = getOrCreatePreferences(req.session!.uid);
  const markdown = exportStatementOfApplicability(prefs.iso_control_states || {});
  res.json({ markdown });
});

app.get('/api/security/labs', requireSession, (_req, res) => {
  res.json({ labs: SECURITY_LABS });
});

app.post('/api/security/labs/verify', requireSession, (req, res) => {
  const labId = String(req.body?.labId ?? '').trim();
  const answerIndex = Number(req.body?.answerIndex);
  if (!labId || !Number.isInteger(answerIndex)) {
    return res.status(400).json({ error: 'Valid labId and answerIndex are required.' });
  }
  const result = verifyLabAnswer(labId, answerIndex);
  if (!result.found) {
    return res.status(404).json({ error: result.message });
  }
  return res.json(result);
});

app.post('/api/security/offline-scan', requireSession, (req, res) => {
  const kind = req.body?.kind;
  const content = String(req.body?.content ?? '');
  if (!content.trim()) {
    return res.status(400).json({ error: 'Provide content to scan locally.' });
  }
  if (kind === 'secrets') {
    return res.json({ findings: scanSecretsOffline(content) });
  }
  if (kind === 'code') {
    return res.json({ findings: analyzeCodeOffline(content) });
  }
  if (kind === 'docker') {
    return res.json({ findings: analyzeDockerConfigOffline(content) });
  }
  if (kind === 'password') {
    return res.json({ report: evaluatePasswordOffline(content) });
  }
  return res.status(400).json({ error: 'Invalid offline scan kind.' });
});

app.post('/api/ai/security-analyze', requireSession, async (req: AuthedRequest, res) => {
  const session = req.session!;
  if (session.offline) {
    return res.status(400).json({ error: 'Gemini AI triage requires Gemini AI mode to be enabled.' });
  }
  const kind = req.body?.kind;
  const content = String(req.body?.content ?? '').trim();
  if (
    kind !== 'code_review' &&
    kind !== 'suricata_eve' &&
    kind !== 'host_audit' &&
    kind !== 'threat_text' &&
    kind !== 'iso_gap'
  ) {
    return res.status(400).json({ error: 'Invalid security artifact kind.' });
  }
  if (!content) {
    return res.status(400).json({ error: 'Please provide artifact content to analyze.' });
  }
  try {
    const prefs = getOrCreatePreferences(session.uid);
    const report = await analyzeSecurityArtifact({
      kind,
      content,
      language: prefs.language,
    });
    res.json({ report });
  } catch (err) {
    res.status(502).json({ error: (err as Error).message || 'Gemini security analysis failed.' });
  }
});

// ---------------------------------------------------------------------------
// Vite Dev Middleware or Production Static Server
// ---------------------------------------------------------------------------
const PORT = Number(process.env.PORT || 3000);
const HOST = process.env.HOST || '127.0.0.1';

async function startServer() {
  if (process.env.NODE_ENV !== 'production') {
    const { createServer: createViteServer } = await import('vite');
    const vite = await createViteServer({
      server: { middlewareMode: true, hmr: false },
      appType: 'spa',
    });
    // HMR is disabled in this runtime; provide a WebSocket-free @vite/client shim
    app.get('/@vite/client', (_req, res) => {
      res.type('application/javascript').send(`
const sheetsMap = new Map();
export function updateStyle(id, content) {
  let style = sheetsMap.get(id);
  if (!style) {
    style = document.createElement('style');
    style.setAttribute('type', 'text/css');
    style.setAttribute('data-vite-dev-id', id);
    style.textContent = content;
    document.head.appendChild(style);
    sheetsMap.set(id, style);
  } else {
    style.textContent = content;
  }
}
export function removeStyle(id) {
  const style = sheetsMap.get(id);
  if (style) {
    style.remove();
    sheetsMap.delete(id);
  }
}
export function createHotContext() {
  return {
    data: {},
    accept() {},
    prune() {},
    dispose() {},
    decline() {},
    invalidate() {},
    on() {},
    off() {},
    send() {},
  };
}
export function injectQuery(url, queryToInject) {
  if (url[0] !== '.' && url[0] !== '/') return url;
  const pathname = url.replace(/[?#].*$/, '');
  const { search, hash } = new URL(url, 'http://vite.dev');
  return pathname + '?' + queryToInject + (search ? '&' + search.slice(1) : '') + (hash || '');
}
export class ErrorOverlay extends HTMLElement {}
`);
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.resolve(process.cwd(), 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req, res) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  }

  app.listen(PORT, HOST, () => {
    console.log(`B.U.T.L.E.R. listening on http://${HOST}:${PORT}`);
  });
}

startServer();
