"""Built-in assistant skills with multilingual command patterns."""
from __future__ import annotations

import ast
import operator
import platform
import re
import secrets
import shlex
import shutil
import subprocess
import threading
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

from .. import config
from .. import memory, preferences, rag
from ..cybersecurity_course import check_quiz, course_outline, get_lesson
from ..host_audit import format_security_checks, security_checks
from ..i18n import format_date, get_lang, t
from ..local_security import inspect_ip, os_security_report, ssh_security_report
from ..system_monitor import SystemMonitor, format_bytes, processor_count
from .core import Session, skill


# --------------------------------------------------------------------------- #
# Profile / info
# --------------------------------------------------------------------------- #
@skill(r"^(?:who am i|what(?:'s| is) my name|quién soy|qui suis-je|"
       r"wer bin ich|chi sono|quem sou eu|kim jestem|ben kimim|من أنا|хто я|私は誰|私の名前は何)\??$")
def who_am_i(_, s: Session) -> str:
    u = s.user
    return t("who", name=u.name, age=u.age, loc=u.location)


@skill(r"^(?:help|what can you do|ayuda|aide|hilfe|aiuto|ajuda|pomoc|yardım|مساعدة|допомога|що ти вмієш|ヘルプ|使い方)\??$")
def help_(_, session: Session) -> str:
    language = get_lang()
    if language == "uk":
        title = "Доступні функції:"
        table_header = "| Функція | Що вона робить |"
        commands = [
            ("Калькулятор і конвертер", "Обчислює вирази та переводить одиниці."),
            ("Дата й час", "Показує поточну дату, час і зворотний відлік до дати."),
            ("Таймер, секундомір і фокус", "Запускає таймери та сесії фокусування."),
            ("Нотатки й пам’ять", "Зберігає нотатки та вподобання, які можна переглянути або видалити."),
            ("Стан і характеристики ПК", "Показує локальну інформацію про систему та комп’ютер."),
            ("Кібербезпека", "Відкриває навчальний курс і виконує локальні перевірки лише для читання."),
            ("База знань", "Зберігає текст і шукає в локальних матеріалах."),
        ]
        if not session.offline:
            commands.extend([
                ("Пошук, погода й сайти", "Шукає в інтернеті, показує погоду та відкриває підтримувані сайти."),
                ("ШІ-помічник", "Відповідає на запитання та може шукати інформацію в інтернеті."),
            ])
    else:
        title = "Available functions:"
        table_header = "| Function | What it does |"
        commands = [
            ("Calculator and converter", "Evaluates expressions and converts units."),
            ("Date and time", "Shows the current date, time, and countdown to a date."),
            ("Timer, stopwatch, and focus", "Runs timers and focus sessions."),
            ("Notes and memory", "Saves notes and preferences that you can review or clear."),
            ("System and PC info", "Shows local information about your system and computer."),
            ("Cybersecurity", "Provides a learning course and read-only local checks."),
            ("Knowledge base", "Stores text and searches your local materials."),
        ]
        if not session.offline:
            commands.extend([
                ("Search, weather, and websites", "Searches the web, gets weather, and opens supported sites."),
                ("AI assistant", "Answers questions and can search the web for information."),
            ])
    rows = "\n".join(f"| {name} | {description} |" for name, description in commands)
    return f"{title}\n{table_header}\n| --- | --- |\n{rows}"


@skill(r"^(?:remember(?: that)?|save to memory|覚えて(?:いて)?|記憶して)\s+(.+)$")
def remember_detail(m: re.Match, s: Session) -> str:
    if memory.remember(s.user.uid, m.group(1)):
        return t("memory_saved")
    return t("memory_empty")


@skill(r"^(?:what do you remember(?: about me)?|show memory|read memory|що ти пам'ятаєш|що ти пам’ятаєш|何を覚えている)\??$")
def read_memory(_, s: Session) -> str:
    items = memory.load(s.user.uid)
    return t("memory_list", items="\n".join(f"• {item}" for item in items)) if items else t("memory_empty_list")


@skill(r"^(?:forget (?:everything|all memories)|clear memory|забудь усе|очисти пам'ять|очисти пам’ять|記憶を消去)\.?$")
def clear_memory(_, s: Session) -> str:
    memory.forget_all(s.user.uid)
    return t("memory_cleared")


@skill(r"^(?:knowledge add|add to knowledge)\s+([^:\n]{1,120})\s*:\s*([\s\S]+)$")
def add_knowledge(m: re.Match, s: Session) -> str:
    chunks = rag.add_text(s.user.uid, m.group(1), m.group(2))
    return f"Saved locally in {chunks} knowledge chunk(s)." if chunks else "No knowledge text was provided."


