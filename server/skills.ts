import crypto from 'node:crypto';
import {
  addKnowledgeText,
  addNote,
  clearKnowledge,
  clearNotes,
  findUserByUid,
  forgetAllMemories,
  getMemories,
  getNotes,
  getOrCreatePreferences,
  listKnowledgeTitles,
  rememberDetail,
  searchKnowledge,
  SessionState,
} from './store.js';
import { LANGUAGE_NAMES, t, toBcp47Locale } from './i18n.js';
import {
  analyzeCodeOffline,
  analyzeDockerConfigOffline,
  checkQuiz,
  courseOutline,
  evaluatePasswordOffline,
  formatSecurityChecks,
  getLessonText,
  inspectIp,
  lookupPortOffline,
  osSecurityReport,
  runSecurityChecks,
  scanSecretsOffline,
  sshSecurityReport,
} from './security.js';
import { exportStatementOfApplicability, formatIsoLookup } from './isoStandards.js';
import { formatBytes, systemMonitor } from './systemMonitor.js';
import { askAi } from './ai.js';

export interface SkillResponse {
  reply: string;
  openUrl?: string;
  timer?: { seconds: number; label: string; kind: 'timer' | 'focus' };
  sources?: Array<{ title: string; uri: string }>;
}

// ---------------------------------------------------------------------------
// Safe arithmetic parser (recursive descent, never eval)
// ---------------------------------------------------------------------------
const CALC_WORDS: Array<[string, string]> = [
  ['multiplied by', '*'],
  ['помножити на', '*'],
  ['times', '*'],
  ['multiplicado por', '*'],
  ['multiplié par', '*'],
  ['geteilt durch', '/'],
  ['diviso per', '/'],
  ['dividido por', '/'],
  ['dividido entre', '/'],
  ['podzielić przez', '/'],
  ['podzielone przez', '/'],
  ['to the power of', '**'],
  ['elevado a', '**'],
  ['puissance de', '**'],
  ['do potęgi', '**'],
  ['elevato alla', '**'],
  ['divided by', '/'],
  ['поділити на', '/'],
  ['divisé par', '/'],
  ['vezes', '*'],
  ['razy', '*'],
  ['çarpı', '*'],
  ['bölü', '/'],
  ['üzeri', '**'],
  ['hoch', '**'],
  ['mal', '*'],
  ['per', '*'],
  ['por', '*'],
  ['fois', '*'],
  ['plus', '+'],
  ['плюс', '+'],
  ['más', '+'],
  ['moins', '-'],
  ['мінус', '-'],
  ['menos', '-'],
  ['minus', '-'],
  ['mniej', '-'],
  ['più', '+'],
  ['mais', '+'],
  ['artı', '+'],
  ['eksi', '-'],
  ['meno', '-'],
  ['modulo', '%'],
  ['mod', '%'],
  ['掛ける', '*'],
  ['かける', '*'],
  ['割る', '/'],
  ['足す', '+'],
  ['たす', '+'],
  ['引く', '-'],
  ['ひく', '-'],
];

type Token =
  | { type: 'num'; value: number }
  | { type: 'op'; value: string }
  | { type: 'paren'; value: '(' | ')' };

function tokenizeCalc(input: string): Token[] {
  const tokens: Token[] = [];
  let i = 0;
  while (i < input.length) {
    const ch = input[i];
    if (/\s/.test(ch)) {
      i++;
      continue;
    }
    if (/\d/.test(ch) || (ch === '.' && /\d/.test(input[i + 1] ?? ''))) {
      let numStr = '';
      let dotCount = 0;
      while (i < input.length && (/\d/.test(input[i]) || input[i] === '.')) {
        if (input[i] === '.') dotCount++;
        if (dotCount > 1) throw new Error('Invalid number');
        numStr += input[i++];
      }
      const value = Number(numStr);
      if (!Number.isFinite(value)) throw new Error('Invalid number');
      tokens.push({ type: 'num', value });
      continue;
    }
    if (ch === '(' || ch === ')') {
      tokens.push({ type: 'paren', value: ch });
      i++;
      continue;
    }
    if (input.startsWith('**', i) || input.startsWith('//', i)) {
      tokens.push({ type: 'op', value: input.slice(i, i + 2) });
      i += 2;
      continue;
    }
    if ('+-*/%^'.includes(ch)) {
      tokens.push({ type: 'op', value: ch === '^' ? '**' : ch });
      i++;
      continue;
    }
    throw new Error(`Unexpected character: ${ch}`);
  }
  return tokens;
}

