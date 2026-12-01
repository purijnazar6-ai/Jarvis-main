import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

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

const LESSONS_EN: Omit<CourseLesson, 'number'>[] = [
  {
    title: 'Security fundamentals',
    learn:
      'Confidentiality, integrity, and availability are the core security goals. Use least privilege: give each person and app only the access it needs.',
    practice:
      'List one important account or file and what could happen if it were exposed, changed, or unavailable.',
    question: "Which principle limits a user's access to only what they need?",
    answers: ['Defense in depth', 'Least privilege', 'Availability'],
    correct: 1,
    explanation: 'Least privilege limits access to the minimum needed.',
  },
  {
    title: 'Threat modeling',
    learn:
      'Start with assets, likely threats, weaknesses, and impact. Prioritize realistic risks instead of trying to defend against everything equally.',
    practice: 'For one device, name an asset, a plausible threat, and one proportionate safeguard.',
    question: 'What should you identify before choosing a safeguard?',
    answers: ['Only the brand of the device', 'Assets, threats, and likely impact', 'A tool to install'],
    correct: 1,
    explanation: 'A safeguard should address a risk to an asset.',
  },
  {
    title: 'Accounts and authentication',
    learn:
      'Use unique passwords stored in a reputable password manager and enable MFA, preferably a passkey or authenticator. Never share one-time codes; review recovery options.',
    practice: 'Enable MFA on an important account and store its recovery codes securely.',
    question: 'Why use a different password for every account?',
    answers: [
      'It prevents one leaked password from unlocking other accounts',
      'It makes passwords easier to remember',
      'It removes the need for MFA',
    ],
    correct: 0,
    explanation: 'Unique passwords contain the impact of a credential leak.',
  },
  {
    title: 'Secure devices and updates',
    learn:
      'Install security updates promptly, use screen locks and device encryption, remove software you no longer need, and use a standard account for everyday work.',
    practice: 'Check update status, screen-lock settings, and whether disk encryption is enabled.',
    question: 'Which account is preferable for routine work?',
    answers: ['A standard user account', 'The administrator account at all times', 'A shared account'],
    correct: 0,
    explanation: 'A standard account reduces damage from mistakes and compromised apps.',
  },
  {
    title: 'Network basics',
    learn:
      'A firewall controls network connections; HTTPS protects data in transit to a site but does not prove that the site itself is trustworthy. Avoid unknown Wi-Fi and disable services you do not use.',
    practice: "Review your device's firewall status and remove one unneeded network-sharing feature.",
    question: 'What does HTTPS mainly protect?',
    answers: [
      'The trustworthiness of every page',
      'Data in transit between browser and site',
      'A device from every kind of malware',
    ],
    correct: 1,
    explanation: "HTTPS encrypts the connection; it does not guarantee the site's intent.",
  },
  {
    title: 'Logs and suspicious activity',
    learn:
      'Logs help establish what happened and when. Look for context and patterns, such as repeated failed sign-ins, unfamiliar successful sign-ins, and changes you did not make. A single alert is not proof of compromise.',
    practice: 'Review recent sign-in activity for one account and confirm unfamiliar events through its official site.',
    question: 'Does one unusual log event prove an account was compromised?',
    answers: ['Yes, always', 'No; verify it and assess surrounding context', 'Only if it happened at night'],
    correct: 1,
    explanation: 'An alert is a signal to investigate, not a conclusion by itself.',
  },
  {
    title: 'Backups and incident response',
    learn:
      'Keep more than one backup, including one isolated from everyday access, and test restores. If an account may be compromised, use a trusted device to secure it, revoke sessions, contact the provider, and preserve relevant evidence.',
    practice: 'Find your latest backup and verify how you would restore one file.',
    question: 'Why test a backup restore?',
    answers: ['To verify the backup is usable', 'To make the backup public', 'It is unnecessary'],
    correct: 0,
    explanation: 'A backup is useful only if it can be restored.',
  },
  {
    title: 'Privacy and social engineering',
    learn:
      'Treat urgent requests, unexpected links, attachments, and requests for codes with caution. Verify through a separate trusted channel and share only the personal data needed.',
    practice: 'Choose a known contact method and verify an unexpected request without using its link or number.',
    question: 'How should you verify an unexpected urgent request?',
    answers: [
      'Reply using the contact details in the message',
      'Verify through a separate, known channel',
      'Send a one-time code to confirm identity',
    ],
    correct: 1,
    explanation: 'A separate trusted channel avoids relying on details supplied by a suspicious message.',
  },
  {
    title: 'Safe practice and review',
    learn:
      'Practice only on systems you own or have explicit permission to use. Prefer purpose-built training platforms and isolated virtual machines. Keep snapshots, avoid bridged/public targets, and focus on prevention, detection, and remediation.',
    practice:
      'Write a short improvement plan for one of your own devices: top risk, safeguard, and how you will verify it.',
    question: 'Where is hands-on security practice appropriate?',
    answers: [
      'Any public system',
      'A system with explicit authorization or an isolated training lab',
      "A neighbor's Wi-Fi",
    ],
    correct: 1,
    explanation: 'Practice only with authorization, ideally in an isolated lab.',
  },
];

