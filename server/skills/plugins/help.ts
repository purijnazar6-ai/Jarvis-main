import type { SkillPlugin } from '../../skillTypes.js';

const HELP_COMMAND =
  /^(?:help|what can you do|ayuda|aide|hilfe|aiuto|ajuda|pomoc|yardım|مساعدة|допомога|що ти вмієш|ヘルプ|使い方)\??$/i;

const helpPlugin: SkillPlugin = {
  name: 'help',
  priority: 10,
  canHandle: (text) => HELP_COMMAND.test(text),
  handle: (_text, context) => {
    const isUk = context.language.toLowerCase().startsWith('uk');
    const title = isUk ? 'Доступні функції:' : 'Available functions:';
    const header = isUk ? '| Функція | Що вона робить |' : '| Function | What it does |';
    const commands: Array<[string, string]> = isUk
      ? [
          ['Калькулятор і конвертер', 'Обчислює вирази та переводить одиниці.'],
          ['Дата й час', 'Показує поточну дату, час і зворотний відлік до дати.'],
          ['Таймер, секундомір і фокус', 'Запускає таймери та сесії фокусування.'],
          ['Нагадування', 'Зберігає нагадування локально та сповіщає про них у застосунку.'],
          ['Нотатки й пам’ять', 'Зберігає нотатки та вподобання, які можна переглянути або видалити.'],
          ['Стан і характеристики ПК', 'Показує локальну інформацію про систему та комп’ютер.'],
          ['Кібербезпека', 'Відкриває навчальний курс і виконує локальні перевірки лише для читання.'],
          ['База знань', 'Зберігає текст і шукає в локальних матеріалах.'],
        ]
      : [
          ['Calculator and converter', 'Evaluates expressions and converts units.'],
          ['Date and time', 'Shows the current date, time, and countdown to a date.'],
          ['Timer, stopwatch, and focus', 'Runs timers and focus sessions.'],
          ['Reminders', 'Saves reminders locally and notifies you in the app when they are due.'],
          ['Notes and memory', 'Saves notes and preferences that you can review or clear.'],
          ['System and PC info', 'Shows local information about your system and computer.'],
          ['Cybersecurity', 'Provides a learning course, hands-on labs, host/Docker audits, EVE triage, and read-only checks.'],
          ['Knowledge base', 'Stores text and searches your local materials.'],
        ];

    if (!context.session.offline) {
      commands.push(
        isUk
          ? ['Пошук, погода й сайти', 'Шукає в інтернеті, показує погоду та відкриває підтримувані сайти.']
          : ['Search, weather, and websites', 'Searches the web, gets weather, and opens supported sites.'],
        isUk
          ? ['ШІ-помічник (Gemini)', 'Відповідає на запитання, аналізує код та події безпеки за наявності ШІ.']
          : ['AI assistant (Gemini)', 'Answers cybersecurity and technical questions, reviews code, and triages logs.'],
      );
    }

    const rows = commands.map(([name, description]) => `| ${name} | ${description} |`).join('\n');
    return { reply: `${title}\n${header}\n| --- | --- |\n${rows}` };
  },
};

export default helpPlugin;
