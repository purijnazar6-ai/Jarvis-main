"""Short, defensive cybersecurity course available from the assistant."""
from __future__ import annotations

from .i18n import get_lang

_LESSONS = {
    "en": (
        {
            "title": "Security fundamentals",
            "learn": "Confidentiality, integrity, and availability are the core security goals. "
                     "Use least privilege: give each person and app only the access it needs.",
            "practice": "List one important account or file and what could happen if it were exposed, changed, or unavailable.",
            "question": "Which principle limits a user's access to only what they need?",
            "answers": ("Defense in depth", "Least privilege", "Availability"),
            "correct": 1,
            "explanation": "Least privilege limits access to the minimum needed.",
        },
        {
            "title": "Threat modeling",
            "learn": "Start with assets, likely threats, weaknesses, and impact. Prioritize realistic risks "
                     "instead of trying to defend against everything equally.",
            "practice": "For one device, name an asset, a plausible threat, and one proportionate safeguard.",
            "question": "What should you identify before choosing a safeguard?",
            "answers": ("Only the brand of the device", "Assets, threats, and likely impact", "A tool to install"),
            "correct": 1,
            "explanation": "A safeguard should address a risk to an asset.",
        },
        {
            "title": "Accounts and authentication",
            "learn": "Use unique passwords stored in a reputable password manager and enable MFA, preferably "
                     "a passkey or authenticator. Never share one-time codes; review recovery options.",
            "practice": "Enable MFA on an important account and store its recovery codes securely.",
            "question": "Why use a different password for every account?",
            "answers": ("It prevents one leaked password from unlocking other accounts",
                        "It makes passwords easier to remember", "It removes the need for MFA"),
            "correct": 0,
            "explanation": "Unique passwords contain the impact of a credential leak.",
        },
        {
            "title": "Secure devices and updates",
            "learn": "Install security updates promptly, use screen locks and device encryption, remove "
                     "software you no longer need, and use a standard account for everyday work.",
            "practice": "Check update status, screen-lock settings, and whether disk encryption is enabled.",
            "question": "Which account is preferable for routine work?",
            "answers": ("A standard user account", "The administrator account at all times", "A shared account"),
            "correct": 0,
            "explanation": "A standard account reduces damage from mistakes and compromised apps.",
        },
        {
            "title": "Network basics",
            "learn": "A firewall controls network connections; HTTPS protects data in transit to a site "
                     "but does not prove that the site itself is trustworthy. Avoid unknown Wi-Fi and "
                     "disable services you do not use.",
            "practice": "Review your device's firewall status and remove one unneeded network-sharing feature.",
            "question": "What does HTTPS mainly protect?",
            "answers": ("The trustworthiness of every page", "Data in transit between browser and site",
                        "A device from every kind of malware"),
            "correct": 1,
            "explanation": "HTTPS encrypts the connection; it does not guarantee the site's intent.",
        },
        {
            "title": "Logs and suspicious activity",
            "learn": "Logs help establish what happened and when. Look for context and patterns, such as "
                     "repeated failed sign-ins, unfamiliar successful sign-ins, and changes you did not make. "
                     "A single alert is not proof of compromise.",
            "practice": "Review recent sign-in activity for one account and confirm unfamiliar events through its official site.",
            "question": "Does one unusual log event prove an account was compromised?",
            "answers": ("Yes, always", "No; verify it and assess surrounding context", "Only if it happened at night"),
            "correct": 1,
            "explanation": "An alert is a signal to investigate, not a conclusion by itself.",
        },
        {
            "title": "Backups and incident response",
            "learn": "Keep more than one backup, including one isolated from everyday access, and test restores. "
                     "If an account may be compromised, use a trusted device to secure it, revoke sessions, "
                     "contact the provider, and preserve relevant evidence.",
            "practice": "Find your latest backup and verify how you would restore one file.",
            "question": "Why test a backup restore?",
            "answers": ("To verify the backup is usable", "To make the backup public", "It is unnecessary"),
            "correct": 0,
            "explanation": "A backup is useful only if it can be restored.",
        },
        {
            "title": "Privacy and social engineering",
            "learn": "Treat urgent requests, unexpected links, attachments, and requests for codes with caution. "
                     "Verify through a separate trusted channel and share only the personal data needed.",
            "practice": "Choose a known contact method and verify an unexpected request without using its link or number.",
            "question": "How should you verify an unexpected urgent request?",
            "answers": ("Reply using the contact details in the message",
                        "Verify through a separate, known channel", "Send a one-time code to confirm identity"),
            "correct": 1,
            "explanation": "A separate trusted channel avoids relying on details supplied by a suspicious message.",
        },
        {
            "title": "Safe practice and review",
            "learn": "Practice only on systems you own or have explicit permission to use. Prefer purpose-built "
                     "training platforms and isolated virtual machines. Keep snapshots, avoid bridged/public "
                     "targets, and focus on prevention, detection, and remediation.",
            "practice": "Write a short improvement plan for one of your own devices: top risk, safeguard, and how you will verify it.",
            "question": "Where is hands-on security practice appropriate?",
            "answers": ("Any public system", "A system with explicit authorization or an isolated training lab",
                        "A neighbor's Wi-Fi"),
            "correct": 1,
            "explanation": "Practice only with authorization, ideally in an isolated lab.",
        },
    ),
    "uk": (
        {
            "title": "Основи безпеки",
            "learn": "Ключові цілі безпеки — конфіденційність, цілісність і доступність. Принцип найменших привілеїв означає, що людина чи програма отримує лише необхідний доступ.",
            "practice": "Обери важливий обліковий запис або файл і подумай, що станеться, якщо його дані розкриють, змінять або він стане недоступним.",
            "question": "Який принцип обмежує доступ лише необхідним?",
            "answers": ("Багаторівневий захист", "Найменші привілеї", "Доступність"),
            "correct": 1,
            "explanation": "Принцип найменших привілеїв обмежує доступ мінімально необхідним.",
        },
        {
            "title": "Моделювання загроз",
            "learn": "Визнач активи, ймовірні загрози, слабкі місця та можливі наслідки. Зосереджуйся на реалістичних ризиках, а не на спробах захиститися від усього одразу.",
            "practice": "Для одного пристрою назви цінний актив, правдоподібну загрозу та відповідний захист.",
            "question": "Що варто визначити перед вибором захисту?",
            "answers": ("Лише виробника пристрою", "Активи, загрози та ймовірні наслідки", "Програму для встановлення"),
            "correct": 1,
            "explanation": "Захист має відповідати ризику для конкретного активу.",
        },
        {
            "title": "Облікові записи й автентифікація",
            "learn": "Використовуй унікальні паролі в надійному менеджері паролів і ввімкни MFA, бажано ключ доступу або застосунок-автентифікатор. Не передавай одноразові коди та перевіряй способи відновлення.",
            "practice": "Увімкни MFA для важливого облікового запису й безпечно збережи резервні коди.",
            "question": "Навіщо використовувати різний пароль для кожного облікового запису?",
            "answers": ("Витік одного пароля не відкриє інші облікові записи", "Так паролі легше запам'ятати", "MFA стане непотрібною"),
            "correct": 0,
            "explanation": "Унікальні паролі обмежують наслідки витоку облікових даних.",
        },
        {
            "title": "Захист пристроїв та оновлення",
            "learn": "Вчасно встановлюй оновлення безпеки, використовуй блокування екрана й шифрування пристрою, видаляй непотрібні програми та працюй щодня зі звичайного облікового запису.",
            "practice": "Перевір оновлення, блокування екрана та чи ввімкнене шифрування диска.",
            "question": "Який обліковий запис краще використовувати для щоденної роботи?",
            "answers": ("Звичайний користувацький", "Адміністратора постійно", "Спільний для всіх"),
            "correct": 0,
            "explanation": "Звичайний обліковий запис зменшує шкоду від помилок і зламаних програм.",
        },
        {
            "title": "Основи мереж",
            "learn": "Брандмауер контролює мережеві з'єднання. HTTPS захищає дані під час передавання до сайту, але не гарантує, що сам сайт надійний. Уникай невідомих Wi-Fi-мереж і вимикай непотрібні мережеві служби.",
            "practice": "Перевір стан брандмауера та вимкни непотрібну функцію мережевого спільного доступу.",
            "question": "Що переважно захищає HTTPS?",
            "answers": ("Надійність кожної сторінки", "Дані під час передавання між браузером і сайтом", "Пристрій від усіх видів шкідливих програм"),
            "correct": 1,
            "explanation": "HTTPS шифрує з'єднання, але не гарантує намірів сайту.",
        },
        {
            "title": "Журнали та підозріла активність",
            "learn": "Журнали допомагають з'ясувати, що й коли відбулося. Шукай контекст і закономірності: повторні невдалі входи, незнайомі успішні входи та неочікувані зміни. Одна подія сама по собі не доводить злам.",
            "practice": "Переглянь історію входів до одного облікового запису й перевір незнайомі події через офіційний сайт.",
            "question": "Чи доводить одна незвична подія в журналі злам облікового запису?",
            "answers": ("Так, завжди", "Ні; її потрібно перевірити в контексті", "Лише якщо це сталося вночі"),
            "correct": 1,
            "explanation": "Сповіщення — це привід для перевірки, а не готовий висновок.",
        },
        {
            "title": "Резервні копії та реагування",
            "learn": "Зберігай кілька резервних копій, зокрема одну окремо від повсякденного доступу, і перевіряй відновлення. Якщо обліковий запис могли скомпрометувати, захисти його з надійного пристрою, заверши інші сеанси, звернися до провайдера й збережи важливі докази.",
            "practice": "Знайди останню резервну копію та перевір, як відновити з неї один файл.",
            "question": "Навіщо перевіряти відновлення з резервної копії?",
            "answers": ("Щоб переконатися, що копія придатна до використання", "Щоб зробити її публічною", "Це не потрібно"),
            "correct": 0,
            "explanation": "Резервна копія корисна лише тоді, коли з неї можна відновити дані.",
        },
        {
            "title": "Приватність і соціальна інженерія",
            "learn": "Обережно стався до термінових прохань, неочікуваних посилань, вкладень і запитів кодів. Перевіряй запит окремим надійним каналом і передавай лише необхідні персональні дані.",
            "practice": "Обери відомий спосіб зв'язку та перевір неочікуване прохання, не використовуючи його посилання чи номер.",
            "question": "Як перевірити неочікуване термінове прохання?",
            "answers": ("Відповісти за контактами з повідомлення", "Перевірити через окремий відомий канал", "Надіслати одноразовий код"),
            "correct": 1,
            "explanation": "Окремий надійний канал не покладається на контакти з підозрілого повідомлення.",
        },
        {
            "title": "Безпечна практика та підсумок",
            "learn": "Практикуйся лише на власних системах або за явним дозволом. Використовуй навчальні платформи та ізольовані віртуальні машини зі знімками стану. Уникай публічних цілей і зосереджуйся на запобіганні, виявленні та усуненні проблем.",
            "practice": "Склади план покращення для власного пристрою: головний ризик, захист і спосіб перевірки результату.",
            "question": "Де доречно практикуватися з кібербезпеки?",
            "answers": ("На будь-якій публічній системі", "На власній системі з дозволом або в ізольованій лабораторії", "У Wi-Fi сусідів"),
            "correct": 1,
            "explanation": "Практикуйся лише з дозволом, бажано в ізольованій лабораторії.",
        },
    ),
}