@skill(r"^(?:knowledge search|search knowledge)\s+(.+)$")
def search_knowledge(m: re.Match, s: Session) -> str:
    matches = rag.search(s.user.uid, m.group(1))
    if not matches:
        return "No matching local knowledge found."
    return "\n\n".join(f"[{item['title']}] {item['text']}" for item in matches)


@skill(r"^(?:knowledge list|list knowledge)$")
def list_knowledge(_, s: Session) -> str:
    names = rag.titles(s.user.uid)
    return "Local knowledge: " + ", ".join(names) if names else "Your local knowledge base is empty."


@skill(r"^(?:clear knowledge|forget knowledge)$")
def clear_knowledge(_, s: Session) -> str:
    rag.clear(s.user.uid)
    return "Local knowledge cleared."


@skill(r"^(?:analyze|review|check|проаналізуй|перевір) (?:this )?code\s*[:\n]+([\s\S]+)$|^(?:проаналізуй|перевір) код\s*[:\n]+([\s\S]+)$")
def analyze_code(m: re.Match, s: Session) -> str:
    if s.offline:
        from . import local_inference
        if not local_inference.configured_model():
            return t("code_review_online")
        code = next(group for group in m.groups() if group)
        return local_inference.ask(
            "Review the supplied code without running it. Prioritize concrete correctness, "
            "security, and maintainability issues. Give at most five findings with severity and "
            "line numbers when possible, distinguish confirmed bugs from suggestions, and end "
            "with a concise assessment.\n\nCode:\n" + code,
            s,
        )
    from .ai import ask
    return ask(next(group for group in m.groups() if group), s, task_mode="code_review")


@skill(r"^(?:analyze|analyse|analysis)\s*[:\n]+\s*([\s\S]+)$")
def analyze_text(m: re.Match, s: Session) -> str:
    if s.offline:
        from . import local_inference
        if not local_inference.configured_model():
            return "Text analysis needs an AI model. Switch online or configure a local model."
        return local_inference.ask(
            "Analyze the supplied material. Lead with the conclusion, then summarize key "
            "observations and supporting evidence, separate assumptions from facts, note "
            "important uncertainty, and give concise actionable next steps. Do not invent details.\n\n"
            "Material:\n" + m.group(1),
            s,
        )
    from .ai import ask
    return ask(m.group(1), s, task_mode="analysis")


@skill(r"^(?:daily briefing|morning briefing|daily brief|план на день|ранковий звіт|今日の概要)\??$")
def daily_briefing(_, s: Session) -> str:
    now = datetime.now()
    return t(
        "daily_brief", date=format_date(now), time=f"{now:%H:%M}",
        mode=t("brief_online" if not s.offline else "brief_offline"),
        status=system_status(None, None),
    )


@skill(r"^(?:what(?:'s| is) )?the time\b|^what time is it|"
       r"^(?:qué hora es|quelle heure est-il|wie spät ist es|che ore sono|"
       r"que horas são|która godzina|saat kaç|كم الساعة|котра година|скільки часу|який час|今何時|現在時刻)")
def tell_time(_, __) -> str:
    return t("time", t=f"{datetime.now():%H:%M}")


@skill(r"^(?:what(?:'s| is) )?(?:the )?(?:date|day)\b|^what day is it|"
       r"^(?:qué fecha es|cuál es la fecha|quelle est la date|welches datum|"
       r"che data è|qual é a data|jaka jest data|bugünün tarihi|ما تاريخ اليوم)|"
       r"^яка (?:сьогодні )?дата|^який (?:сьогодні )?день|^今日の日付|^今日は何日")
def tell_date(_, __) -> str:
    return t("date", d=format_date(datetime.now()))


@skill(r"^system (?:status|info)$|^how is (?:my|the) (?:system|computer)|"
       r"^estado del sistema$|^état du système$|^systemstatus$|^stato del sistema$|"
       r"^estado do sistema$|^stan systemu$|^sistem durumu$|^حالة النظام$|^стан системи$|^システム状態$")
def system_status(_, __) -> str:
    info = t("status", os=f"{platform.system()} {platform.release()}", py=platform.python_version())
    try:
        import psutil
        info += (f", CPU {psutil.cpu_percent(interval=0.3):.0f}%, "
                 f"RAM {psutil.virtual_memory().percent:.0f}%")
    except ImportError:
        pass
    return info


