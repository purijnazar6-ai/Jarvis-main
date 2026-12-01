import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export interface Reminder {
  id: string;
  text: string;
  dueAt: string;
  createdAt: string;
  deliveredAt: string | null;
}

export class ReminderInputError extends Error {}

const MAX_PENDING_REMINDERS = 100;
const MAX_REMINDER_AGE_MS = 365 * 24 * 60 * 60 * 1000;
const DELIVERED_RETENTION_MS = 30 * 24 * 60 * 60 * 1000;
const DATA_DIR =
  process.env.BUTLER_DATA_DIR ||
  (process.platform === 'win32'
    ? path.join(process.env.LOCALAPPDATA || path.join(os.homedir(), 'AppData', 'Local'), 'butler')
    : path.join(process.env.XDG_DATA_HOME || path.join(os.homedir(), '.local', 'share'), 'butler'));
const REMINDERS_FILE = path.join(DATA_DIR, 'reminders.json');

type ReminderData = Record<string, Reminder[]>;

function readReminderData(): ReminderData {
  try {
    const parsed: unknown = JSON.parse(fs.readFileSync(REMINDERS_FILE, 'utf8'));
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      throw new Error('Reminder storage must contain a JSON object.');
    }
    return parsed as ReminderData;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return {};
    throw new Error(`Could not read reminder storage: ${(error as Error).message}`);
  }
}

function writeReminderData(data: ReminderData): void {
  fs.mkdirSync(DATA_DIR, { recursive: true, mode: 0o700 });
  const temporaryFile = `${REMINDERS_FILE}.${process.pid}.${crypto.randomUUID()}.tmp`;
  try {
    fs.writeFileSync(temporaryFile, JSON.stringify(data), { encoding: 'utf8', mode: 0o600 });
    fs.renameSync(temporaryFile, REMINDERS_FILE);
    fs.chmodSync(REMINDERS_FILE, 0o600);
  } catch (error) {
    try {
      fs.unlinkSync(temporaryFile);
    } catch (cleanupError) {
      if ((cleanupError as NodeJS.ErrnoException).code !== 'ENOENT') throw cleanupError;
    }
    throw new Error(`Could not save reminder storage: ${(error as Error).message}`);
  }
}

function remindersFor(data: ReminderData, uid: string): Reminder[] {
  const reminders = data[uid] ?? [];
  if (!Array.isArray(reminders)) {
    throw new Error('Reminder storage contains an invalid user entry.');
  }
  return reminders;
}

function pruneDelivered(reminders: Reminder[], now: number): Reminder[] {
  return reminders.filter(
    (reminder) => reminder.deliveredAt === null || Date.parse(reminder.deliveredAt) > now - DELIVERED_RETENTION_MS,
  );
}

export function listPendingReminders(uid: string): Reminder[] {
  return remindersFor(readReminderData(), uid)
    .filter((reminder) => reminder.deliveredAt === null && Date.parse(reminder.dueAt) > 0)
    .sort((left, right) => Date.parse(left.dueAt) - Date.parse(right.dueAt));
}

export function createReminder(uid: string, text: string, dueAt: Date): Reminder {
  const now = Date.now();
  const delay = dueAt.getTime() - now;
  if (!uid) throw new ReminderInputError('A user is required to create a reminder.');
  if (!text.trim() || text.length > 300) throw new ReminderInputError('Reminder text must be 1–300 characters.');
  if (!Number.isFinite(delay) || delay < 1000 || delay > MAX_REMINDER_AGE_MS) {
    throw new ReminderInputError('Reminder time must be between 1 second and 365 days from now.');
  }

  const data = readReminderData();
  const reminders = remindersFor(data, uid);
  if (reminders.filter((reminder) => reminder.deliveredAt === null).length >= MAX_PENDING_REMINDERS) {
    throw new ReminderInputError(`You can have at most ${MAX_PENDING_REMINDERS} pending reminders.`);
  }

  const reminder: Reminder = {
    id: crypto.randomBytes(4).toString('hex'),
    text: text.trim(),
    dueAt: dueAt.toISOString(),
    createdAt: new Date(now).toISOString(),
    deliveredAt: null,
  };
  data[uid] = pruneDelivered([...reminders, reminder], now);
  writeReminderData(data);
  return reminder;
}

export function cancelReminder(uid: string, id: string): boolean {
  const data = readReminderData();
  const reminders = remindersFor(data, uid);
  const remaining = reminders.filter((reminder) => reminder.id !== id || reminder.deliveredAt !== null);
  if (remaining.length === reminders.length) return false;
  data[uid] = remaining;
  writeReminderData(data);
  return true;
}

export function takeDueReminders(uid: string, now = Date.now()): Reminder[] {
  const data = readReminderData();
  const reminders = remindersFor(data, uid);
  const due = reminders.filter((reminder) => reminder.deliveredAt === null && Date.parse(reminder.dueAt) <= now);
  if (!due.length) return [];

  const deliveredAt = new Date(now).toISOString();
  const dueIds = new Set(due.map((reminder) => reminder.id));
  data[uid] = pruneDelivered(
    reminders.map((reminder) => (dueIds.has(reminder.id) ? { ...reminder, deliveredAt } : reminder)),
    now,
  );
  writeReminderData(data);
  return due;
}