export function safeCalc(expr: string): number {
  let text = expr.toLowerCase().trim().replace(/\?+$/, '');
  for (const [word, sym] of CALC_WORDS) {
    text = text.replaceAll(word, ` ${sym} `);
  }
  text = text.replace(/×/g, '*').replace(/÷/g, '/');
  // Also replace isolated 'x' between spaces/numbers
  text = text.replace(/(?<=\d|\))\s*x\s*(?=\d|\()/g, ' * ');

  const tokens = tokenizeCalc(text);
  if (tokens.length === 0) throw new Error('Empty expression');
  let pos = 0;

  const peek = (): Token | undefined => tokens[pos];
  const consume = (): Token => tokens[pos++];

  function parseAddSub(): number {
    let left = parseMulDiv();
    while (peek()?.type === 'op' && (peek()?.value === '+' || peek()?.value === '-')) {
      const op = consume().value;
      const right = parseMulDiv();
      left = op === '+' ? left + right : left - right;
    }
    return left;
  }

  function parseMulDiv(): number {
    let left = parsePow();
    while (
      peek()?.type === 'op' &&
      (peek()?.value === '*' || peek()?.value === '/' || peek()?.value === '//' || peek()?.value === '%')
    ) {
      const op = consume().value;
      const right = parsePow();
      if ((op === '/' || op === '//' || op === '%') && right === 0) {
        throw new Error('Division by zero');
      }
      if (op === '*') left *= right;
      else if (op === '/') left /= right;
      else if (op === '//') left = Math.floor(left / right);
      else left %= right;
    }
    return left;
  }

  function parsePow(): number {
    const base = parseUnary();
    if (peek()?.type === 'op' && peek()?.value === '**') {
      consume();
      const exp = parsePow();
      if (Math.abs(exp) > 100) throw new Error('Exponent too large');
      return base ** exp;
    }
    return base;
  }

  function parseUnary(): number {
    if (peek()?.type === 'op' && (peek()?.value === '+' || peek()?.value === '-')) {
      const op = consume().value;
      const val = parseUnary();
      return op === '-' ? -val : val;
    }
    return parsePrimary();
  }

  function parsePrimary(): number {
    const tok = peek();
    if (!tok) throw new Error('Unexpected end of expression');
    if (tok.type === 'num') {
      consume();
      return tok.value;
    }
    if (tok.type === 'paren' && tok.value === '(') {
      consume();
      const val = parseAddSub();
      const close = consume();
      if (!close || close.type !== 'paren' || close.value !== ')') {
        throw new Error('Mismatched parenthesis');
      }
      return val;
    }
    throw new Error('Invalid syntax');
  }

  const result = parseAddSub();
  if (pos !== tokens.length || !Number.isFinite(result)) {
    throw new Error('Invalid expression');
  }
  return result;
}

function formatNumber(x: number): string {
  if (Number.isInteger(x) && Math.abs(x) < 1e15) return String(x);
  return Number(x.toPrecision(10)).toString();
}

// ---------------------------------------------------------------------------
// Unit conversion
// ---------------------------------------------------------------------------
const UNIT_FACTORS: Record<string, [string, number]> = {
  km: ['distance', 1000],
  kilometer: ['distance', 1000],
  kilometers: ['distance', 1000],
  kilometre: ['distance', 1000],
  kilometres: ['distance', 1000],
  m: ['distance', 1],
  meter: ['distance', 1],
  meters: ['distance', 1],
  metre: ['distance', 1],
  metres: ['distance', 1],
  cm: ['distance', 0.01],
  mm: ['distance', 0.001],
  ft: ['distance', 0.3048],
  foot: ['distance', 0.3048],
  feet: ['distance', 0.3048],
  in: ['distance', 0.0254],
  inch: ['distance', 0.0254],
  inches: ['distance', 0.0254],
  mi: ['distance', 1609.344],
  mile: ['distance', 1609.344],
  miles: ['distance', 1609.344],
  kg: ['mass', 1],
  kilogram: ['mass', 1],
  kilograms: ['mass', 1],
  g: ['mass', 0.001],
  gram: ['mass', 0.001],
  grams: ['mass', 0.001],
  lb: ['mass', 0.45359237],
  lbs: ['mass', 0.45359237],
  pound: ['mass', 0.45359237],
  pounds: ['mass', 0.45359237],
  oz: ['mass', 0.028349523125],
  ounce: ['mass', 0.028349523125],
  ounces: ['mass', 0.028349523125],
  l: ['volume', 1],
  liter: ['volume', 1],
  liters: ['volume', 1],
  litre: ['volume', 1],
  litres: ['volume', 1],
  ml: ['volume', 0.001],
  milliliter: ['volume', 0.001],
  milliliters: ['volume', 0.001],
  gallon: ['volume', 3.785411784],
  gallons: ['volume', 3.785411784],
  c: ['temperature', 1],
  '°c': ['temperature', 1],
  celsius: ['temperature', 1],
  f: ['temperature', 1],
  '°f': ['temperature', 1],
  fahrenheit: ['temperature', 1],
  k: ['temperature', 1],
  kelvin: ['temperature', 1],
};

const TEMP_KEY: Record<string, 'c' | 'f' | 'k'> = {
  c: 'c',
  '°c': 'c',
  celsius: 'c',
  f: 'f',
  '°f': 'f',
  fahrenheit: 'f',
  k: 'k',
  kelvin: 'k',
};

const SITES: Record<string, string> = {
  youtube: 'https://www.youtube.com',
  google: 'https://www.google.com',
  github: 'https://github.com',
  gmail: 'https://mail.google.com',
  wikipedia: 'https://www.wikipedia.org',
  maps: 'https://maps.google.com',
};

const JOKES = [
  'There are 10 kinds of people: those who understand binary and those who don’t.',
  'A SQL query walks into a bar, sees two tables and asks: can I join you?',
  'Why do programmers prefer dark mode? Because light attracts bugs.',
  'It works on my machine. Then we’ll ship your machine.',
  'I’d tell you a UDP joke, but you might not get it.',
  'There’s no place like 127.0.0.1.',
  'Debugging: being the detective in a crime movie where you are also the murderer.',
];