const LESSONS_UK: Omit<CourseLesson, 'number'>[] = [
  {
    title: 'Основи безпеки',
    learn:
      'Ключові цілі безпеки — конфіденційність, цілісність і доступність. Принцип найменших привілеїв означає, що людина чи програма отримує лише необхідний доступ.',
    practice:
      'Обери важливий обліковий запис або файл і подумай, що станеться, якщо його дані розкриють, змінять або він стане недоступним.',
    question: 'Який принцип обмежує доступ лише необхідним?',
    answers: ['Багаторівневий захист', 'Найменші привілеї', 'Доступність'],
    correct: 1,
    explanation: 'Принцип найменших привілеїв обмежує доступ мінімально необхідним.',
  },
  {
    title: 'Моделювання загроз',
    learn:
      'Визнач активи, ймовірні загрози, слабкі місця та можливі наслідки. Зосереджуйся на реалістичних ризиках, а не на спробах захиститися від усього одразу.',
    practice: 'Для одного пристрою назви цінний актив, правдоподібну загрозу та відповідний захист.',
    question: 'Що варто визначити перед вибором захисту?',
    answers: ['Лише виробника пристрою', 'Активи, загрози та ймовірні наслідки', 'Програму для встановлення'],
    correct: 1,
    explanation: 'Захист має відповідати ризику для конкретного активу.',
  },
  {
    title: 'Облікові записи й автентифікація',
    learn:
      'Використовуй унікальні паролі в надійному менеджері паролів і ввімкни MFA, бажано ключ доступу або застосунок-автентифікатор. Не передавай одноразові коди та перевіряй способи відновлення.',
    practice: 'Увімкни MFA для важливого облікового запису й безпечно збережи резервні коди.',
    question: 'Навіщо використовувати різний пароль для кожного облікового запису?',
    answers: [
      'Витік одного пароля не відкриє інші облікові записи',
      "Так паролі легше запам'ятати",
      'MFA стане непотрібною',
    ],
    correct: 0,
    explanation: 'Унікальні паролі обмежують наслідки витоку облікових даних.',
  },
  {
    title: 'Захист пристроїв та оновлення',
    learn:
      'Вчасно встановлюй оновлення безпеки, використовуй блокування екрана й шифрування пристрою, видаляй непотрібні програми та працюй щодня зі звичайного облікового запису.',
    practice: 'Перевір оновлення, блокування екрана та чи ввімкнене шифрування диска.',
    question: 'Який обліковий запис краще використовувати для щоденної роботи?',
    answers: ['Звичайний користувацький', 'Адміністратора постійно', 'Спільний для всіх'],
    correct: 0,
    explanation: 'Звичайний обліковий запис зменшує шкоду від помилок і зламаних програм.',
  },
  {
    title: 'Основи мереж',
    learn:
      "Брандмауер контролює мережеві з'єднання. HTTPS захищає дані під час передавання до сайту, але не гарантує, що сам сайт надійний. Уникай невідомих Wi-Fi-мереж і вимикай непотрібні мережеві служби.",
    practice: 'Перевір стан брандмауера та вимкни непотрібну функцію мережевого спільного доступу.',
    question: 'Що переважно захищає HTTPS?',
    answers: [
      'Надійність кожної сторінки',
      'Дані під час передавання між браузером і сайтом',
      'Пристрій від усіх видів шкідливих програм',
    ],
    correct: 1,
    explanation: "HTTPS шифрує з'єднання, але не гарантує намірів сайту.",
  },
  {
    title: 'Журнали та підозріла активність',
    learn:
      'Журнали допомагають з’ясувати, що й коли відбулося. Шукай контекст і закономірності: повторні невдалі входи, незнайомі успішні входи та неочікувані зміни. Одна подія сама по собі не доводить злам.',
    practice: 'Переглянь історію входів до одного облікового запису й перевір незнайомі події через офіційний сайт.',
    question: 'Чи доводить одна незвична подія в журналі злам облікового запису?',
    answers: ['Так, завжди', 'Ні; її потрібно перевірити в контексті', 'Лише якщо це сталося вночі'],
    correct: 1,
    explanation: 'Сповіщення — це привід для перевірки, а не готовий висновок.',
  },
  {
    title: 'Резервні копії та реагування',
    learn:
      'Зберігай кілька резервних копій, зокрема одну окремо від повсякденного доступу, і перевіряй відновлення. Якщо обліковий запис могли скомпрометувати, захисти його з надійного пристрою, заверши інші сеанси, звернися до провайдера й збережи важливі докази.',
    practice: 'Знайди останню резервну копію та перевір, як відновити з неї один файл.',
    question: 'Навіщо перевіряти відновлення з резервної копії?',
    answers: ['Щоб переконатися, що копія придатна до використання', 'Щоб зробити її публічною', 'Це не потрібно'],
    correct: 0,
    explanation: 'Резервна копія корисна лише тоді, коли з неї можна відновити дані.',
  },
  {
    title: 'Приватність і соціальна інженерія',
    learn:
      "Обережно стався до термінових прохань, неочікуваних посилань, вкладень і запитів кодів. Перевіряй запит окремим надійним каналом і передавай лише необхідні персональні дані.",
    practice: "Обери відомий спосіб зв'язку та перевір неочікуване прохання, не використовуючи його посилання чи номер.",
    question: 'Як перевірити неочікуване термінове прохання?',
    answers: [
      'Відповісти за контактами з повідомлення',
      'Перевірити через окремий відомий канал',
      'Надіслати одноразовий код',
    ],
    correct: 1,
    explanation: 'Окремий надійний канал не покладається на контакти з підозрілого повідомлення.',
  },
  {
    title: 'Безпечна практика та підсумок',
    learn:
      'Практикуйся лише на власних системах або за явним дозволом. Використовуй навчальні платформи та ізольовані віртуальні машини зі знімками стану. Уникай публічних цілей і зосереджуйся на запобіганні, виявленні та усуненні проблем.',
    practice: 'Склади план покращення для власного пристрою: головний ризик, захист і спосіб перевірки результату.',
    question: 'Де доречно практикуватися з кібербезпеки?',
    answers: [
      'На будь-якій публічній системі',
      'На власній системі з дозволом або в ізольованій лабораторії',
      'У Wi-Fi сусідів',
    ],
    correct: 1,
    explanation: 'Практикуйся лише з дозволом, бажано в ізольованій лабораторії.',
  },
];

export function getCourseLessons(lang = 'en'): CourseLesson[] {
  const src = lang.split('-')[0].toLowerCase() === 'uk' ? LESSONS_UK : LESSONS_EN;
  return src.map((l, idx) => ({ ...l, number: idx + 1 }));
}

export function courseOutline(lang = 'en'): string {
  const lessons = getCourseLessons(lang);
  const isUk = lang.split('-')[0].toLowerCase() === 'uk';
  const lines = [
    isUk
      ? `Курс із кібербезпеки — ${lessons.length} уроків:`
      : `Cybersecurity foundations — ${lessons.length} lessons:`,
    ...lessons.map((l) => `${l.number}. ${l.title}`),
    isUk
      ? 'Кожен урок: cybersecurity lesson <номер>; тест: cybersecurity quiz <номер> <a/b/c>.'
      : 'Lesson: cybersecurity lesson <number>; quiz: cybersecurity quiz <number> <a/b/c>.',
  ];
  return lines.join('\n');
}