def _cpu_model() -> str:
    model = platform.processor().strip()
    if model:
        return model
    if platform.system() == "Linux":
        processor = ""
        try:
            for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
                key, separator, value = line.partition(":")
                if not separator:
                    continue
                key, value = key.strip().lower(), value.strip()
                if key in {"model name", "hardware"} and value:
                    return value
                if key == "processor" and value and not value.isdecimal():
                    processor = value
        except OSError:
            pass
        if processor:
            return processor
    return t("unknown")


@skill(
    r"^(?:pc characteristics|pc specs|computer characteristics|computer specs|"
    r"hardware info|hardware specifications|system specs|my computer specs|gaming pc specs|game system specs|"
    r"характеристики (?:мого )?(?:комп'ютера|комп’ютера|пк)|"
    r"інформація про (?:комп'ютер|комп’ютер|систему)|характеристики для ігор|"
    r"PC仕様|コンピューター仕様|PC情報|ゲーム用PC仕様|ゲーム環境)\??$"
)
def computer_characteristics(_, __) -> str:
    os_name = f"{platform.system()} {platform.release()}"
    if platform.system() == "Linux":
        try:
            os_name = platform.freedesktop_os_release().get("PRETTY_NAME") or os_name
        except (AttributeError, OSError):
            pass
    snapshot = SystemMonitor().sample()
    return t(
        "computer_info",
        os=os_name,
        architecture=platform.machine() or t("unknown"),
        cpu=_cpu_model(),
        gpu=_gpu_model(),
        cores=processor_count(),
        memory=format_bytes(snapshot.memory_total_bytes),
        disk=format_bytes(snapshot.disk_total_bytes),
    )


def _gpu_model() -> str:
    """Read a display adapter name using the optional, fixed lspci query."""
    lspci = shutil.which("lspci")
    if lspci:
        try:
            result = subprocess.run(
                [lspci, "-mm", "-nn"], capture_output=True, text=True,
                timeout=3, check=True,
            )
            detected: list[str] = []
            for line in result.stdout.splitlines():
                if any(kind in line for kind in (
                    "VGA compatible controller", "3D controller", "Display controller",
                )):
                    parts = shlex.split(line)
                    if len(parts) >= 4:
                        label = f"{parts[2]} {parts[3]}"
                        if label not in detected:
                            detected.append(label)
            if detected:
                return "; ".join(detected)
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    if platform.system() == "Linux":
        vendors = {
            "0x10de": "NVIDIA GPU", "0x1002": "AMD GPU",
            "0x8086": "Intel GPU", "0x106b": "Apple GPU",
        }
        detected_vendors: list[str] = []
        for device in Path("/sys/class/drm").glob("card[0-9]/device"):
            try:
                vendor = (device / "vendor").read_text(encoding="ascii").strip().lower()
            except OSError:
                continue
            if vendor in vendors:
                label = f"{vendors[vendor]} (model unavailable)"
                if label not in detected_vendors:
                    detected_vendors.append(label)
        if detected_vendors:
            return "; ".join(detected_vendors)
    return t("unknown")


@skill(r"^(?:(?:cybersecurity|security) course|курс(?: з)? кібербезпеки)$")
def cybersecurity_course_outline(_, __) -> str:
    return course_outline(get_lang())


@skill(r"^(?:(?:cybersecurity|security) lesson\s+(\d+)|урок кібербезпеки\s+(\d+))$")
def cybersecurity_course_lesson(m: re.Match, __) -> str:
    number = int(m.group(1) or m.group(2))
    return get_lesson(number, get_lang())


@skill(r"^(?:(?:cybersecurity|security) quiz\s+(\d+)\s+([abc])|тест кібербезпеки\s+(\d+)\s+([abc]))$")
def cybersecurity_course_quiz(m: re.Match, __) -> str:
    number = int(m.group(1) or m.group(3))
    answer = m.group(2) or m.group(4)
    return check_quiz(number, answer, get_lang())


@skill(r"^(?:os security|system security|system information|інформація про ос|інформація про систему)\??$")
def local_os_information(_, __) -> str:
    return os_security_report()


@skill(r"^(?:ssh security|check ssh|перевір ssh|безпека ssh)\??$")
def local_ssh_security(_, __) -> str:
    return ssh_security_report()


@skill(r"^(?:(?:ip info|inspect ip|ip address|інформація ip|аналіз ip)\s+(.+))$")
def local_ip_information(m: re.Match, __) -> str:
    try:
        return inspect_ip(m.group(1))
    except ValueError as exc:
        return f"Could not inspect IP address: {exc}"