function formatDuration(seconds: number): string {
  const sTotal = Math.round(seconds);
  const h = Math.floor(sTotal / 3600);
  const m = Math.floor((sTotal % 3600) / 60);
  const s = sTotal % 60;
  return [h ? `${h}h` : '', m ? `${m}m` : '', s || !(h || m) ? `${s}s` : '']
    .filter(Boolean)
    .join(' ');
}

function parseDuration(text: string): number {
  const rx = /(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)\b/gi;
  let total = 0;
  for (const match of text.matchAll(rx)) {
    const amount = parseFloat(match[1]);
    const unit = match[2].toLowerCase();
    const mult = unit.startsWith('h') ? 3600 : unit.startsWith('m') ? 60 : 1;
    total += amount * mult;
  }
  return total;
}

export function detectAiTaskMode(rawText: string): {
  taskMode: 'general' | 'code_review' | 'analysis';
  prompt: string;
} {
  const text = rawText.trim();
  const codeReviewMatch = text.match(
    /^(?:analyze|review|check|проаналізуй|перевір) (?:this )?code\s*[:\n]+([\s\S]+)$|^(?:проаналізуй|перевір) код\s*[:\n]+([\s\S]+)$/i,
  );
  if (codeReviewMatch) {
    return {
      taskMode: 'code_review',
      prompt: (codeReviewMatch[1] || codeReviewMatch[2] || '').trim(),
    };
  }
  const analyzeMatch = text.match(/^(?:analyze|analyse|analysis)\s*[:\n]+\s*([\s\S]+)$/i);
  if (analyzeMatch) {
    return {
      taskMode: 'analysis',
      prompt: analyzeMatch[1].trim(),
    };
  }
  return { taskMode: 'general', prompt: text };
}