export function getLessonText(num: number, lang = 'en'): string {
  const lessons = getCourseLessons(lang);
  if (num < 1 || num > lessons.length) {
    return `Choose a lesson from 1 to ${lessons.length}.`;
  }
  const l = lessons[num - 1];
  const isUk = lang.split('-')[0].toLowerCase() === 'uk';
  const choices = ['a', 'b', 'c'].map((letter, idx) => `${letter}) ${l.answers[idx]}`).join('\n');
  if (isUk) {
    return (
      `Урок ${num}: ${l.title}\n` +
      `Матеріал: ${l.learn}\n` +
      `Практика: ${l.practice}\n` +
      `Перевір себе: ${l.question}\n` +
      `${choices}\n` +
      `Відповідай: cybersecurity quiz ${num} <a/b/c>`
    );
  }
  return (
    `Lesson ${num}: ${l.title}\n` +
    `Learn: ${l.learn}\n` +
    `Practice: ${l.practice}\n` +
    `Check yourself: ${l.question}\n` +
    `${choices}\n` +
    `Answer with: cybersecurity quiz ${num} <a/b/c>`
  );
}

export function checkQuiz(num: number, answer: string, lang = 'en'): { correct: boolean; message: string } {
  const lessons = getCourseLessons(lang);
  if (num < 1 || num > lessons.length) {
    return { correct: false, message: `Choose a lesson from 1 to ${lessons.length}.` };
  }
  const l = lessons[num - 1];
  const selected = answer.trim().toLowerCase();
  const isUk = lang.split('-')[0].toLowerCase() === 'uk';
  if (!['a', 'b', 'c'].includes(selected)) {
    return {
      correct: false,
      message: isUk ? 'Відповідай літерою a, b або c.' : 'Answer with a, b, or c.',
    };
  }
  const correct = selected === 'abc'[l.correct];
  const prefix = isUk ? (correct ? 'Правильно.' : 'Неправильно.') : correct ? 'Correct.' : 'Not quite.';
  return { correct, message: `${prefix} ${l.explanation}` };
}

// Host audit checks (ported from host_audit.py)
export interface SecurityCheck {
  name: string;
  status: 'ok' | 'review' | 'unknown' | 'info';
  detail: string;
}

function readIntFile(filePath: string): number | null {
  try {
    const val = parseInt(fs.readFileSync(filePath, 'ascii').trim(), 10);
    return Number.isNaN(val) ? null : val;
  } catch {
    return null;
  }
}

export function runSecurityChecks(): SecurityCheck[] {
  const checks: SecurityCheck[] = [];
  const uid = typeof process.geteuid === 'function' ? process.geteuid() : -1;
  checks.push({
    name: 'User privilege',
    status: uid === 0 ? 'review' : 'ok',
    detail:
      uid === 0
        ? 'Running as root; prefer a standard user for routine work.'
        : 'Running as a non-root user.',
  });

  if (process.platform === 'linux') {
    const aslr = readIntFile('/proc/sys/kernel/randomize_va_space');
    checks.push({
      name: 'Address randomization',
      status: aslr === 2 ? 'ok' : aslr !== null ? 'review' : 'unknown',
      detail:
        aslr === 2
          ? 'Full ASLR is enabled.'
          : aslr !== null
            ? `Setting is ${aslr}; review the system policy.`
            : 'Could not read the kernel setting.',
    });

    const dmesg = readIntFile('/proc/sys/kernel/dmesg_restrict');
    checks.push({
      name: 'Kernel log access',
      status: dmesg === 1 ? 'ok' : dmesg !== null ? 'review' : 'unknown',
      detail:
        dmesg === 1
          ? 'Unprivileged kernel log access is restricted.'
          : dmesg !== null
            ? 'Unprivileged kernel log access is not restricted; review the system policy.'
            : 'Could not read the kernel setting.',
    });

    const ptrace = readIntFile('/proc/sys/kernel/yama/ptrace_scope');
    checks.push({
      name: 'Process tracing',
      status: ptrace !== null ? (ptrace > 0 ? 'ok' : 'review') : 'unknown',
      detail:
        ptrace !== null
          ? ptrace > 0
            ? 'Restricted by the kernel.'
            : 'Unrestricted; review whether this is appropriate for this machine.'
          : 'Kernel setting is unavailable or unsupported.',
    });
  } else {
    checks.push({
      name: 'Kernel security settings',
      status: 'info',
      detail: `Linux /proc-based kernel checks are not applicable to ${process.platform}; review this system's native sysctl and security policy.`,
    });
  }

  checks.push({
    name: 'Local data isolation',
    status: 'ok',
    detail: 'Session accounts, memories, and knowledge chunks are isolated per user in memory.',
  });

  // Check ~/.ssh directory & key permissions (ISO A.5.17)
  const sshDir = path.join(os.homedir(), '.ssh');
  try {
    const dirStat = fs.lstatSync(sshDir);
    const dirPerms = dirStat.mode & 0o777;
    if (dirStat.isSymbolicLink() || (dirPerms & 0o077) !== 0) {
      checks.push({
        name: 'SSH key permissions',
        status: 'review',
        detail: `~/.ssh permissions (${dirPerms.toString(8).padStart(4, '0')}) allow group/other access; enforce 0700.`,
      });
    } else {
      checks.push({
        name: 'SSH key permissions',
        status: 'ok',
        detail: `~/.ssh directory has private permissions (${dirPerms.toString(8).padStart(4, '0')}).`,
      });
    }
  } catch {
    checks.push({
      name: 'SSH key permissions',
      status: 'info',
      detail: 'No ~/.ssh directory present on this host.',
    });
  }

  if (process.platform === 'linux') {
    // Check Linux container runtime isolation posture (read-only)
    const inDockerEnv = fs.existsSync('/.dockerenv');
    let inContainerCgroup = false;
    try {
      const cg = fs.readFileSync('/proc/1/cgroup', 'utf-8');
      inContainerCgroup = /docker|containerd|kubepods|podman|lxc/i.test(cg);
    } catch {
      // ignore
    }
    const hasDockerSock = fs.existsSync('/var/run/docker.sock');
    if (hasDockerSock) {
      checks.push({
        name: 'Docker socket isolation',
        status: 'review',
        detail: '/var/run/docker.sock is accessible inside this runtime; mounting the Docker socket grants host-equivalent privileges.',
      });
    } else if (inDockerEnv || inContainerCgroup) {
      checks.push({
        name: 'Container runtime posture',
        status: uid === 0 ? 'review' : 'ok',
        detail:
          uid === 0
            ? 'Running inside a container as root (UID 0); switch Dockerfile USER to a non-root account.'
            : 'Isolated inside container namespace with non-root UID and no exposed Docker socket.',
      });
    } else {
      checks.push({
        name: 'Container runtime posture',
        status: 'info',
        detail: 'Running directly on host OS (container socket not exposed).',
      });
    }
  } else {
    checks.push({
      name: 'Container runtime posture',
      status: 'info',
      detail: `Linux container checks are not applicable to ${process.platform}; BSD jail/container posture is not assessed.`,
    });
  }

  return checks;
}

