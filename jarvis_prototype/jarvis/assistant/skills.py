"""Built-in assistant skills with multilingual command patterns."""
from __future__ import annotations

import ast
import operator
import platform
import re
import secrets
import subprocess
import threading
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

from .. import config
from ..i18n import format_date, t
from .core import Session, skill


# --------------------------------------------------------------------------- #
# Profile / info
# --------------------------------------------------------------------------- #
@skill(r"^(?:who am i|what(?:'s| is) my name|quién soy|qui suis-je|"
       r"wer bin ich|chi sono|quem sou eu|kim jestem|ben kimim|من أنا|хто я)\??$")
def who_am_i(_, s: Session) -> str:
    u = s.user
    return t("who", name=u.name, age=u.age, loc=u.location)


@skill(r"^(?:help|what can you do|ayuda|aide|hilfe|aiuto|ajuda|pomoc|yardım|مساعدة|допомога|що ти вмієш)\??$")
def help_(_, __) -> str:
    return t("help")


@skill(r"^(?:what(?:'s| is) )?the time\b|^what time is it|"
       r"^(?:qué hora es|quelle heure est-il|wie spät ist es|che ore sono|"
       r"que horas são|która godzina|saat kaç|كم الساعة|котра година|скільки часу|який час)")
def tell_time(_, __) -> str:
    return t("time", t=f"{datetime.now():%H:%M}")


@skill(r"^(?:what(?:'s| is) )?(?:the )?(?:date|day)\b|^what day is it|"
       r"^(?:qué fecha es|cuál es la fecha|quelle est la date|welches datum|"
       r"che data è|qual é a data|jaka jest data|bugünün tarihi|ما تاريخ اليوم)|"
       r"^яка (?:сьогодні )?дата|^який (?:сьогодні )?день")
def tell_date(_, __) -> str:
    return t("date", d=format_date(datetime.now()))


@skill(r"^system (?:status|info)$|^how is (?:my|the) (?:system|computer)|"
       r"^estado del sistema$|^état du système$|^systemstatus$|^stato del sistema$|"
       r"^estado do sistema$|^stan systemu$|^sistem durumu$|^حالة النظام$|^стан системи$")
def system_status(_, __) -> str:
    info = t("status", os=f"{platform.system()} {platform.release()}", py=platform.python_version())
    try:
        import psutil
        info += (f", CPU {psutil.cpu_percent(interval=0.3):.0f}%, "
                 f"RAM {psutil.virtual_memory().percent:.0f}%")
    except ImportError:
        pass
    return info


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
       r"oblicz|hesapla|احسب|порахуй|скільки буде|what(?:'s| is)|how much is)\s+(.+)$")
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
# Open things (allowlist only: Jarvis never runs arbitrary commands)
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
def open_target(m: re.Match, _) -> str:
    name = m.group(1).strip().lower()
    if name in SITES:
        webbrowser.open(SITES[name])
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
       r"szukaj|ara|ابحث عن|знайди|пошукай)\s+(.+)$")
def web_search(m: re.Match, _) -> str:
    q = m.group(1).strip()
    webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote_plus(q))
    return t("search", q=q)


@skill(r"^(?:weather|tiempo|météo|wetter|meteo|tempo|pogoda|hava durumu|الطقس|погода)"
       r"(?: in| en| à| in| a| w| için| في| в| у)?\s*(.*)$")
def weather(m: re.Match, s: Session) -> str:
    city = m.group(1).strip() or s.user.location  # default: the user's saved location
    try:
        url = f"https://wttr.in/{urllib.parse.quote(city)}?format=3"
        with urllib.request.urlopen(url, timeout=5) as r:
            return r.read().decode().strip()
    except OSError:
        return t("weather_fail")


# --------------------------------------------------------------------------- #
# Timers
# --------------------------------------------------------------------------- #
def _unit_seconds(word: str) -> int:
    w = word.lower()
    if w.startswith(("sec", "сек")):
        return 1
    if w.startswith(("min", "хв")):
        return 60
    return 3600


@skill(r"^(?:(?:set (?:a )?)?timer(?: for)?|таймер(?: на)?)\s+(\d+)\s*"
       r"(sec\w*|min\w*|hour\w*|сек\w*|хв\w*|год\w*)$")