export async function tryLocalSkill(rawText: string, session: SessionState): Promise<SkillResponse | null> {
  const text = rawText.trim();
  const user = findUserByUid(session.uid);
  const prefs = getOrCreatePreferences(session.uid);
  const lang = prefs.language || user?.lang || 'en';

  if (!text) {
    return { reply: t(lang, 'ai_input_empty') };
  }

  // Record recent command
  if (!prefs.recent_commands.some((c) => c.toLowerCase() === text.toLowerCase())) {
    prefs.recent_commands = [text, ...prefs.recent_commands].slice(0, 10);
  }

  // 1. Who am I
  if (
    /^(?:who am i|what(?:'s| is) my name|quién soy|qui suis-je|wer bin ich|chi sono|quem sou eu|kim jestem|ben kimim|من أنا|хто я|私は誰|私の名前は何)\??$/i.test(
      text,
    )
  ) {
    const name = prefs.profile_name || user?.name || 'Local user';
    return {
      reply: t(lang, 'who', {
        name,
        age: user?.age ?? 25,
        loc: user?.location ?? 'local',
      }),
    };
  }

  // 2. Help
  if (
    /^(?:help|what can you do|ayuda|aide|hilfe|aiuto|ajuda|pomoc|yardım|مساعدة|допомога|що ти вмієш|ヘルプ|使い方)\??$/i.test(
      text,
    )
  ) {
    const isUk = lang === 'uk';
    const title = isUk ? 'Доступні функції:' : 'Available functions:';
    const header = isUk ? '| Функція | Що вона робить |' : '| Function | What it does |';
    const commands: Array<[string, string]> = isUk
      ? [
          ['Калькулятор і конвертер', 'Обчислює вирази та переводить одиниці.'],
          ['Дата й час', 'Показує поточну дату, час і зворотний відлік до дати.'],
          ['Таймер, секундомір і фокус', 'Запускає таймери та сесії фокусування.'],
          ['Нотатки й пам’ять', 'Зберігає нотатки та вподобання, які можна переглянути або видалити.'],
          ['Стан і характеристики ПК', 'Показує локальну інформацію про систему та комп’ютер.'],
          ['Кібербезпека', 'Відкриває навчальний курс і виконує локальні перевірки лише для читання.'],
          ['База знань', 'Зберігає текст і шукає в локальних матеріалах.'],
        ]
      : [
          ['Calculator and converter', 'Evaluates expressions and converts units.'],
          ['Date and time', 'Shows the current date, time, and countdown to a date.'],
          ['Timer, stopwatch, and focus', 'Runs timers and focus sessions.'],
          ['Notes and memory', 'Saves notes and preferences that you can review or clear.'],
          ['System and PC info', 'Shows local information about your system and computer.'],
          ['Cybersecurity', 'Provides a learning course, hands-on labs, host/Docker audits, EVE triage, and read-only checks.'],
          ['Knowledge base', 'Stores text and searches your local materials.'],
        ];
    if (!session.offline) {
      commands.push(
        isUk
          ? ['Пошук, погода й сайти', 'Шукає в інтернеті, показує погоду та відкриває підтримувані сайти.']
          : ['Search, weather, and websites', 'Searches the web, gets weather, and opens supported sites.'],
        isUk
          ? ['ШІ-помічник (Gemini)', 'Відповідає на запитання, аналізує код та події безпеки за наявності ШІ.']
          : ['AI assistant (Gemini)', 'Answers cybersecurity and technical questions, reviews code, and triages logs.'],
      );
    }
    const rows = commands.map(([n, d]) => `| ${n} | ${d} |`).join('\n');
    return { reply: `${title}\n${header}\n| --- | --- |\n${rows}` };
  }

  // 3. Memory skills
  const rememberMatch = text.match(/^(?:remember(?: that)?|save to memory|覚えて(?:いて)?|記憶して)\s+(.+)$/i);
  if (rememberMatch) {
    return {
      reply: rememberDetail(session.uid, rememberMatch[1]) ? t(lang, 'memory_saved') : t(lang, 'memory_empty'),
    };
  }
  if (
    /^(?:what do you remember(?: about me)?|show memory|read memory|що ти пам'ятаєш|що ти пам’ятаєш|何を覚えている)\??$/i.test(
      text,
    )
  ) {
    const items = getMemories(session.uid);
    return {
      reply: items.length
        ? t(lang, 'memory_list', { items: items.map((i) => `• ${i}`).join('\n') })
        : t(lang, 'memory_empty_list'),
    };
  }
  if (/^(?:forget (?:everything|all memories)|clear memory|забудь усе|очисти пам'ять|очисти пам’ять|記憶を消去)\.?$/i.test(text)) {
    forgetAllMemories(session.uid);
    return { reply: t(lang, 'memory_cleared') };
  }

  // 4. Local Knowledge Base (RAG)
  const kAddMatch = text.match(/^(?:knowledge add|add to knowledge)\s+([^:\n]{1,120})\s*:\s*([\s\S]+)$/i);
  if (kAddMatch) {
    const chunks = addKnowledgeText(session.uid, kAddMatch[1], kAddMatch[2]);
    return {
      reply: chunks ? `Saved locally in ${chunks} knowledge chunk(s).` : 'No knowledge text was provided.',
    };
  }
  const kSearchMatch = text.match(/^(?:knowledge search|search knowledge)\s+(.+)$/i);
  if (kSearchMatch) {
    const matches = searchKnowledge(session.uid, kSearchMatch[1]);
    if (!matches.length) return { reply: 'No matching local knowledge found.' };
    return { reply: matches.map((m) => `[${m.title}] ${m.text}`).join('\n\n') };
  }
  if (/^(?:knowledge list|list knowledge)$/i.test(text)) {
    const titles = listKnowledgeTitles(session.uid);
    return { reply: titles.length ? `Local knowledge: ${titles.join(', ')}` : 'Your local knowledge base is empty.' };
  }
  if (/^(?:clear knowledge|forget knowledge)$/i.test(text)) {
    clearKnowledge(session.uid);
    return { reply: 'Local knowledge cleared.' };
  }

  // 5. Code Review & Text Analysis (run deterministic offline audit if offline, or defer to AI)
  const detectedTask = detectAiTaskMode(text);
  if (detectedTask.taskMode !== 'general') {
    if (session.offline) {
      if (detectedTask.taskMode === 'code_review') {
        const findings = analyzeCodeOffline(detectedTask.prompt);
        if (findings.length === 0) {
          return {
            reply:
              'Offline static rule scan: no obvious hardcoded secrets, eval/exec, or injection patterns matched. Switch to Gemini AI mode for deep semantic review.',
          };
        }
        return {
          reply: [
            `Offline static rule scan (${findings.length} pattern(s) flagged):`,
            ...findings.map(
              (f) => `- [${f.severity.toUpperCase()}] ${f.title} (${f.isoControl})\n  ${f.detail}\n  Fix: ${f.remediation}`,
            ),
          ].join('\n'),
        };
      }
      return { reply: 'Semantic text analysis needs Gemini AI mode enabled.' };
    }
    return null;
  }

  // 6. Daily briefing
  if (/^(?:daily briefing|morning briefing|daily brief|план на день|ранковий звіт|今日の概要)\??$/i.test(text)) {
    const now = new Date();
    const snap = systemMonitor.sample();
    const status = t(lang, 'status', { os: snap.os_label, py: snap.node_version });
    return {
      reply: t(lang, 'daily_brief', {
        date: now.toLocaleDateString(toBcp47Locale(lang), {
          weekday: 'long',
          year: 'numeric',
          month: 'long',
          day: 'numeric',
        }),
        time: now.toTimeString().slice(0, 5),
        mode: t(lang, session.offline ? 'brief_offline' : 'brief_online'),
        status,
      }),
    };
  }

  // 7. Time, Date, Days until
  if (
    /^(?:what(?:'s| is) )?the time\b|^what time is it|^(?:qué hora es|quelle heure est-il|wie spät ist es|che ore sono|que horas são|która godzina|saat kaç|كم الساعة|котра година|скільки часу|який час|今何時|現在時刻)/i.test(
      text,
    )
  ) {
    const now = new Date();
    return { reply: t(lang, 'time', { t: now.toTimeString().slice(0, 5) }) };
  }
  if (
    /^(?:what(?:'s| is) )?(?:the )?(?:date|day)(?: today)?\b|^what day is it|^today'?s date\??$|^(?:qué fecha es|cuál es la fecha|quelle est la date|welches datum|che data è|qual é a data|jaka jest data|bugünün tarihi|ما تاريخ اليوم)|^яка (?:сьогодні )?дата|^який (?:сьогодні )?день|^今日の日付|^今日は何日/i.test(
      text,
    )
  ) {
    const now = new Date();
    const d = now.toLocaleDateString(toBcp47Locale(lang), {
      weekday: 'long',
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    });
    return { reply: t(lang, 'date', { d }) };
  }
  const daysUntilMatch = text.match(/^(?:how many )?days (?:until|to|till) (\d{4}-\d{2}-\d{2})$/i);
  if (daysUntilMatch) {
    const target = new Date(`${daysUntilMatch[1]}T00:00:00`);
    if (Number.isNaN(target.getTime())) {
      return { reply: "That date doesn't look valid. Use YYYY-MM-DD." };
    }
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const delta = Math.round((target.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));
    if (delta > 0) return { reply: `${delta} day(s) until ${daysUntilMatch[1]}.` };
    if (delta === 0) return { reply: "That's today!" };
    return { reply: `${daysUntilMatch[1]} was ${-delta} day(s) ago.` };
  }

  // 8. System status & Computer specs
  if (
    /^(?:system (?:status|info)|how is (?:my|the) (?:system|computer)|what (?:os|system) am i (?:on|using)|estado del sistema|état du système|systemstatus|stato del sistema|estado do sistema|stan systemu|sistem durumu|حالة النظام|стан системи|システム状態)\??$/i.test(
      text,
    )
  ) {
    const snap = systemMonitor.sample();
    let info = t(lang, 'status', { os: snap.os_label, py: snap.node_version });
    if (snap.cpu_percent !== null && snap.memory_percent !== null) {
      info += `, CPU ${snap.cpu_percent.toFixed(0)}%, RAM ${snap.memory_percent.toFixed(0)}%`;
    }
    return { reply: info };
  }

  if (
    /^(?:pc characteristics|pc specs|computer characteristics|computer specs|hardware info|hardware specifications|system specs|my computer specs|gaming pc specs|game system specs|характеристики (?:мого )?(?:комп'ютера|комп’ютера|пк)|інформація про (?:комп'ютер|комп’ютер|систему)|характеристики для ігор|PC仕様|コンピューター仕様|PC情報|ゲーム用PC仕様|ゲーム環境)\??$/i.test(
      text,
    )
  ) {
    const snap = systemMonitor.sample();
    return {
      reply: t(lang, 'computer_info', {
        os: snap.os_label,
        architecture: snap.architecture,
        cpu: snap.cpu_model,
        gpu: snap.gpu_temperature_c !== null ? `Integrated/Discrete (${snap.gpu_temperature_c.toFixed(0)} °C)` : t(lang, 'unknown'),
        cores: snap.cores,
        memory: formatBytes(snap.memory_total_bytes),
        disk: formatBytes(snap.disk_total_bytes),
      }),
    };
  }

  // 9. Cybersecurity Course & Read-Only Security Checks
  if (/^(?:(?:cybersecurity|security) course|курс(?: з)? кібербезпеки)$/i.test(text)) {
    return { reply: courseOutline(lang) };
  }
  const lessonMatch = text.match(/^(?:(?:cybersecurity|security) lesson\s+(\d+)|урок кібербезпеки\s+(\d+))$/i);
  if (lessonMatch) {
    const num = parseInt(lessonMatch[1] || lessonMatch[2], 10);
    return { reply: getLessonText(num, lang) };
  }
  const quizMatch = text.match(/^(?:(?:cybersecurity|security) quiz\s+(\d+)\s+([abc])|тест кібербезпеки\s+(\d+)\s+([abc]))$/i);
  if (quizMatch) {
    const num = parseInt(quizMatch[1] || quizMatch[3], 10);
    const ans = quizMatch[2] || quizMatch[4];
    return { reply: checkQuiz(num, ans, lang).message };
  }
  if (/^(?:os security|system security|system information|інформація про ос|інформація про систему)\??$/i.test(text)) {
    return { reply: osSecurityReport() };
  }
  if (/^(?:ssh security|check ssh|перевір ssh|безпека ssh)\??$/i.test(text)) {
    return { reply: sshSecurityReport() };
  }
  const ipMatch = text.match(/^(?:(?:ip info|inspect ip|ip address|інформація ip|аналіз ip)\s+(.+))$/i);
  if (ipMatch) {
    try {
      return { reply: inspectIp(ipMatch[1]) };
    } catch (err) {
      return { reply: `Could not inspect IP address: ${(err as Error).message}` };
    }
  }
  if (/^(?:security check|local security check|check security|перевір безпеку|перевірка безпеки|セキュリティチェック)\??$/i.test(text)) {
    return { reply: formatSecurityChecks(runSecurityChecks()) };
  }
  if (/^(?:security checklist|hardening checklist|secure my computer|контрольний список безпеки|захисти комп'ютер|セキュリティの基本)\??$/i.test(text)) {
    return { reply: t(lang, 'security_checklist') };
  }
  if (/^(?:kali lab|set up (?:a )?kali lab|kali vm guide|лабораторія kali|Kaliラボ)\??$/i.test(text)) {
    return { reply: t(lang, 'kali_lab') };
  }

  // 9b. ISO/IEC 27001 & ISO/IEC 27003 + Offline Security Utilities
  if (/^export\s+soa$/i.test(text)) {
    return { reply: exportStatementOfApplicability(prefs.iso_control_states || {}) };
  }
  if (/^(?:iso\s*(?:\/?\s*iec)?\s*(?:27001|27003)|iso\s+(?:audit|compliance|rules))\b/i.test(text)) {
    return { reply: formatIsoLookup(text, prefs.iso_control_states || {}) };
  }
  const dockerAuditMatch = text.match(/^(?:audit\s+docker|docker\s+security|check\s+dockerfile|audit\s+compose)\s*[:\n]+\s*([\s\S]+)$/i);
  if (dockerAuditMatch) {
    const findings = analyzeDockerConfigOffline(dockerAuditMatch[1]);
    return {
      reply: [
        `Offline Docker & Container Hardening Audit (${findings.length} item(s)):`,
        ...findings.map(
          (f) => `- [${f.severity.toUpperCase()}] ${f.title} (${f.isoControl})\n  ${f.detail}\n  Remediation: ${f.remediation}`,
        ),
      ].join('\n'),
    };
  }
  const secretScanMatch = text.match(/^(?:scan|check)\s+secrets?\s*[:\n]+\s*([\s\S]+)$/i);
  if (secretScanMatch) {
    const findings = scanSecretsOffline(secretScanMatch[1]);
    if (findings.length === 0) {
      return { reply: 'Offline secret scan: no exposed API keys, private keys, JWTs, or database URIs detected.' };
    }
    return {
      reply: [
        `Offline secret scan found ${findings.length} potential exposure(s):`,
        ...findings.map((f) => `- [${f.severity.toUpperCase()}] ${f.title} (${f.isoControl})\n  Remediation: ${f.remediation}`),
      ].join('\n'),
    };
  }
  const pwCheckMatch = text.match(/^(?:check|test|audit)\s+password\s+(.+)$/i);
  if (pwCheckMatch) {
    return { reply: evaluatePasswordOffline(pwCheckMatch[1]) };
  }
  const portMatch = text.match(/^(?:port|inspect port|check port)\s+(\d{1,5})$/i);
  if (portMatch) {
    return { reply: lookupPortOffline(parseInt(portMatch[1], 10)) };
  }
  const hashMatch = text.match(/^(sha256|sha512)\s+([\s\S]+)$/i);
  if (hashMatch) {
    const algo = hashMatch[1].toLowerCase();
    const digest = crypto.createHash(algo).update(hashMatch[2], 'utf-8').digest('hex');
    return { reply: `${algo.toUpperCase()}: ${digest}` };
  }
  const b64Match = text.match(/^base64\s+(encode|decode)\s+([\s\S]+)$/i);
  if (b64Match) {
    const mode = b64Match[1].toLowerCase();
    const payload = b64Match[2].trim();
    if (mode === 'encode') {
      return { reply: Buffer.from(payload, 'utf-8').toString('base64') };
    }
    return { reply: Buffer.from(payload, 'base64').toString('utf-8') };
  }
  const hexMatch = text.match(/^hex\s+(encode|decode)\s+([\s\S]+)$/i);
  if (hexMatch) {
    const mode = hexMatch[1].toLowerCase();
    const payload = hexMatch[2].trim();
    if (mode === 'encode') {
      return { reply: Buffer.from(payload, 'utf-8').toString('hex') };
    }
    return { reply: Buffer.from(payload, 'hex').toString('utf-8') };
  }

  // 10. Calculator
  const calcMatch = text.match(
    /^(?:calculate|calc|compute|calcula|calcule|berechne|calcola|oblicz|hesapla|احسب|порахуй|скільки буде|what(?:'s| is)|how much is|計算)\s+(.+)$/i,
  );
  if (calcMatch) {
    try {
      const value = safeCalc(calcMatch[1]);
      return { reply: formatNumber(value) };
    } catch {
      // Only return calc_fail if it actually looked like math, otherwise pass to AI
      if (/^[\d\s.+\-*/%^()]+$/.test(calcMatch[1].replace(/\?$/, ''))) {
        return { reply: t(lang, 'calc_fail') };
      }
    }
  }

  // 11. Unit conversion
  const convertMatch = text.match(
    /^(?:convert|convierte|convertis|umrechnen|converti|converter|przelicz|dönüştür|حوّل|переведи|変換)\s+(-?\d+(?:\.\d+)?)\s*([\w°]+)\s+(?:to|into|en|vers|in|a|na|do|в|у|から)\s+([\w°]+)$/i,
  );
  if (convertMatch) {
    const amount = parseFloat(convertMatch[1]);
    const src = convertMatch[2].toLowerCase();
    const dst = convertMatch[3].toLowerCase();
    const srcInfo = UNIT_FACTORS[src];
    const dstInfo = UNIT_FACTORS[dst];
    if (!srcInfo || !dstInfo || srcInfo[0] !== dstInfo[0] || Math.abs(amount) > 1e100) {
      return { reply: t(lang, 'conversion_unknown') };
    }
    let result: number;
    if (srcInfo[0] === 'temperature') {
      const s = TEMP_KEY[src];
      const d = TEMP_KEY[dst];
      const celsius = s === 'c' ? amount : s === 'f' ? ((amount - 32) * 5) / 9 : amount - 273.15;
      result = d === 'c' ? celsius : d === 'f' ? (celsius * 9) / 5 + 32 : celsius + 273.15;
    } else {
      result = (amount * srcInfo[1]) / dstInfo[1];
    }
    return { reply: t(lang, 'conversion', { value: formatNumber(Number(result.toPrecision(4))), unit: dst }) };
  }

  // 12. Timers, Focus, Stopwatch
  const timerUnitMatch = text.match(
    /^(?:(?:set (?:a )?)?timer(?: for)?|таймер(?: на)?|タイマー)\s+(\d+)\s*(sec\w*|min\w*|hour\w*|сек\w*|хв\w*|год\w*|秒|分|時間)$/i,
  );
  if (timerUnitMatch) {
    const amount = parseInt(timerUnitMatch[1], 10);
    const unit = timerUnitMatch[2];
    const u = unit.toLowerCase();
    const mult = u.startsWith('sec') || u.startsWith('сек') || u === '秒' ? 1 : u.startsWith('min') || u.startsWith('хв') || u === '分' ? 60 : 3600;
    const seconds = Math.min(amount * mult, 24 * 3600);
    return {
      reply: t(lang, 'timer_set', { a: amount, u: unit }),
      timer: { seconds, label: `${amount} ${unit}`, kind: 'timer' },
    };
  }
  const timerFlexMatch = text.match(/^set (?:a )?timer (?:for )?(.+)$/i);
  if (timerFlexMatch) {
    const seconds = parseDuration(timerFlexMatch[1]);
    if (seconds <= 0) return { reply: 'How long? For example: set a timer for 5 minutes.' };
    if (seconds > 24 * 3600) return { reply: 'Timers are limited to 24 hours.' };
    const label = formatDuration(seconds);
    return {
      reply: `Timer set for ${label}.`,
      timer: { seconds, label, kind: 'timer' },
    };
  }
  const focusMatch = text.match(
    /^(?:start )?(?:focus session|focus mode|помодоро|集中セッション)(?: for (\d+) minutes?|\s*(\d+)\s*分)?\??$/i,
  );
  if (focusMatch) {
    const minutes = Math.min(Math.max(parseInt(focusMatch[1] || focusMatch[2] || '25', 10), 1), 180);
    return {
      reply: t(lang, 'focus_started', { m: minutes }),
      timer: { seconds: minutes * 60, label: `${minutes}m focus`, kind: 'focus' },
    };
  }
  const swMatch = text.match(/^(start|stop) (?:the )?stopwatch$/i);
  if (swMatch) {
    if (swMatch[1].toLowerCase() === 'start') {
      session.stopwatchStart = Date.now();
      return { reply: 'Stopwatch started.' };
    }
    if (session.stopwatchStart === null) {
      return { reply: "The stopwatch isn't running." };
    }
    const elapsed = (Date.now() - session.stopwatchStart) / 1000;
    session.stopwatchStart = null;
    return { reply: `Stopwatch stopped: ${formatDuration(elapsed)}.` };
  }

  // 13. Notes
  const noteAddMatch = text.match(
    /^(?:(?:take a )?note|anota|note|notiz|appunta|zanotuj|not et|دوّن|запиши|нотатка|メモ)[: ]\s*(.+)$/i,
  );
  if (noteAddMatch) {
    addNote(session.uid, noteAddMatch[1]);
    return { reply: t(lang, 'note_saved') };
  }
  if (
    /^(?:(?:read|show) (?:my )?notes|lee notas|lis les notes|lies notizen|leggi note|lê notas|pokaż notatki|notları oku|اقرأ الملاحظات|покажи нотатки|メモを読んで|メモを表示)$/i.test(
      text,
    )
  ) {
    const notes = getNotes(session.uid);
    if (!notes.length) return { reply: t(lang, 'no_notes') };
    return { reply: t(lang, 'notes_last', { x: notes.slice(-5).join(' | ') }) };
  }
  if (
    /^(?:(?:clear|delete) (?:my )?notes|borra notas|efface les notes|lösche notizen|cancella note|apaga notas|usuń notatki|notları sil|امسح الملاحظات|очисти нотатки|メモを消去)$/i.test(
      text,
    )
  ) {
    clearNotes(session.uid);
    return { reply: t(lang, 'notes_cleared') };
  }

  // 14. Random, Coin, Dice, Password, Joke
  const randMatch = text.match(
    /^(?:random number(?: between)?|number between|número aleatorio(?: entre)?|nombre aléatoire entre|zufallszahl zwischen|numero casuale tra|número aleatório entre|losowa liczba od|rastgele sayı|رقم عشوائي بين|число від|ランダムな数字?)\s+(-?\d+)\s+(?:to|and|y|à|und|e|do|i|ile|ve|و|до|から)\s+(-?\d+)$/i,
  );
  if (randMatch) {
    const a = parseInt(randMatch[1], 10);
    const b = parseInt(randMatch[2], 10);
    const low = Math.min(a, b);
    const high = Math.max(a, b);
    if (high - low > 1_000_000_000) return { reply: t(lang, 'random_range_bad') };
    const n = crypto.randomInt(low, high + 1);
    return { reply: t(lang, 'random_number', { n }) };
  }
  if (/^(?:flip|toss) a coin$/i.test(text)) {
    return { reply: crypto.randomInt(0, 2) === 0 ? 'Heads.' : 'Tails.' };
  }
  const diceMatch = text.match(/^roll (?:a )?(?:dice|die)$|^roll (\d{1,2})d(\d{1,3})$/i);
  if (diceMatch) {
    const n = diceMatch[1] ? parseInt(diceMatch[1], 10) : 1;
    const sides = diceMatch[2] ? parseInt(diceMatch[2], 10) : 6;
    if (n < 1 || sides < 2) return { reply: "That's not a valid roll." };
    const rolls = Array.from({ length: n }, () => crypto.randomInt(1, sides + 1));
    if (n === 1) return { reply: `You rolled a ${rolls[0]}.` };
    const sum = rolls.reduce((a, b) => a + b, 0);
    return { reply: `You rolled [${rolls.join(', ')}] (total ${sum}).` };
  }
  const pwGenMatch = text.match(/^(?:generate|make|create) (?:a )?(?:strong |secure )?password(?: (?:with|of) (\d+) characters)?$/i);
  if (pwGenMatch) {
    const length = Math.max(8, Math.min(parseInt(pwGenMatch[1] || '16', 10), 64));
    const alphabet = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*-_';
    let pwd = '';
    while (true) {
      pwd = Array.from({ length }, () => alphabet[crypto.randomInt(0, alphabet.length)]).join('');
      if (/[a-z]/.test(pwd) && /[A-Z]/.test(pwd) && /\d/.test(pwd) && /[!@#$%^&*\-_]/.test(pwd)) {
        break;
      }
    }
    return { reply: `${pwd} (not saved anywhere)` };
  }
  if (/^(?:tell me )?a programming joke$/i.test(text)) {
    return { reply: JOKES[crypto.randomInt(0, JOKES.length)] };
  }

  // 15. Open site / Search / Weather (Online features)
  const openMatch = text.match(/^(?:open|abre|ouvrir|öffne|apri|otwórz|aç|افتح|відкрий)\s+(.+)$/i);
  if (openMatch) {
    const target = openMatch[1].trim().toLowerCase();
    if (target in SITES) {
      if (session.offline) return { reply: t(lang, 'offline_feature') };
      return { reply: t(lang, 'open_ok', { x: target }), openUrl: SITES[target] };
    }
    return { reply: t(lang, 'open_unknown', { x: target }) };
  }

  const searchMatch = text.match(
    /^(?:search(?: for)?|google|web search(?: for)?|search the web for|busca|cherche|suche|cerca|pesquisa|szukaj|ara|ابحث عن|знайди|пошукай|検索|探して)\s+(.+)$/i,
  );
  if (searchMatch) {
    if (session.offline) return { reply: t(lang, 'offline_feature') };
    const q = searchMatch[1].trim();
    const url = `https://www.google.com/search?q=${encodeURIComponent(q)}`;
    return { reply: t(lang, 'search', { q }), openUrl: url };
  }

  const weatherMatch = text.match(
    /^(?:weather|tiempo|météo|wetter|meteo|tempo|pogoda|hava durumu|الطقس|погода|天気)(?:\s+(?:in|en|à|a|w|için|في|в|у|は))?\s*(.*)$/i,
  );
  if (weatherMatch) {
    if (session.offline) return { reply: t(lang, 'offline_feature') };
    const city = weatherMatch[1].trim() || user?.location || 'London';
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 5000);
      const resp = await fetch(`https://wttr.in/${encodeURIComponent(city)}?format=3`, {
        signal: controller.signal,
        headers: { 'User-Agent': 'curl/8.0' },
      });
      clearTimeout(timeoutId);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const body = (await resp.text()).trim();
      return { reply: body || t(lang, 'weather_fail') };
    } catch {
      return { reply: t(lang, 'weather_fail') };
    }
  }

  // 16. Language check
  if (/^list languages$/i.test(text)) {
    return {
      reply: Object.entries(LANGUAGE_NAMES)
        .map(([code, label]) => `${code}: ${label}`)
        .join(', '),
    };
  }

  // 17. Unmatched: if offline check local knowledge first, else let AI handler take over
  if (session.offline) {
    const localMatches = searchKnowledge(session.uid, text, 2);
    if (localMatches.length > 0) {
      return {
        reply:
          'Offline mode (matched local Knowledge Base):\n\n' +
          localMatches.map((m) => `[${m.title}] ${m.text}`).join('\n\n'),
      };
    }
  }
  return null;
}

export async function handleAssistantInput(rawText: string, session: SessionState): Promise<SkillResponse> {
  const local = await tryLocalSkill(rawText, session);
  if (local) return local;

  const prefs = getOrCreatePreferences(session.uid);
  const user = findUserByUid(session.uid);
  const lang = prefs.language || user?.lang || 'en';

  if (session.offline) {
    return { reply: t(lang, 'offline_unknown') };
  }

  const { taskMode, prompt } = detectAiTaskMode(rawText);
  const res = await askAi(prompt, session, taskMode);
  return { reply: res.reply, sources: res.sources };
}