@skill(r"^(?:security check|local security check|check security|перевір безпеку|перевірка безпеки|セキュリティチェック)\??$")
def local_security_check(_, __) -> str:
    return format_security_checks(security_checks())


@skill(
    r"^(?:security checklist|hardening checklist|secure my computer|"
    r"контрольний список безпеки|захисти комп'ютер|セキュリティの基本)\??$"
)
def security_checklist(_, __) -> str:
    return t("security_checklist")


@skill(r"^(?:kali lab|set up (?:a )?kali lab|kali vm guide|лабораторія kali|Kaliラボ)\??$")
def kali_lab_guide(_, __) -> str:
    return t("kali_lab")


# --------------------------------------------------------------------------- #
# Safe calculator: only numbers and + - * / ** % are evaluated, never eval().
# --------------------------------------------------------------------------- #
_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}
_WORDS = (
    ("multiplied by", "*"), ("помножити на", "*"), ("times", "*"),
    ("multiplicado por", "*"), ("multiplié par", "*"), ("geteilt durch", "/"),
    ("diviso per", "/"), ("dividido por", "/"), ("dividido entre", "/"),
    ("podzielić przez", "/"), ("podzielone przez", "/"), ("مضروبًا في", "*"),
    ("مقسوم على", "/"), ("to the power of", "**"), ("elevado a", "**"),
    ("puissance de", "**"), ("do potęgi", "**"), ("elevato alla", "**"),
    ("divided by", "/"), ("поділити на", "/"), ("divisé par", "/"),
    ("vezes", "*"), ("razy", "*"), ("çarpı", "*"), ("bölü", "/"),
    ("üzeri", "**"), ("hoch", "**"), ("mal", "*"), ("per", "*"), ("por", "*"),
    ("fois", "*"), ("plus", "+"), ("плюс", "+"), ("más", "+"),
    ("moins", "-"), ("мінус", "-"), ("menos", "-"), ("minus", "-"),
    ("mniej", "-"), ("più", "+"), ("mais", "+"), ("artı", "+"),
    ("eksi", "-"), ("meno", "-"), ("modulo", "%"), ("زائد", "+"),
    ("ناقص", "-"), ("ضرب", "*"), ("x", "*"),
    ("掛ける", "*"), ("かける", "*"), ("割る", "/"),
    ("足す", "+"), ("たす", "+"), ("引く", "-"), ("ひく", "-"),
)


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("exponent too large")
        return _OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("unsupported expression")


@skill(r"^(?:calculate|compute|calcula|calcule|berechne|calcola|"
       r"oblicz|hesapla|احسب|порахуй|скільки буде|what(?:'s| is)|how much is|計算)\s+(.+)$")
def calculate(m: re.Match, _) -> str | None:
    expr = m.group(1).lower().rstrip("?")
    for word, sym in _WORDS:
        expr = expr.replace(word, sym)
    if not re.fullmatch(r"[\d\s.+\-*/%()]+", expr):
        return None  # not math: let another skill (or the AI) handle it
    try:
        return f"{_eval(ast.parse(expr.strip(), mode='eval')):g}"
    except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return t("calc_fail")


# --------------------------------------------------------------------------- #
# Open things (allowlist only: the assistant never runs arbitrary commands)
# --------------------------------------------------------------------------- #
SITES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "github": "https://github.com", "gmail": "https://mail.google.com",
    "maps": "https://maps.google.com",
}
APPS = {
    "Windows": {"notepad": ["notepad"], "calculator": ["calc"]},
    "Darwin": {"calculator": ["open", "-a", "Calculator"], "notes": ["open", "-a", "Notes"]},
    "Linux": {"calculator": ["gnome-calculator"], "terminal": ["x-terminal-emulator"]},
}


@skill(r"^(?:open|abre|ouvrir|öffne|apri|abre|otwórz|aç|افتح|відкрий)\s+(.+)$")
def open_target(m: re.Match, s: Session) -> str:
    name = m.group(1).strip().lower()
    if name in SITES:
        if s.offline:
            return t("offline_feature")
        if not preferences.open_url(SITES[name]):
            return t("browser_unavailable")
        return t("open_ok", x=name)
    cmd = APPS.get(platform.system(), {}).get(name)
    if not cmd:
        return t("open_unknown", x=name)
    try:
        subprocess.Popen(cmd)
        return t("open_ok", x=name)
    except OSError:
        return t("open_fail", x=name)