def _lessons(language: str | None = None) -> tuple[dict, ...]:
    code = (language or get_lang()).split("-", 1)[0].lower()
    return _LESSONS.get(code, _LESSONS["en"])


def course_outline(language: str | None = None) -> str:
    lessons = _lessons(language)
    if language and language.split("-", 1)[0].lower() == "uk":
        lines = ["Курс із кібербезпеки для початківців — 8 уроків:"]
        command = "Кожен урок: cybersecurity lesson <номер>; тест: cybersecurity quiz <номер> <a/b/c>."
    else:
        lines = ["Cybersecurity foundations — 8 lessons:"]
        command = "Lesson: cybersecurity lesson <number>; quiz: cybersecurity quiz <number> <a/b/c>."
    lines.extend(f"{number}. {lesson['title']}" for number, lesson in enumerate(lessons, 1))
    lines.append(command)
    return "\n".join(lines)


def get_lesson(number: int, language: str | None = None) -> str:
    lessons = _lessons(language)
    if not 1 <= number <= len(lessons):
        return f"Choose a lesson from 1 to {len(lessons)}."
    lesson = lessons[number - 1]
    if language and language.split("-", 1)[0].lower() == "uk":
        return (
            f"Урок {number}: {lesson['title']}\n"
            f"Матеріал: {lesson['learn']}\n"
            f"Практика: {lesson['practice']}\n"
            f"Перевір себе: {lesson['question']}\n"
            + "\n".join(f"{letter}) {answer}" for letter, answer in zip("abc", lesson["answers"]))
            + f"\nВідповідай: cybersecurity quiz {number} <a/b/c>"
        )
    return (
        f"Lesson {number}: {lesson['title']}\n"
        f"Learn: {lesson['learn']}\n"
        f"Practice: {lesson['practice']}\n"
        f"Check yourself: {lesson['question']}\n"
        + "\n".join(f"{letter}) {answer}" for letter, answer in zip("abc", lesson["answers"]))
        + f"\nAnswer with: cybersecurity quiz {number} <a/b/c>"
    )


def check_quiz(number: int, answer: str, language: str | None = None) -> str:
    lessons = _lessons(language)
    if not 1 <= number <= len(lessons):
        return f"Choose a lesson from 1 to {len(lessons)}."
    lesson = lessons[number - 1]
    selected = answer.strip().lower()
    if selected not in {"a", "b", "c"}:
        return "Answer with a, b, or c." if not (
            language and language.split("-", 1)[0].lower() == "uk"
        ) else "Відповідай літерою a, b або c."
    correct = selected == "abc"[lesson["correct"]]
    if language and language.split("-", 1)[0].lower() == "uk":
        result = "Правильно." if correct else "Неправильно."
        return f"{result} {lesson['explanation']}"
    result = "Correct." if correct else "Not quite."
    return f"{result} {lesson['explanation']}"
