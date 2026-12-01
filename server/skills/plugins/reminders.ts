import { toBcp47Locale } from '../../i18n.js';
import {
  cancelReminder,
  createReminder,
  listPendingReminders,
  ReminderInputError,
} from '../../reminders.js';
import type { Reminder } from '../../reminders.js';
import type { SkillPlugin } from '../../skillTypes.js';

const ENGLISH_REMINDER = /\b(?:remind me|reminders?)\b/i;
const UKRAINIAN_REMINDER = /(?:нагадай|нагадування|нагадати)/i;

function isUkrainian(language: string): boolean {
  return language.toLowerCase().startsWith('uk');
}

function parseDuration(value: string, unit: string): number {
  const amount = Number(value.replace(',', '.'));
  const normalized = unit.toLowerCase();
  const multiplier = /^(?:d|days?|дн)/u.test(normalized)
    ? 86400
    : /^(?:h|hrs?|hours?|год)/u.test(normalized)
      ? 3600
      : /^(?:m|mins?|minutes?|хв)/u.test(normalized)
        ? 60
        : 1;
  return amount * multiplier;
}

function makeLocalTime(hour: number, minute: number): Date | null {
  if (!Number.isInteger(hour) || hour < 0 || hour > 23 || !Number.isInteger(minute) || minute < 0 || minute > 59) {
    return null;
  }
  const due = new Date();
  due.setHours(hour, minute, 0, 0);
  if (due.getTime() <= Date.now()) due.setDate(due.getDate() + 1);
  return due;
}

function describeReminder(reminder: Reminder, language: string): string {
  const due = new Date(reminder.dueAt).toLocaleString(toBcp47Locale(language));
  return `• ${due} — ${reminder.text} (ID: ${reminder.id})`;
}

const reminderPlugin: SkillPlugin = {
  name: 'reminders',
  priority: 20,
  canHandle: (text) => ENGLISH_REMINDER.test(text) || UKRAINIAN_REMINDER.test(text),
  handle: (text, context) => {
    const uk = isUkrainian(context.language);
    const normalized = text.trim();
    const listCommand = /^(?:show|list|my)?\s*reminders?\??$/i.test(normalized) ||
      /^(?:покажи|список|мої)?\s*нагадуван(?:ня|ь)\??$/iu.test(normalized);

    if (listCommand) {
      const reminders = listPendingReminders(context.session.uid);
      return {
        reply: reminders.length
          ? `${uk ? 'Ваші нагадування:' : 'Your reminders:'}\n${reminders
              .map((reminder) => describeReminder(reminder, context.language))
              .join('\n')}`
          : uk
            ? 'У вас немає активних нагадувань.'
            : 'You have no pending reminders.',
      };
    }

    const cancelMatch = normalized.match(/^(?:cancel reminder|delete reminder|скасуй нагадування|видали нагадування)\s+([a-f0-9]{8})$/i);
    if (cancelMatch) {
      const cancelled = cancelReminder(context.session.uid, cancelMatch[1].toLowerCase());
      return {
        reply: cancelled
          ? uk
            ? 'Нагадування скасовано.'
            : 'Reminder cancelled.'
          : uk
            ? 'Активне нагадування з таким ID не знайдено.'
            : 'No pending reminder was found with that ID.',
      };
    }

    const relativePatterns = [
      normalized.match(
        /^(?:remind me|reminder)\s+in\s+(\d+(?:[.,]\d+)?)\s*(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h|days?|d)\s+(?:to\s+)?(.+)$/i,
      ),
      normalized.match(
        /^(?:remind me)\s+to\s+(.+)\s+in\s+(\d+(?:[.,]\d+)?)\s*(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h|days?|d)$/i,
      ),
    ];
    const relativeEnglish = relativePatterns[0]
      ? {
          amount: relativePatterns[0][1],
          unit: relativePatterns[0][2],
          reminderText: relativePatterns[0][3],
        }
      : relativePatterns[1]
        ? {
            amount: relativePatterns[1][2],
            unit: relativePatterns[1][3],
            reminderText: relativePatterns[1][1],
          }
        : null;

    const relativeUkrainian = normalized.match(
      /^(?:нагадай(?:\s+мені)?|нагадування)\s+через\s+(\d+(?:[.,]\d+)?)\s*(секунд(?:у|и)?|с|хвилин(?:у|и)?|хв|годин(?:у|и)?|год|дн(?:і|я|ів)?)\s+(.+)$/iu,
    );
    const relativeUkrainianAfterText = normalized.match(
      /^(?:нагадай(?:\s+мені)?)\s+(.+)\s+через\s+(\d+(?:[.,]\d+)?)\s*(секунд(?:у|и)?|с|хвилин(?:у|и)?|хв|годин(?:у|и)?|год|дн(?:і|я|ів)?)$/iu,
    );

    let reminderText: string | undefined;
    let dueAt: Date | undefined;
    if (relativeEnglish) {
      reminderText = relativeEnglish.reminderText;
      dueAt = new Date(Date.now() + parseDuration(relativeEnglish.amount, relativeEnglish.unit) * 1000);
    } else if (relativeUkrainian) {
      reminderText = relativeUkrainian[3];
      dueAt = new Date(Date.now() + parseDuration(relativeUkrainian[1], relativeUkrainian[2]) * 1000);
    } else if (relativeUkrainianAfterText) {
      reminderText = relativeUkrainianAfterText[1];
      dueAt = new Date(
        Date.now() + parseDuration(relativeUkrainianAfterText[2], relativeUkrainianAfterText[3]) * 1000,
      );
    } else {
      const atTime =
        normalized.match(/^(?:remind me)\s+at\s+(\d{1,2}):(\d{2})\s+(?:to\s+)?(.+)$/i) ??
        normalized.match(/^(?:нагадай(?:\s+мені)?)\s+(?:о|об)\s+(\d{1,2}):(\d{2})\s+(.+)$/iu);
      if (atTime) {
        dueAt = makeLocalTime(Number(atTime[1]), Number(atTime[2])) ?? undefined;
        reminderText = atTime[3];
      }
    }

    if (!reminderText || !dueAt) {
      return {
        reply: uk
          ? 'Спробуйте: «нагадай через 10 хвилин зателефонувати мамі», «нагадай о 18:30 купити хліб», «покажи нагадування» або «скасуй нагадування ID».'
          : 'Try: “remind me in 10 minutes to call mom”, “remind me at 18:30 to buy bread”, “show reminders”, or “cancel reminder ID”.',
      };
    }

    try {
      const reminder = createReminder(context.session.uid, reminderText, dueAt);
      return {
        reply: uk
          ? `Нагадування збережено на ${dueAt.toLocaleString(toBcp47Locale(context.language))}: ${reminder.text} (ID: ${reminder.id}).`
          : `Reminder set for ${dueAt.toLocaleString(toBcp47Locale(context.language))}: ${reminder.text} (ID: ${reminder.id}).`,
      };
    } catch (error) {
      if (!(error instanceof ReminderInputError)) throw error;
      return { reply: uk ? `Не вдалося створити нагадування: ${error.message}` : `Could not set reminder: ${error.message}` };
    }
  },
};

export default reminderPlugin;