@skill(r"^(?:search(?: for)?|google|busca|cherche|suche|cerca|pesquisa|"
       r"szukaj|ara|ابحث عن|знайди|пошукай|検索|探して)\s+(.+)$")
def web_search(m: re.Match, s: Session) -> str:
    if s.offline:
        return t("offline_feature")
    q = m.group(1).strip()
    url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(q)
    if not preferences.open_url(url):
        return t("browser_unavailable")
    return t("search", q=q)


@skill(r"^(?:weather|tiempo|météo|wetter|meteo|tempo|pogoda|hava durumu|الطقس|погода|天気)"
       r"(?: in| en| à| in| a| w| için| في| в| у|は)?\s*(.*)$")
def weather(m: re.Match, s: Session) -> str:
    if s.offline:
        return t("offline_feature")
    city = m.group(1).strip() or s.user.location  # default: the user's saved location
    try:
        url = f"https://wttr.in/{urllib.parse.quote(city)}?format=3"
        with preferences.urlopen(url, timeout=5) as r:
            return r.read().decode().strip()
    except OSError:
        return t("weather_fail")


# --------------------------------------------------------------------------- #
# Timers
# --------------------------------------------------------------------------- #
def _unit_seconds(word: str) -> int:
    w = word.lower()
    if w.startswith(("sec", "сек")) or w == "秒":
        return 1
    if w.startswith(("min", "хв")) or w == "分":
        return 60
    return 3600


@skill(r"^(?:(?:set (?:a )?)?timer(?: for)?|таймер(?: на)?|タイマー)\s+(\d+)\s*"
       r"(sec\w*|min\w*|hour\w*|сек\w*|хв\w*|год\w*|秒|分|時間)$")
def set_timer(m: re.Match, s: Session) -> str:
    amount, unit = int(m.group(1)), m.group(2)
    timer = threading.Timer(
        amount * _unit_seconds(unit),
        lambda: s.notify(t("timer_done", a=amount, u=unit)))
    timer.daemon = True
    timer.start()
    s.timers.append(timer)
    return t("timer_set", a=amount, u=unit)


@skill(r"^(?:start )?(?:focus session|focus mode|помодоро|集中セッション)(?: for (\d+) minutes?|\s*(\d+)\s*分)?\??$")
def focus_session(m: re.Match, s: Session) -> str:
    minutes = min(max(int(m.group(1) or m.group(2) or 25), 1), 180)
    timer = threading.Timer(minutes * 60, lambda: s.notify(t("focus_done", m=minutes)))
    timer.daemon = True
    timer.start()
    s.timers.append(timer)
    return t("focus_started", m=minutes)


# --------------------------------------------------------------------------- #
# Notes (one file per user, kept out of other users' reach)
# --------------------------------------------------------------------------- #
def _notes_path(s: Session) -> Path:
    return config.DATA_DIR / "notes" / f"{s.user.uid}.txt"


@skill(r"^(?:(?:take a )?note|anota|note|notiz|appunta|anota|"
       r"zanotuj|not et|دوّن|запиши|нотатка|メモ)[: ]\s*(.+)$")
def add_note(m: re.Match, s: Session) -> str:
    path = _notes_path(s)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M} {m.group(1).strip()}\n")
    return t("note_saved")


@skill(r"^(?:(?:read|show) (?:my )?notes|lee notas|lis les notes|"
       r"lies notizen|leggi note|lê notas|pokaż notatki|notları oku|"
       r"اقرأ الملاحظات|покажи нотатки|メモを読んで|メモを表示)$")
def read_notes(_, s: Session) -> str:
    path = _notes_path(s)
    if not path.exists():
        return t("no_notes")
    lines = path.read_text(encoding="utf-8").splitlines()[-5:]
    return t("notes_last", x=" | ".join(lines))


@skill(r"^(?:(?:clear|delete) (?:my )?notes|borra notas|efface les notes|"
       r"lösche notizen|cancella note|apaga notas|usuń notatki|"
       r"notları sil|امسح الملاحظات|очисти нотатки|メモを消去)$")
def clear_notes(_, s: Session) -> str:
    _notes_path(s).unlink(missing_ok=True)
    return t("notes_cleared")