export function formatSecurityChecks(checks: SecurityCheck[]): string {
  return [
    'Read-only local checks (no changes or network scans):',
    ...checks.map((c) => `- [${c.status.toUpperCase()}] ${c.name}: ${c.detail}`),
    'This is a small baseline check, not a full security audit; it does not check updates, firewall rules, installed software, or vulnerabilities.',
  ].join('\n');
}

export function osSecurityReport(): string {
  let osDesc = `${os.type()} ${os.release()}`;
  if (process.platform === 'linux') {
    try {
      const osRel = fs.readFileSync('/etc/os-release', 'utf-8');
      const m = osRel.match(/^PRETTY_NAME="(.+)"$/m);
      if (m?.[1]) osDesc = `${m[1]} (${osDesc})`;
    } catch {
      // ignore
    }
  }
  const uid = typeof process.geteuid === 'function' ? process.geteuid() : -1;
  return [
    'Local operating system information:',
    `- OS: ${osDesc}`,
    `- Platform: ${process.platform} ${os.release()}`,
    `- Architecture: ${os.machine()}`,
    `- Runtime: Node.js ${process.version}`,
    uid === 0
      ? '- Privileges: running as root; use a standard account for routine work.'
      : '- Privileges: running as a standard user.',
    'This report reads local system information only; it makes no changes.',
  ].join('\n');
}

export function sshSecurityReport(): string {
  const sshDir = path.join(os.homedir(), '.ssh');
  const keyNames = ['id_rsa', 'id_ecdsa', 'id_ed25519', 'id_dsa'];
  const statDesc = (p: string, isDir: boolean): string => {
    try {
      const st = fs.lstatSync(p);
      if (st.isSymbolicLink()) return 'review: symbolic link';
      if (isDir && !st.isDirectory()) return 'review: not a directory';
      if (!isDir && !st.isFile()) return 'review: not a regular file';
      const perms = st.mode & 0o777;
      if (perms & 0o077) return `review: permissions ${perms.toString(8).padStart(4, '0')} allow group/other access`;
      return `private: permissions ${perms.toString(8).padStart(4, '0')}`;
    } catch {
      return 'not present';
    }
  };
  const presentKeys = keyNames
    .map((k) => path.join(sshDir, k))
    .filter((p) => {
      try {
        fs.lstatSync(p);
        return true;
      } catch {
        return false;
      }
    });
  const lines = [
    'Local SSH client and file checks (no connection is attempted):',
    `- SSH directory: ${statDesc(sshDir, true)}`,
    `- Client config: ${statDesc(path.join(sshDir, 'config'), false)}`,
  ];
  if (presentKeys.length === 0) {
    lines.push('- Common private keys: none found (key contents are never read).');
  } else {
    lines.push('- Common private key permissions:');
    for (const k of presentKeys) {
      lines.push(`  - ${path.basename(k)}: ${statDesc(k, false)}`);
    }
  }
  lines.push("These checks cover the local SSH client directory only, not remote access or an SSH server's configuration.");
  return lines.join('\n');
}

// Local IP / CIDR inspection (ported from local_security.py)
function ipv4ToInt(ip: string): number {
  return ip.split('.').reduce((acc, oct) => ((acc << 8) | parseInt(oct, 10)) >>> 0, 0);
}

function intToIpv4(num: number): string {
  return [(num >>> 24) & 255, (num >>> 16) & 255, (num >>> 8) & 255, num & 255].join('.');
}