def set_timer(m: re.Match, s: Session) -> str:
    amount, unit = int(m.group(1)), m.group(2)
    timer = threading.Timer(
        amount * _unit_seconds(unit),
        lambda: s.speaker.say(t("timer_done", a=amount, u=unit)))
    timer.daemon = True
    timer.start()
    s.timers.append(timer)
    return t("timer_set", a=amount, u=unit)


# --------------------------------------------------------------------------- #
# Notes (one file per user, kept out of other users' reach)
# --------------------------------------------------------------------------- #
def _notes_path(s: Session) -> Path:
    return config.DATA_DIR / "notes" / f"{s.user.uid}.txt"


@skill(r"^(?:(?:take a )?note|anota|note|notiz|appunta|anota|"
       r"zanotuj|not et|دوّن|запиши|нотатка)[: ]\s*(.+)$")
def add_note(m: re.Match, s: Session) -> str:
    path = _notes_path(s)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.now():%Y-%m-%d %H:%M} {m.group(1).strip()}\n")
    return t("note_saved")


@skill(r"^(?:(?:read|show) (?:my )?notes|lee notas|lis les notes|"
       r"lies notizen|leggi note|lê notas|pokaż notatki|notları oku|"
       r"اقرأ الملاحظات|покажи нотатки)$")
def read_notes(_, s: Session) -> str:
    path = _notes_path(s)
    if not path.exists():
        return t("no_notes")
    lines = path.read_text(encoding="utf-8").splitlines()[-5:]
    return t("notes_last", x=" | ".join(lines))


@skill(r"^(?:(?:clear|delete) (?:my )?notes|borra notas|efface les notes|"
       r"lösche notizen|cancella note|apaga notas|usuń notatki|"
       r"notları sil|امسح الملاحظات|очисти нотатки)$")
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
    "kg": ("mass", 1.0), "kilogram": ("mass", 1.0), "kilograms": ("mass", 1.0),
    "kilogramo": ("mass", 1.0), "kilogramme": ("mass", 1.0),
    "kilogramm": ("mass", 1.0), "g": ("mass", 0.001), "gram": ("mass", 0.001),
    "grams": ("mass", 0.001), "gramme": ("mass", 0.001), "gramo": ("mass", 0.001),
    "lb": ("mass", 0.45359237), "lbs": ("mass", 0.45359237),
    "pound": ("mass", 0.45359237), "pounds": ("mass", 0.45359237),
    "libra": ("mass", 0.45359237), "libras": ("mass", 0.45359237),
    "oz": ("mass", 0.028349523125), "ounce": ("mass", 0.028349523125),
    "ounces": ("mass", 0.028349523125),
    "c": ("temperature", 1.0), "°c": ("temperature", 1.0), "celsius": ("temperature", 1.0),
    "f": ("temperature", 1.0), "°f": ("temperature", 1.0), "fahrenheit": ("temperature", 1.0),
}


@skill(r"^(?:convert|convierte|convertis|umrechnen|converti|"
       r"converter|przelicz|dönüştür|حوّل|переведи)\s+"
       r"(-?\d+(?:\.\d+)?)\s*([\w°]+)\s+(?:to|into|en|vers|in|a|na|do|в|у)\s+([\w°]+)$")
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
        source_is_c = source in {"c", "°c", "celsius"}
        target_is_c = target in {"c", "°c", "celsius"}
        value = amount if source_is_c == target_is_c else (
            (amount * 9 / 5 + 32) if source_is_c else ((amount - 32) * 5 / 9)
        )
    else:
        value = amount * source_factor / target_factor
    return t("conversion", value=f"{value:.4g}", unit=target)


@skill(r"^(?:random number(?: between)?|number between|número aleatorio(?: entre)?|"
       r"nombre aléatoire entre|zufallszahl zwischen|numero casuale tra|"
       r"número aleatório entre|losowa liczba od|rastgele sayı|"
       r"رقم عشوائي بين|число від)\s+(-?\d+)\s+"
       r"(?:to|and|y|à|und|e|do|i|ile|ve|و|до)\s+(-?\d+)$")
def random_number(m: re.Match, _) -> str:
    lower, upper = int(m.group(1)), int(m.group(2))
    if lower > upper or upper - lower > 1_000_000_000:
        return t("random_range_bad")
    return t("random_number", n=secrets.randbelow(upper - lower + 1) + lower)