_UNIT_FACTORS = {
    "km": ("distance", 1000.0), "kilometer": ("distance", 1000.0),
    "kilometers": ("distance", 1000.0), "kilometro": ("distance", 1000.0),
    "kilometros": ("distance", 1000.0), "kilómetro": ("distance", 1000.0),
    "kilómetros": ("distance", 1000.0), "kilomètre": ("distance", 1000.0),
    "kilomètres": ("distance", 1000.0), "kilometri": ("distance", 1000.0),
    "m": ("distance", 1.0), "meter": ("distance", 1.0), "meters": ("distance", 1.0),
    "metre": ("distance", 1.0), "metro": ("distance", 1.0), "metros": ("distance", 1.0),
    "cm": ("distance", 0.01), "mm": ("distance", 0.001),
    "ft": ("distance", 0.3048), "foot": ("distance", 0.3048),
    "feet": ("distance", 0.3048), "in": ("distance", 0.0254),
    "inch": ("distance", 0.0254), "inches": ("distance", 0.0254),
    "mi": ("distance", 1609.344), "mile": ("distance", 1609.344),
    "miles": ("distance", 1609.344), "milla": ("distance", 1609.344),
    "millas": ("distance", 1609.344), "mille": ("distance", 1609.344),
    "キロメートル": ("distance", 1000.0), "キロ": ("distance", 1000.0),
    "メートル": ("distance", 1.0), "センチメートル": ("distance", 0.01),
    "マイル": ("distance", 1609.344),
    "kg": ("mass", 1.0), "kilogram": ("mass", 1.0), "kilograms": ("mass", 1.0),
    "kilogramo": ("mass", 1.0), "kilogramme": ("mass", 1.0),
    "kilogramm": ("mass", 1.0), "g": ("mass", 0.001), "gram": ("mass", 0.001),
    "キログラム": ("mass", 1.0), "グラム": ("mass", 0.001),
    "grams": ("mass", 0.001), "gramme": ("mass", 0.001), "gramo": ("mass", 0.001),
    "lb": ("mass", 0.45359237), "lbs": ("mass", 0.45359237),
    "pound": ("mass", 0.45359237), "pounds": ("mass", 0.45359237),
    "libra": ("mass", 0.45359237), "libras": ("mass", 0.45359237),
    "oz": ("mass", 0.028349523125), "ounce": ("mass", 0.028349523125),
    "ounces": ("mass", 0.028349523125),
    "c": ("temperature", 1.0), "°c": ("temperature", 1.0), "celsius": ("temperature", 1.0),
    "f": ("temperature", 1.0), "°f": ("temperature", 1.0), "fahrenheit": ("temperature", 1.0),
    "摂氏": ("temperature", 1.0), "華氏": ("temperature", 1.0),
}


@skill(r"^(?:convert|convierte|convertis|umrechnen|converti|"
       r"converter|przelicz|dönüştür|حوّل|переведи|変換)\s+"
       r"(-?\d+(?:\.\d+)?)\s*([\w°]+)\s+(?:to|into|en|vers|in|a|na|do|в|у|から)\s+([\w°]+)$")
def convert_units(m: re.Match, _) -> str:
    amount = float(m.group(1))
    source, target = m.group(2).lower(), m.group(3).lower()
    if (abs(amount) > 1e100 or source not in _UNIT_FACTORS
            or target not in _UNIT_FACTORS):
        return t("conversion_unknown")
    source_kind, source_factor = _UNIT_FACTORS[source]
    target_kind, target_factor = _UNIT_FACTORS[target]
    if source_kind != target_kind:
        return t("conversion_unknown")
    if source_kind == "temperature":
        source_is_c = source in {"c", "°c", "celsius", "摂氏"}
        target_is_c = target in {"c", "°c", "celsius", "摂氏"}
        value = amount if source_is_c == target_is_c else (
            (amount * 9 / 5 + 32) if source_is_c else ((amount - 32) * 5 / 9)
        )
    else:
        value = amount * source_factor / target_factor
    return t("conversion", value=f"{value:.4g}", unit=target)


@skill(r"^(?:random number(?: between)?|number between|número aleatorio(?: entre)?|"
       r"nombre aléatoire entre|zufallszahl zwischen|numero casuale tra|"
       r"número aleatório entre|losowa liczba od|rastgele sayı|"
       r"رقم عشوائي بين|число від|ランダムな数字?)\s+(-?\d+)\s+"
       r"(?:to|and|y|à|und|e|do|i|ile|ve|و|до|から)\s+(-?\d+)$")
def random_number(m: re.Match, _) -> str:
    lower, upper = int(m.group(1)), int(m.group(2))
    if lower > upper or upper - lower > 1_000_000_000:
        return t("random_range_bad")
    return t("random_number", n=secrets.randbelow(upper - lower + 1) + lower)