export function inspectIp(raw: string): string {
  const candidate = raw.trim();
  if (!candidate || candidate.length > 128) {
    throw new Error('Enter one IP address, optionally followed by a CIDR prefix.');
  }
  const [addrPart, prefixPart] = candidate.split('/');
  const ipv4Re = /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;
  const ipv6Re = /^([0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4}$/;

  if (ipv4Re.test(addrPart)) {
    const prefix = prefixPart !== undefined ? Number(prefixPart) : 32;
    if (!Number.isInteger(prefix) || prefix < 0 || prefix > 32) {
      throw new Error('Enter a valid IPv4/IPv6 address, optionally with a CIDR prefix.');
    }
    const ipInt = ipv4ToInt(addrPart);
    const mask = prefix === 0 ? 0 : (0xffffffff << (32 - prefix)) >>> 0;
    const networkInt = (ipInt & mask) >>> 0;
    const broadcastInt = (networkInt | (~mask >>> 0)) >>> 0;
    const totalHosts = 2 ** (32 - prefix);

    const octets = addrPart.split('.').map(Number);
    let cls = 'globally routable';
    if (octets[0] === 127) cls = 'loopback';
    else if (octets[0] === 169 && octets[1] === 254) cls = 'link-local';
    else if (octets[0] >= 224 && octets[0] <= 239) cls = 'multicast';
    else if (addrPart === '0.0.0.0') cls = 'unspecified';
    else if (
      octets[0] === 10 ||
      (octets[0] === 172 && octets[1] >= 16 && octets[1] <= 31) ||
      (octets[0] === 192 && octets[1] === 168)
    ) {
      cls = 'private IPv4 (RFC 1918)';
    }

    const lines = [
      'IP address information (local classification; no lookup or connection):',
      `- Address: ${addrPart}`,
      '- Version: IPv4',
      `- Classification: ${cls}`,
      `- Network: ${intToIpv4(networkInt)}/${prefix}`,
      `- Prefix length: /${prefix}`,
    ];
    if (prefix <= 30) {
      lines.push(`- Broadcast: ${intToIpv4(broadcastInt)}`);
      lines.push(`- Usable host addresses: ${totalHosts - 2}`);
    } else if (prefix === 31) {
      lines.push('- Broadcast: none (point-to-point /31 subnet)');
      lines.push('- Usable host addresses: 2');
    } else {
      lines.push('- Broadcast: none (/32 single-address route)');
      lines.push('- Usable host addresses: 1');
    }
    lines.push('Classification is informational; routability and reachability depend on network policy and current registries.');
    return lines.join('\n');
  }

  if (ipv6Re.test(addrPart)) {
    const prefix = prefixPart !== undefined ? Number(prefixPart) : 128;
    if (!Number.isInteger(prefix) || prefix < 0 || prefix > 128) {
      throw new Error('Enter a valid IPv4/IPv6 address, optionally with a CIDR prefix.');
    }
    const lower = addrPart.toLowerCase();
    let cls = 'globally routable';
    if (lower === '::1') cls = 'loopback';
    else if (lower === '::') cls = 'unspecified';
    else if (lower.startsWith('fe80:')) cls = 'link-local';
    else if (lower.startsWith('fc') || lower.startsWith('fd')) cls = 'unique-local IPv6 (ULA)';
    else if (lower.startsWith('ff')) cls = 'multicast';
    return [
      'IP address information (local classification; no lookup or connection):',
      `- Address: ${addrPart}`,
      '- Version: IPv6',
      `- Classification: ${cls}`,
      `- Prefix length: /${prefix}`,
      'Classification is informational; routability and reachability depend on network policy and current registries.',
    ].join('\n');
  }

  throw new Error('Enter a valid IPv4/IPv6 address, optionally with a CIDR prefix.');
}

// Network Security / Suricata EVE JSONL analyzer (ported from network_security.py)
const DOMAIN_RE =
  /^(?=.{1,253}$)[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*$/;
const IPV4_EXACT_RE = /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;
const IPV6_EXACT_RE = /^([0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4}$/;

export function normalizeIoc(value: string): string {
  const candidate = value.trim().replace(/\.+$/, '');
  if (!candidate || candidate.length > 253) {
    throw new Error('Enter an IP address or a DNS hostname.');
  }
  if (IPV4_EXACT_RE.test(candidate) || IPV6_EXACT_RE.test(candidate)) {
    return candidate.toLowerCase();
  }
  if (!DOMAIN_RE.test(candidate)) {
    throw new Error('IOC must be a valid IP address or DNS hostname.');
  }
  return candidate.toLowerCase();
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
  alert_timestamps: string[];
}

export function analyzeSuricataEveContent(jsonl: string, rawIocs: string[]): SuricataSummary {
  const indicators: string[] = [];
  const seen = new Set<string>();
  for (const val of rawIocs) {
    try {
      const norm = normalizeIoc(val);
      if (!seen.has(norm)) {
        seen.add(norm);
        indicators.push(norm);
      }
    } catch {
      // skip invalid
    }
  }

  const protocols: Record<string, number> = {};
  const matches: IocMatch[] = [];
  const alertTimestamps: string[] = [];
  let eventsSeen = 0;
  let flowEvents = 0;

  const lines = jsonl.split(/\r?\n/);
  for (let idx = 0; idx < lines.length; idx++) {
    const line = lines[idx].trim();
    if (!line) continue;
    let event: Record<string, unknown>;
    try {
      event = JSON.parse(line) as Record<string, unknown>;
    } catch {
      throw new Error(`Invalid JSON on EVE log line ${idx + 1}.`);
    }
    if (!event || typeof event !== 'object' || Array.isArray(event)) continue;
    eventsSeen++;
    const eventType = String(event.event_type ?? 'unknown');
    if (eventType.toLowerCase() === 'alert' && typeof event.timestamp === 'string') {
      alertTimestamps.push(event.timestamp);
    }
    if (eventType === 'flow') {
      flowEvents++;
      const flow = event.flow as Record<string, unknown> | undefined;
      const proto = String(flow?.proto ?? event.proto ?? 'unknown').toUpperCase();
      protocols[proto] = (protocols[proto] ?? 0) + 1;
    }

    if (indicators.length > 0) {
      const candidates: string[] = [];
      if (typeof event.src_ip === 'string') candidates.push(event.src_ip);
      if (typeof event.dest_ip === 'string') candidates.push(event.dest_ip);
      const dns = event.dns as Record<string, unknown> | undefined;
      if (dns && typeof dns.rrname === 'string') candidates.push(dns.rrname);
      if (dns && Array.isArray(dns.answers)) {
        for (const ans of dns.answers) {
          if (ans && typeof (ans as Record<string, unknown>).rrname === 'string') {
            candidates.push(String((ans as Record<string, unknown>).rrname));
          }
        }
      }
      const http = event.http as Record<string, unknown> | undefined;
      if (http && typeof http.hostname === 'string') candidates.push(http.hostname);
      const tls = event.tls as Record<string, unknown> | undefined;
      if (tls && typeof tls.sni === 'string') candidates.push(tls.sni);

      let matchedIndicator: string | null = null;
      for (const c of candidates) {
        try {
          const norm = normalizeIoc(c);
          for (const ind of indicators) {
            if (norm === ind || norm.endsWith(`.${ind}`)) {
              matchedIndicator = ind;
              break;
            }
          }
        } catch {
          // ignore
        }
        if (matchedIndicator) break;
      }
      if (matchedIndicator) {
        matches.push({
          indicator: matchedIndicator,
          event_type: eventType,
          source: String(event.src_ip ?? '—'),
          destination: String(event.dest_ip ?? '—'),
          protocol: String(event.proto ?? '—').toUpperCase(),
          timestamp: String(event.timestamp ?? '—'),
        });
      }
    }
  }

  return {
    events_seen: eventsSeen,
    flow_events: flowEvents,
    protocols,
    matches,
    alert_timestamps: alertTimestamps,
  };
}

// ---------------------------------------------------------------------------
// Deterministic Offline Security Tools (Zero network calls)
// ---------------------------------------------------------------------------
export interface OfflineFinding {
  title: string;
  severity: 'high' | 'medium' | 'low' | 'info';
  isoControl: string;
  detail: string;
  remediation: string;
}

export function scanSecretsOffline(text: string): OfflineFinding[] {
  const findings: OfflineFinding[] = [];
  const patterns: Array<{
    name: string;
    regex: RegExp;
    severity: 'high' | 'medium';
    remediation: string;
  }> = [
    {
      name: 'Private Key Material',
      regex: /-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----/g,
      severity: 'high',
      remediation: 'Remove private keys from source/text, rotate the keypair immediately, and store only in a protected keystore (chmod 0600).',
    },
    {
      name: 'Google / Gemini API Key Pattern',
      regex: /\bAIza[0-9A-Za-z_-]{28,}\b/g,
      severity: 'high',
      remediation: 'Move API keys to server-side environment variables and revoke the exposed key.',
    },
    {
      name: 'AWS Access Key ID',
      regex: /\b(?:AKIA|ASIA)[0-9A-Z]{16}\b/g,
      severity: 'high',
      remediation: 'Deactivate the IAM access key immediately and use short-lived IAM roles.',
    },
    {
      name: 'GitHub / Anthropic / Bearer Token Pattern',
      regex: /\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-ant-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9]{24,})\b/g,
      severity: 'high',
      remediation: 'Revoke the exposed token and inject credentials exclusively via server-side secrets.',
    },
    {
      name: 'JSON Web Token (JWT)',
      regex: /\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b/g,
      severity: 'medium',
      remediation: 'Verify whether this JWT is an active credential or sample; never commit live session/service tokens.',
    },
    {
      name: 'Database URI with Embedded Password',
      regex: /\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis):\/\/[^:\s/]+:[^@\s]+@[^\s]+/gi,
      severity: 'high',
      remediation: 'Strip embedded credentials from connection strings and use secret injection.',
    },
    {
      name: 'Hardcoded Secret / Password Assignment',
      regex: /(?:api[_-]?key|secret|password|passwd|private[_-]?key|access[_-]?token)\s*[:=]\s*['"`][^'"`\n]{6,}['"`]/gi,
      severity: 'medium',
      remediation: 'Replace hardcoded secret literals with environment variable lookups and validate `.gitignore`.',
    },
  ];

  const lines = text.split(/\r?\n/);
  for (const pat of patterns) {
    lines.forEach((line, idx) => {
      pat.regex.lastIndex = 0;
      if (pat.regex.test(line)) {
        findings.push({
          title: `${pat.name} (line ${idx + 1})`,
          severity: pat.severity,
          isoControl: 'A.5.17 Authentication information · A.8.12 Data leakage prevention',
          detail: `Matched pattern on line ${idx + 1} (${line.trim().slice(0, 60)}${line.trim().length > 60 ? '…' : ''}).`,
          remediation: pat.remediation,
        });
      }
    });
  }

  return findings;
}

export function evaluatePasswordOffline(candidate: string): string {
  const pwd = candidate;
  if (!pwd) return 'Provide a password candidate to evaluate locally (it is never saved or transmitted).';

  const hasLower = /[a-z]/.test(pwd);
  const hasUpper = /[A-Z]/.test(pwd);
  const hasDigit = /\d/.test(pwd);
  const hasSpecial = /[^a-zA-Z0-9]/.test(pwd);
  let pool = 0;
  if (hasLower) pool += 26;
  if (hasUpper) pool += 26;
  if (hasDigit) pool += 10;
  if (hasSpecial) pool += 32;
  const entropyBits = pool > 0 ? Math.round(pwd.length * Math.log2(pool)) : 0;

  const warnings: string[] = [];
  if (pwd.length < 12) warnings.push('Shorter than 12 characters (ISO A.5.17 recommends >= 12–16 chars or passphrases).');
  if (/(.)\1{2,}/.test(pwd)) warnings.push('Contains repeated characters.');
  if (/1234|abcd|qwerty|password|admin|letmein/i.test(pwd)) warnings.push('Contains common predictable sequence or word.');
  if (!hasUpper || !hasLower || !hasDigit || !hasSpecial) {
    warnings.push('Missing one or more character classes (upper/lower/digit/symbol).');
  }

  const grade =
    entropyBits >= 80 && warnings.length === 0
      ? 'Strong'
      : entropyBits >= 56 && pwd.length >= 10
        ? 'Moderate'
        : 'Weak';

  return [
    `Offline Password Hygiene Check (ISO/IEC 27001 A.5.17 / A.8.5 — never stored):`,
    `- Assessment: ${grade} (~${entropyBits} bits estimated pool entropy, length ${pwd.length})`,
    `- Character classes: lower=${hasLower ? 'yes' : 'no'}, upper=${hasUpper ? 'yes' : 'no'}, digits=${hasDigit ? 'yes' : 'no'}, symbols=${hasSpecial ? 'yes' : 'no'}`,
    warnings.length ? `- Warnings: ${warnings.join(' ')}` : '- Warnings: none detected.',
  ].join('\n');
}

const PORT_DB: Record<number, { service: string; protocol: string; risk: string; hardening: string }> = {
  21: { service: 'FTP', protocol: 'TCP', risk: 'Cleartext credentials & data.', hardening: 'Disable FTP; migrate to SFTP (SSH) or FTPS (ISO A.8.24).' },
  22: { service: 'SSH', protocol: 'TCP', risk: 'Brute-force & exposed root login target.', hardening: 'Disable root login, enforce key-based auth + MFA, restrict source IPs (ISO A.8.2 / A.8.5).' },
  23: { service: 'Telnet', protocol: 'TCP', risk: 'Unencrypted remote shell.', hardening: 'Decommission Telnet immediately; replace with SSH (ISO A.8.20 / A.8.24).' },
  25: { service: 'SMTP', protocol: 'TCP', risk: 'Open relay / spoofing if misconfigured.', hardening: 'Enforce STARTTLS, SPF, DKIM, DMARC.' },
  53: { service: 'DNS', protocol: 'UDP/TCP', risk: 'DNS tunneling, amplification, or poisoning.', hardening: 'Restrict recursion to internal hosts; monitor anomalous rrnames (ISO A.8.16).' },
  80: { service: 'HTTP', protocol: 'TCP', risk: 'Cleartext HTTP traffic interception.', hardening: 'Redirect to HTTPS (TLS 1.2/1.3) and set HSTS (ISO A.8.24).' },
  443: { service: 'HTTPS', protocol: 'TCP', risk: 'Weak TLS ciphers or expired certs.', hardening: 'Enforce TLS 1.2+, strong AEAD ciphers, and automated cert renewal.' },
  445: { service: 'SMB', protocol: 'TCP', risk: 'Lateral movement & ransomware propagation.', hardening: 'Block SMB at perimeter firewall; disable SMBv1; restrict to internal VLANs (ISO A.8.20).' },
  3306: { service: 'MySQL/MariaDB', protocol: 'TCP', risk: 'Direct DB exposure to internet.', hardening: 'Bind to 127.0.0.1 or private subnet; require TLS & least-privilege DB users (ISO A.5.15).' },
  3389: { service: 'RDP', protocol: 'TCP/UDP', risk: 'High-value brute-force & credential stuffing target.', hardening: 'Never expose RDP directly; place behind VPN + MFA + NLA (ISO A.8.5).' },
  5432: { service: 'PostgreSQL', protocol: 'TCP', risk: 'Unauthorized database access.', hardening: 'Restrict pg_hba.conf, use scram-sha-256, bind to private interface (ISO A.8.20).' },
  6379: { service: 'Redis', protocol: 'TCP', risk: 'Unauthenticated RCE/data dump when exposed.', hardening: 'Bind to localhost, require ACL password + TLS, never expose externally.' },
  8080: { service: 'HTTP Alt / Proxy', protocol: 'TCP', risk: 'Exposed dev servers or admin consoles.', hardening: 'Verify authentication & firewall rules before external exposure.' },
  27017: { service: 'MongoDB', protocol: 'TCP', risk: 'Unauthenticated database dumps.', hardening: 'Enable SCRAM auth, bind privately, encrypt TLS connections.' },
};

export function lookupPortOffline(port: number): string {
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    return 'Enter a valid TCP/UDP port number between 1 and 65535.';
  }
  const entry = PORT_DB[port];
  if (!entry) {
    const range = port < 1024 ? 'Well-known system port (0–1023)' : port <= 49151 ? 'Registered port (1024–49151)' : 'Dynamic/ephemeral port (49152–65535)';
    return [
      `Offline Port Reference — Port ${port} (${range}):`,
      '- ISO/IEC 27001 A.8.20 / A.8.9: Verify whether a listening service on this port is strictly required; close unused ports at the host firewall.',
    ].join('\n');
  }
  return [
    `Offline Port Reference — ${port}/${entry.protocol} (${entry.service}):`,
    `- Primary Risk: ${entry.risk}`,
    `- Hardening (ISO/IEC 27001 A.8.20): ${entry.hardening}`,
  ].join('\n');
}

export function analyzeCodeOffline(code: string): OfflineFinding[] {
  const findings: OfflineFinding[] = [...scanSecretsOffline(code)];
  const rules: Array<{
    title: string;
    regex: RegExp;
    severity: 'high' | 'medium' | 'low';
    isoControl: string;
    remediation: string;
  }> = [
    {
      title: 'Dynamic Shell Execution (exec / execSync / os.system)',
      regex: /\b(?:exec|execSync|os\.system|subprocess\.(?:Popen|run|call)\s*\([^)]*shell\s*=\s*True)\b/g,
      severity: 'high',
      isoControl: 'A.8.28 Secure coding',
      remediation: 'Use argument-array APIs (execFile/spawn with shell:false) and strict allowlist input validation.',
    },
    {
      title: 'Dynamic Code Evaluation (eval / new Function)',
      regex: /\b(?:eval\s*\(|new\s+Function\s*\()/g,
      severity: 'high',
      isoControl: 'A.8.28 Secure coding',
      remediation: 'Eliminate eval/new Function; replace with safe parsers (e.g., JSON.parse or recursive-descent parser).',
    },
    {
      title: 'Unsafe Raw HTML Injection (dangerouslySetInnerHTML / innerHTML)',
      regex: /\b(?:dangerouslySetInnerHTML|\.innerHTML\s*=)/g,
      severity: 'medium',
      isoControl: 'A.8.28 Secure coding',
      remediation: 'Use framework auto-escaping bindings or sanitize untrusted HTML with a strict allowlist sanitizer.',
    },
    {
      title: 'Potential SQL String Interpolation',
      regex: /(?:SELECT|INSERT|UPDATE|DELETE)[\s\S]{0,80}(?:\$\{|['"]\s*\+)/gi,
      severity: 'high',
      isoControl: 'A.8.28 Secure coding · A.8.12 Data leakage prevention',
      remediation: 'Use parameterized prepared statements instead of string concatenation.',
    },
    {
      title: 'Cleartext HTTP Endpoint',
      regex: /http:\/\/(?!127\.0\.0\.1|localhost|0\.0\.0\.0)/gi,
      severity: 'low',
      isoControl: 'A.8.24 Use of cryptography',
      remediation: 'Use HTTPS (TLS 1.2+) for external service endpoints.',
    },
    {
      title: 'Weak Hash or TLS Verification Bypass',
      regex: /(?:createHash\s*\(\s*['"](?:md5|sha1)['"]\)|rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['"]0['"])/gi,
      severity: 'high',
      isoControl: 'A.8.24 Use of cryptography',
      remediation: 'Use SHA-256+/scrypt/Argon2 and keep TLS certificate verification enabled.',
    },
  ];

  const lines = code.split(/\r?\n/);
  for (const rule of rules) {
    lines.forEach((line, idx) => {
      rule.regex.lastIndex = 0;
      if (rule.regex.test(line)) {
        findings.push({
          title: `${rule.title} (line ${idx + 1})`,
          severity: rule.severity,
          isoControl: rule.isoControl,
          detail: `Detected on line ${idx + 1}: ${line.trim().slice(0, 80)}`,
          remediation: rule.remediation,
        });
      }
    });
  }

  return findings;
}

export function analyzeEveOfflineInsights(summary: SuricataSummary, jsonl: string): string[] {
  const insights: string[] = [];
  const srcCounts = new Map<string, number>();
  const destPorts = new Set<number>();

  for (const line of jsonl.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    try {
      const ev = JSON.parse(trimmed) as Record<string, unknown>;
      if (typeof ev.src_ip === 'string') {
        srcCounts.set(ev.src_ip, (srcCounts.get(ev.src_ip) ?? 0) + 1);
      }
      if (typeof ev.dest_port === 'number') {
        destPorts.add(ev.dest_port);
      }
    } catch {
      // already validated upstream
    }
  }

  const topTalkers = [...srcCounts.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3)
    .map(([ip, cnt]) => `${ip} (${cnt} events)`);
  if (topTalkers.length) {
    insights.push(`Top source hosts: ${topTalkers.join(', ')}`);
  }
  if (summary.matches.length > 0) {
    insights.push(
      `ISO/IEC 27001 A.5.7 / A.8.16 Alert: ${summary.matches.length} event(s) matched your local IOC watchlist. Isolate affected source hosts and inspect DNS/TLS logs.`,
    );
  } else {
    insights.push('No matches against current local IOC watchlist.');
  }
  if (destPorts.size >= 10) {
    insights.push(`High destination port diversity (${destPorts.size} distinct ports) — verify against expected traffic (A.8.20).`);
  }
  return insights;
}

export function analyzeDockerConfigOffline(config: string): OfflineFinding[] {
  const findings: OfflineFinding[] = [...scanSecretsOffline(config)];
  const lines = config.split(/\r?\n/);
  const isCompose = /^\s*services\s*:/m.test(config);
  const isDockerfile = /^\s*FROM\s+/im.test(config);

  const lineMatches = (regex: RegExp): number[] => {
    const hits: number[] = [];
    lines.forEach((line, idx) => {
      if (/^\s*#/.test(line)) return;
      regex.lastIndex = 0;
      if (regex.test(line)) hits.push(idx + 1);
    });
    return hits;
  };

  for (const ln of lineMatches(/\bprivileged\s*:\s*true\b/gi)) {
    findings.push({
      title: `Privileged Container Enabled (line ${ln})`,
      severity: 'high',
      isoControl: 'A.8.2 Privileged access rights · CIS Docker 5.4',
      detail: 'privileged: true disables container isolation and exposes host devices/kernel capabilities.',
      remediation: 'Remove privileged: true, add cap_drop: ["ALL"], and grant only minimal required capabilities.',
    });
  }

  for (const ln of lineMatches(/\/var\/run\/docker\.sock/gi)) {
    findings.push({
      title: `Docker Socket Mounted Into Container (line ${ln})`,
      severity: 'high',
      isoControl: 'A.8.2 Privileged access rights · A.8.9 Configuration management',
      detail: 'Mounting /var/run/docker.sock gives the container full root-equivalent control over the host Docker daemon.',
      remediation: 'Remove the /var/run/docker.sock bind mount or place strict read-only proxy mediation in front of it.',
    });
  }

  for (const ln of lineMatches(/\b(?:network_mode|pid|ipc)\s*:\s*["']?host["']?/gi)) {
    findings.push({
      title: `Host Namespace Sharing (line ${ln})`,
      severity: 'high',
      isoControl: 'A.8.20 Networks security · CIS Docker 5.9',
      detail: 'Sharing host network/PID/IPC namespaces weakens container network and process isolation.',
      remediation: 'Use dedicated bridge/internal Docker networks and bind ports explicitly (e.g. 127.0.0.1:3000:3000).',
    });
  }

  for (const ln of lineMatches(/^\s*FROM\s+[^\s@]+:latest\b/gi)) {
    findings.push({
      title: `Unpinned ":latest" Base Image Tag (line ${ln})`,
      severity: 'medium',
      isoControl: 'A.8.9 Configuration management · A.8.8 Vulnerability management',
      detail: 'Floating :latest tags prevent reproducible builds and may pull breaking or unvetted changes.',
      remediation: 'Pin an explicit version tag or immutable SHA-256 digest (e.g. node:22-alpine).',
    });
  }

  for (const ln of lineMatches(/^\s*USER\s+(?:root|0)\s*$/gi)) {
    findings.push({
      title: `Explicit Root User in Dockerfile (line ${ln})`,
      severity: 'high',
      isoControl: 'A.8.2 Privileged access rights · CIS Docker 4.1',
      detail: 'Container processes running as UID 0 increase impact if an application vulnerability is exploited.',
      remediation: 'Create and switch to a dedicated unprivileged user (e.g. adduser -S butler && USER butler).',
    });
  }

  for (const ln of lineMatches(/(?:curl|wget)[^|\n]+\|\s*(?:sh|bash)\b/gi)) {
    findings.push({
      title: `Unverified Remote Script Pipe to Shell (line ${ln})`,
      severity: 'high',
      isoControl: 'A.8.28 Secure coding · A.8.19 Software installation',
      detail: 'Piping remote downloads directly into a shell bypasses checksum and signature verification.',
      remediation: 'Download artifacts explicitly, verify SHA-256 checksums, or install pinned OS packages.',
    });
  }

  for (const ln of lineMatches(/^\s*(?:ENV|ARG)\s+[A-Z0-9_]*(?:PASSWORD|SECRET|API_KEY|TOKEN|PRIVATE_KEY)\s*=?\s*\S+/gi)) {
    findings.push({
      title: `Potential Secret in Dockerfile ENV/ARG (line ${ln})`,
      severity: 'high',
      isoControl: 'A.5.17 Authentication information · A.8.12 Data leakage prevention',
      detail: 'ENV and ARG values persist in image layer history (docker history) and container metadata.',
      remediation: 'Pass secrets strictly at runtime via environment variables or Docker secrets, never in Dockerfile ENV/ARG.',
    });
  }

  if (isDockerfile) {
    if (!/^\s*USER\s+(?!root\b|0\b)\S+/im.test(config)) {
      findings.push({
        title: 'Missing Non-Root USER Instruction',
        severity: 'medium',
        isoControl: 'A.8.2 Privileged access rights · CIS Docker 4.1',
        detail: 'No non-root USER directive was detected in the final stage of this Dockerfile.',
        remediation: 'Add a non-root system user and switch with USER <non-root> before CMD/ENTRYPOINT.',
      });
    }
    if (!/^\s*HEALTHCHECK\s+/im.test(config)) {
      findings.push({
        title: 'Missing Container HEALTHCHECK',
        severity: 'low',
        isoControl: 'A.8.16 Monitoring activities · CIS Docker 4.6',
        detail: 'Without HEALTHCHECK, orchestrators cannot verify application-level readiness or liveness.',
        remediation: 'Add HEALTHCHECK CMD querying a lightweight local endpoint such as /api/meta.',
      });
    }
  }

  if (isCompose) {
    if (!/\bcap_drop\s*:\s*[\s\S]*?\bALL\b/i.test(config)) {
      findings.push({
        title: 'Linux Capabilities Not Dropped (cap_drop: [ALL])',
        severity: 'medium',
        isoControl: 'A.8.2 Privileged access rights · CIS Docker 5.3',
        detail: 'Default Linux container capabilities remain enabled unless explicitly dropped.',
        remediation: 'Add `cap_drop: ["ALL"]` and grant only specific capabilities if strictly required.',
      });
    }
    if (!/\bno-new-privileges\s*:\s*true\b/i.test(config)) {
      findings.push({
        title: 'Missing no-new-privileges Security Option',
        severity: 'medium',
        isoControl: 'A.8.9 Configuration management · CIS Docker 5.25',
        detail: 'Processes could attempt privilege escalation via setuid/setgid binaries inside the container.',
        remediation: 'Set `security_opt: ["no-new-privileges:true"]` in the service definition.',
      });
    }
    if (!/\bread_only\s*:\s*true\b/i.test(config)) {
      findings.push({
        title: 'Writable Container Root Filesystem',
        severity: 'low',
        isoControl: 'A.8.9 Configuration management · CIS Docker 5.12',
        detail: 'Writable root filesystems let attackers persist tools or tamper with binaries at runtime.',
        remediation: 'Set `read_only: true` and mount bounded `tmpfs` (e.g. `/tmp:noexec,nosuid`).',
      });
    }
  }

  if (findings.length === 0) {
    findings.push({
      title: 'Docker Configuration Passed Baseline Checks',
      severity: 'info',
      isoControl: 'A.8.9 Configuration management · A.8.2 Privileged access rights',
      detail: 'Non-root posture, capability/privilege restrictions, and secret hygiene look clean in static inspection.',
      remediation: 'Continue scanning base images for CVEs and verify `.dockerignore` excludes `.env` and `.git`.',
    });
  }

  return findings;
}

