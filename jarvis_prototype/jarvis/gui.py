"""Tkinter desktop interface for B.U.T.L.E.R."""
from __future__ import annotations

import logging
import base64
import copy
import math
import os
import platform
import queue
import shutil
import struct
import subprocess
import uuid
import zipfile
import xml.etree.ElementTree as ET
import tkinter as tk
import zlib
from datetime import datetime
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk
from typing import Callable
from urllib.parse import urlsplit

from . import DISPLAY_VERSION, PRODUCT_TITLE, auth, config
from . import memory, preferences, secrets
from .profiles import (
    PROFILE_DESCRIPTIONS,
    WORK_MODES,
    display_work_mode,
    parse_work_mode,
)
from .network_security import MAX_IOCS, analyze_suricata_eve, normalize_ioc
from .assistant import Session, handle
from .assistant.speech import (
    Speaker,
    VoiceRecognitionError,
    VoiceUnavailable,
    available_speech_voices,
    is_voice_cancel,
    listen_voice,
    strip_wake_word,
    speech_output_available,
    voice_input_installed,
)
from .i18n import LANGUAGE_NAMES, SUPPORTED, get_lang, normalize_language, set_lang, t
from .system_monitor import (
    SystemMonitor,
    SystemSnapshot,
    format_bytes,
    format_rate,
    format_temperature,
    format_uptime,
    processor_count,
)

log = logging.getLogger(__name__)
EVENT_POLL_INTERVAL_MS = 200


def _load_brand_images(
    root: tk.Tk,
    foreground: str | None = None,
    accent: str | None = None,
) -> tuple[tk.PhotoImage | None, tk.PhotoImage | None, tk.PhotoImage | None]:
    """Load a palette-tinted app mark and set it as the native window icon."""
    logo_path = Path(__file__).resolve().parents[1] / "assets" / "butler-logo.png"
    try:
        if foreground and accent:
            source_data = base64.b64encode(
                _recolor_logo_png(logo_path.read_bytes(), foreground, accent),
            ).decode("ascii")
            source = tk.PhotoImage(master=root, data=source_data, format="png")
        else:
            source = tk.PhotoImage(master=root, file=str(logo_path))
        mark = source.subsample(4, 4)
        hero = source.subsample(2, 2)
        compact = source.subsample(3, 3)
        root.iconphoto(True, mark)
        return mark, hero, compact
    except (OSError, tk.TclError):
        log.warning("Could not load B.U.T.L.E.R. logo from %s", logo_path)
        return None, None, None


def _recolor_logo_png(data: bytes, foreground: str, accent: str) -> bytes:
    """Recolor the logo's light strokes and blue details without Pillow."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Unexpected logo format")
    offset = 8
    compressed = bytearray()
    width = height = bit_depth = color_type = interlace = None
    while offset < len(data):
        length = struct.unpack_from(">I", data, offset)[0]
        kind = data[offset + 4:offset + 8]
        chunk = data[offset + 8:offset + 8 + length]
        offset += 12 + length
        if kind == b"IHDR":
            width, height, bit_depth, color_type, compression, filtering, interlace = struct.unpack(
                ">IIBBBBB", chunk,
            )
            if bit_depth != 8 or color_type != 6 or compression or filtering or interlace:
                raise ValueError("Logo must be a non-interlaced 8-bit RGBA PNG")
        elif kind == b"IDAT":
            compressed.extend(chunk)
        elif kind == b"IEND":
            break
    if width is None or height is None:
        raise ValueError("Logo PNG is missing its header")

    stride = width * 4
    decoded = zlib.decompress(compressed)
    pixels = bytearray(height * stride)
    previous = bytearray(stride)
    source_offset = 0

    def paeth(left: int, above: int, upper_left: int) -> int:
        estimate = left + above - upper_left
        distances = (abs(estimate - left), abs(estimate - above), abs(estimate - upper_left))
        return (left, above, upper_left)[distances.index(min(distances))]

    for y in range(height):
        filter_type = decoded[source_offset]
        source_offset += 1
        scanline = bytearray(decoded[source_offset:source_offset + stride])
        source_offset += stride
        for i in range(stride):
            left = scanline[i - 4] if i >= 4 else 0
            above = previous[i]
            upper_left = previous[i - 4] if i >= 4 else 0
            if filter_type == 1:
                scanline[i] = (scanline[i] + left) & 255
            elif filter_type == 2:
                scanline[i] = (scanline[i] + above) & 255
            elif filter_type == 3:
                scanline[i] = (scanline[i] + ((left + above) // 2)) & 255
            elif filter_type == 4:
                scanline[i] = (scanline[i] + paeth(left, above, upper_left)) & 255
            elif filter_type != 0:
                raise ValueError("Unsupported PNG filter")
        previous = bytearray(scanline)
        for i in range(0, stride, 4):
            red, green, blue, alpha = scanline[i:i + 4]
            if alpha:
                if blue > red * 1.25 and blue > green * 1.1:
                    color = accent
                    strength = blue / 255
                else:
                    color = foreground
                    strength = max(red, green, blue) / 255
                r, g, b = (int(color[j:j + 2], 16) for j in (1, 3, 5))
                scanline[i:i + 4] = bytes((r, g, b, round(alpha * strength)))
        start = y * stride
        pixels[start:start + stride] = scanline

    def chunk(kind: bytes, body: bytes) -> bytes:
        return (struct.pack(">I", len(body)) + kind + body +
                struct.pack(">I", zlib.crc32(kind + body) & 0xffffffff))

    png_data = bytearray(b"\x89PNG\r\n\x1a\n")
    png_data.extend(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)))
    filtered = b"".join(b"\x00" + pixels[y * stride:(y + 1) * stride] for y in range(height))
    png_data.extend(chunk(b"IDAT", zlib.compress(filtered, level=6)))
    png_data.extend(chunk(b"IEND", b""))
    return bytes(png_data)

QUICK_PROMPTS = {
    "time": {
        "en": "what time is it", "uk": "котра година", "es": "qué hora es",
        "fr": "quelle heure est-il", "de": "wie spät ist es", "it": "che ore sono",
        "pt": "que horas são", "pl": "która godzina", "tr": "saat kaç", "ar": "كم الساعة",
    },
    "profile": {
        "en": "who am i", "uk": "хто я", "es": "quién soy", "fr": "qui suis-je",
        "de": "wer bin ich", "it": "chi sono", "pt": "quem sou eu", "pl": "kim jestem",
        "tr": "ben kimim", "ar": "من أنا",
    },
    "status": {
        "en": "system status", "uk": "стан системи", "es": "estado del sistema",
        "fr": "état du système", "de": "systemstatus", "it": "stato del sistema",
        "pt": "estado do sistema", "pl": "stan systemu", "tr": "sistem durumu",
        "ar": "حالة النظام",
    },
}

UI_TEXT = {
    "tagline": {
        "en": "Your personal assistant, ready when you are.",
        "uk": "Ваш персональний помічник завжди готовий допомогти.",
        "es": "Tu asistente personal, listo para ayudarte.",
        "fr": "Votre assistant personnel, prêt à vous aider.",
        "de": "Dein persönlicher Assistent, jederzeit einsatzbereit.",
        "it": "Il tuo assistente personale, pronto ad aiutarti.",
        "pt": "O seu assistente pessoal, pronto para ajudar.",
        "pl": "Twój osobisty asystent, zawsze gotowy do pomocy.",
        "tr": "Kişisel asistanınız, yardıma hazır.",
        "ar": "مساعدك الشخصي جاهز لمساعدتك.",
    },
    "language": {
        "en": "Assistant language", "uk": "Мова помічника", "es": "Idioma del asistente",
        "fr": "Langue de l’assistant", "de": "Sprache des Assistenten",
        "it": "Lingua dell’assistente", "pt": "Idioma do assistente",
        "pl": "Język asystenta", "tr": "Asistan dili", "ar": "لغة المساعد",
    },
    "sign_in_tab": {
        "en": "Sign in", "uk": "Увійти", "es": "Iniciar sesión", "fr": "Connexion",
        "de": "Anmelden", "it": "Accedi", "pt": "Entrar", "pl": "Zaloguj się",
        "tr": "Giriş yap", "ar": "تسجيل الدخول",
    },
    "create_tab": {
        "en": "Create account", "uk": "Створити акаунт", "es": "Crear cuenta",
        "fr": "Créer un compte", "de": "Konto erstellen", "it": "Crea account",
        "pt": "Criar conta", "pl": "Utwórz konto", "tr": "Hesap oluştur",
        "ar": "إنشاء حساب",
    },
    "restore_tab": {
        "en": "Restore account", "uk": "Відновити акаунт", "es": "Restaurar cuenta",
        "fr": "Récupérer le compte", "de": "Konto wiederherstellen",
        "it": "Recupera account", "pt": "Recuperar conta",
        "pl": "Odzyskaj konto", "tr": "Hesabı kurtar", "ar": "استعادة الحساب",
    },
    "welcome_back": {
        "en": "Welcome back", "uk": "З поверненням", "es": "Te damos la bienvenida",
        "fr": "Ravi de vous revoir", "de": "Willkommen zurück",
        "it": "Bentornato", "pt": "Boas-vindas de volta",
        "pl": "Witaj ponownie", "tr": "Tekrar hoş geldiniz", "ar": "مرحبًا بعودتك",
    },
    "create_heading": {
        "en": "Create your account", "uk": "Створіть свій акаунт",
        "es": "Crea tu cuenta", "fr": "Créez votre compte",
        "de": "Erstelle dein Konto", "it": "Crea il tuo account",
        "pt": "Crie a sua conta", "pl": "Utwórz swoje konto",
        "tr": "Hesabınızı oluşturun", "ar": "أنشئ حسابك",
    },
    "restore_heading": {
        "en": "Restore a deleted account", "uk": "Відновити видалений акаунт",
        "es": "Restaurar una cuenta eliminada", "fr": "Récupérer un compte supprimé",
        "de": "Gelöschtes Konto wiederherstellen", "it": "Recupera un account eliminato",
        "pt": "Recuperar uma conta eliminada", "pl": "Odzyskaj usunięte konto",
        "tr": "Silinen hesabı kurtar", "ar": "استعادة حساب محذوف",
    },
    "restore_hint": {
        "en": "Use the original username and password. Recovery works once.",
        "uk": "Введіть початкові логін і пароль. Відновити акаунт можна лише один раз.",
        "es": "Usa el nombre de usuario y la contraseña originales. Solo se puede recuperar una vez.",
        "fr": "Utilisez le nom d’utilisateur et le mot de passe d’origine. La récupération est unique.",
        "de": "Verwende den ursprünglichen Benutzernamen und das Passwort. Die Wiederherstellung ist einmalig.",
        "it": "Usa il nome utente e la password originali. Il recupero è possibile una sola volta.",
        "pt": "Use o nome de utilizador e a palavra-passe originais. A recuperação só pode ser feita uma vez.",
        "pl": "Użyj oryginalnej nazwy użytkownika i hasła. Konto można odzyskać tylko raz.",
        "tr": "Özgün kullanıcı adı ve parolayı kullanın. Hesap yalnızca bir kez kurtarılabilir.",
        "ar": "استخدم اسم المستخدم وكلمة المرور الأصليين. يمكن استعادة الحساب مرة واحدة فقط.",
    },
    "password_privacy": {
        "en": "Your password stays on this device and is never sent to the AI service.",
        "uk": "Ваш пароль залишається на цьому пристрої й ніколи не надсилається до ШІ.",
        "es": "Tu contraseña permanece en este dispositivo y nunca se envía al servicio de IA.",
        "fr": "Votre mot de passe reste sur cet appareil et n’est jamais envoyé au service d’IA.",
        "de": "Dein Passwort bleibt auf diesem Gerät und wird nie an den KI-Dienst gesendet.",
        "it": "La password resta su questo dispositivo e non viene mai inviata al servizio IA.",
        "pt": "A sua palavra-passe permanece neste dispositivo e nunca é enviada ao serviço de IA.",
        "pl": "Twoje hasło pozostaje na tym urządzeniu i nigdy nie jest wysyłane do usługi AI.",
        "tr": "Parolanız bu cihazda kalır ve yapay zekâ hizmetine gönderilmez.",
        "ar": "تبقى كلمة مرورك على هذا الجهاز ولا تُرسل أبدًا إلى خدمة الذكاء الاصطناعي.",
    },
    "username": {
        "en": "Username", "uk": "Ім’я користувача", "es": "Nombre de usuario",
        "fr": "Nom d’utilisateur", "de": "Benutzername", "it": "Nome utente",
        "pt": "Nome de utilizador", "pl": "Nazwa użytkownika",
        "tr": "Kullanıcı adı", "ar": "اسم المستخدم",
    },
    "confirm_password": {
        "en": "Confirm password", "uk": "Підтвердіть пароль", "es": "Confirmar contraseña",
        "fr": "Confirmer le mot de passe", "de": "Passwort bestätigen",
        "it": "Conferma password", "pt": "Confirmar palavra-passe",
        "pl": "Potwierdź hasło", "tr": "Parolayı doğrulayın", "ar": "تأكيد كلمة المرور",
    },
    "original_username": {
        "en": "Original username", "uk": "Початкове ім’я користувача",
        "es": "Nombre de usuario original", "fr": "Nom d’utilisateur d’origine",
        "de": "Ursprünglicher Benutzername", "it": "Nome utente originale",
        "pt": "Nome de utilizador original", "pl": "Oryginalna nazwa użytkownika",
        "tr": "Özgün kullanıcı adı", "ar": "اسم المستخدم الأصلي",
    },
    "original_password": {
        "en": "Original password", "uk": "Початковий пароль",
        "es": "Contraseña original", "fr": "Mot de passe d’origine",
        "de": "Ursprüngliches Passwort", "it": "Password originale",
        "pt": "Palavra-passe original", "pl": "Oryginalne hasło",
        "tr": "Özgün parola", "ar": "كلمة المرور الأصلية",
    },
    "verify_continue": {
        "en": "Verify and continue", "uk": "Перевірити й продовжити",
        "es": "Verificar y continuar", "fr": "Vérifier et continuer",
        "de": "Überprüfen und fortfahren", "it": "Verifica e continua",
        "pt": "Verificar e continuar", "pl": "Zweryfikuj i kontynuuj",
        "tr": "Doğrula ve devam et", "ar": "تحقق ثم تابع",
    },
    "profile_heading": {
        "en": "Set up your restored profile", "uk": "Налаштуйте відновлений профіль",
        "es": "Configura tu perfil restaurado", "fr": "Configurez votre profil restauré",
        "de": "Richte dein wiederhergestelltes Profil ein",
        "it": "Configura il profilo ripristinato", "pt": "Configure o perfil recuperado",
        "pl": "Skonfiguruj odzyskany profil", "tr": "Kurtarılan profilinizi ayarlayın",
        "ar": "أكمل إعداد ملفك الشخصي المستعاد",
    },
    "restoring_account": {
        "en": "Restoring account: {name}", "uk": "Відновлення акаунта: {name}",
        "es": "Restaurando la cuenta: {name}", "fr": "Récupération du compte : {name}",
        "de": "Konto wird wiederhergestellt: {name}", "it": "Ripristino account: {name}",
        "pt": "A recuperar a conta: {name}", "pl": "Odzyskiwanie konta: {name}",
        "tr": "Kurtarılan hesap: {name}", "ar": "جارٍ استعادة الحساب: {name}",
    },
    "online": {
        "en": "Online · {name}", "uk": "У мережі · {name}", "es": "En línea · {name}",
        "fr": "En ligne · {name}", "de": "Online · {name}", "it": "Online · {name}",
        "pt": "Online · {name}", "pl": "Online · {name}", "tr": "Çevrimiçi · {name}",
        "ar": "متصل · {name}",
    },
    "new_chat": {
        "en": "New chat", "uk": "Новий чат", "es": "Nuevo chat", "fr": "Nouvelle discussion",
        "de": "Neuer Chat", "it": "Nuova chat", "pt": "Nova conversa",
        "pl": "Nowy czat", "tr": "Yeni sohbet", "ar": "محادثة جديدة",
    },
    "logout": {
        "en": "Log out", "uk": "Вийти", "es": "Cerrar sesión", "fr": "Se déconnecter",
        "de": "Abmelden", "it": "Esci", "pt": "Sair", "pl": "Wyloguj się",
        "tr": "Çıkış yap", "ar": "تسجيل الخروج",
    },
    "sidebar_title": {
        "en": "YOUR ASSISTANT", "uk": "ВАШ ПОМІЧНИК", "es": "TU ASISTENTE",
        "fr": "VOTRE ASSISTANT", "de": "DEIN ASSISTENT", "it": "IL TUO ASSISTENTE",
        "pt": "O SEU ASSISTENTE", "pl": "TWÓJ ASYSTENT", "tr": "ASİSTANINIZ",
        "ar": "مساعدك",
    },
    "sidebar_hint": {
        "en": "Ask questions or try a command.", "uk": "Ставте запитання або спробуйте команду.",
        "es": "Haz una pregunta o prueba un comando.", "fr": "Posez une question ou essayez une commande.",
        "de": "Stelle eine Frage oder probiere einen Befehl aus.",
        "it": "Fai una domanda o prova un comando.", "pt": "Faça uma pergunta ou experimente um comando.",
        "pl": "Zadaj pytanie lub wypróbuj polecenie.", "tr": "Bir soru sorun veya komut deneyin.",
        "ar": "اطرح سؤالًا أو جرّب أمرًا.",
    },
    "quick_help": {
        "en": "Help", "uk": "Довідка", "es": "Ayuda", "fr": "Aide",
        "de": "Hilfe", "it": "Aiuto", "pt": "Ajuda", "pl": "Pomoc",
        "tr": "Yardım", "ar": "مساعدة",
    },
    "quick_time": {
        "en": "Current time", "uk": "Поточний час", "es": "Hora actual",
        "fr": "Heure actuelle", "de": "Aktuelle Uhrzeit", "it": "Ora attuale",
        "pt": "Hora atual", "pl": "Aktualna godzina", "tr": "Şu anki saat",
        "ar": "الوقت الحالي",
    },
    "quick_profile": {
        "en": "My profile", "uk": "Мій профіль", "es": "Mi perfil",
        "fr": "Mon profil", "de": "Mein Profil", "it": "Il mio profilo",
        "pt": "O meu perfil", "pl": "Mój profil", "tr": "Profilim",
        "ar": "ملفي الشخصي",
    },
    "quick_status": {
        "en": "System status", "uk": "Стан системи", "es": "Estado del sistema",
        "fr": "État du système", "de": "Systemstatus", "it": "Stato del sistema",
        "pt": "Estado do sistema", "pl": "Stan systemu", "tr": "Sistem durumu",
        "ar": "حالة النظام",
    },
    "privacy_title": {
        "en": "Privacy", "uk": "Конфіденційність", "es": "Privacidad",
        "fr": "Confidentialité", "de": "Datenschutz", "it": "Privacy",
        "pt": "Privacidade", "pl": "Prywatność", "tr": "Gizlilik", "ar": "الخصوصية",
    },
    "privacy_detail": {
        "en": "AI requests may include your name and chat. Your password, location, and IP are not sent.",
        "uk": "Запити до ШІ можуть містити ім’я та чат. Пароль, локація й IP не надсилаються.",
        "es": "Las solicitudes a la IA pueden incluir tu nombre y chat. No se envían tu contraseña, ubicación ni IP.",
        "fr": "Les requêtes à l’IA peuvent inclure votre nom et vos messages, mais pas votre mot de passe, lieu ou IP.",
        "de": "KI-Anfragen können deinen Namen und Chat enthalten, aber weder Passwort noch Standort oder IP.",
        "it": "Le richieste IA possono includere nome e chat, ma non password, posizione o IP.",
        "pt": "Os pedidos à IA podem incluir o seu nome e conversa, mas não a palavra-passe, localização ou IP.",
        "pl": "Zapytania AI mogą zawierać imię i czat, ale nie hasło, lokalizację ani adres IP.",
        "tr": "Yapay zekâ isteklerinde adınız ve sohbetiniz olabilir; parolanız, konumunuz ve IP adresiniz gönderilmez.",
        "ar": "قد تتضمن طلبات الذكاء الاصطناعي اسمك ومحادثتك، ولا تتضمن كلمة مرورك أو موقعك أو عنوان IP.",
    },
    "voice": {
        "en": "Voice", "uk": "Голос", "es": "Voz", "fr": "Voix", "de": "Spracheingabe",
        "it": "Voce", "pt": "Voz", "pl": "Głos", "tr": "Ses", "ar": "الصوت",
    },
    "send": {
        "en": "Send", "uk": "Надіслати", "es": "Enviar", "fr": "Envoyer", "de": "Senden",
        "it": "Invia", "pt": "Enviar", "pl": "Wyślij", "tr": "Gönder", "ar": "إرسال",
    },
    "you": {
        "en": "You", "uk": "Ви", "es": "Tú", "fr": "Vous", "de": "Du",
        "it": "Tu", "pt": "Você", "pl": "Ty", "tr": "Siz", "ar": "أنت",
    },
    "ready": {
        "en": "Ready", "uk": "Готовий", "es": "Listo", "fr": "Prêt", "de": "Bereit",
        "it": "Pronto", "pt": "Pronto", "pl": "Gotowy", "tr": "Hazır", "ar": "جاهز",
    },
    "thinking": {
        "en": "B.U.T.L.E.R. is thinking…", "uk": "B.U.T.L.E.R. обмірковує відповідь…",
        "es": "B.U.T.L.E.R. está pensando…", "fr": "B.U.T.L.E.R. réfléchit…",
        "de": "B.U.T.L.E.R. denkt nach…", "it": "B.U.T.L.E.R. sta pensando…",
        "pt": "O B.U.T.L.E.R. está a pensar…", "pl": "B.U.T.L.E.R. myśli…",
        "tr": "B.U.T.L.E.R. düşünüyor…", "ar": "جارٍ التفكير…",
    },
    "listening": {
        "en": "Listening…", "uk": "Слухаю…", "es": "Escuchando…", "fr": "Écoute…",
        "de": "Ich höre zu…", "it": "In ascolto…", "pt": "A ouvir…",
        "pl": "Słucham…", "tr": "Dinliyorum…", "ar": "جارٍ الاستماع…",
    },
    "no_speech": {
        "en": "No speech detected. Try again.", "uk": "Мовлення не розпізнано. Спробуйте ще раз.",
        "es": "No se detectó voz. Inténtalo de nuevo.", "fr": "Aucune voix détectée. Réessayez.",
        "de": "Keine Sprache erkannt. Versuche es erneut.", "it": "Nessuna voce rilevata. Riprova.",
        "pt": "Não foi detetada fala. Tente novamente.", "pl": "Nie wykryto mowy. Spróbuj ponownie.",
        "tr": "Konuşma algılanmadı. Tekrar deneyin.", "ar": "لم يتم اكتشاف كلام. حاول مرة أخرى.",
    },
    "voice_unavailable": {
        "en": "Voice input unavailable", "uk": "Голосове введення недоступне",
        "es": "Entrada de voz no disponible", "fr": "Saisie vocale indisponible",
        "de": "Spracheingabe nicht verfügbar", "it": "Input vocale non disponibile",
        "pt": "Entrada de voz indisponível", "pl": "Wprowadzanie głosowe niedostępne",
        "tr": "Ses girişi kullanılamıyor", "ar": "الإدخال الصوتي غير متاح",
    },
    "voice_install": {
        "en": "Install SpeechRecognition and PyAudio to enable voice input.",
        "uk": "Щоб увімкнути голосове введення, встановіть SpeechRecognition і PyAudio.",
        "es": "Instala SpeechRecognition y PyAudio para activar la entrada de voz.",
        "fr": "Installez SpeechRecognition et PyAudio pour activer la saisie vocale.",
        "de": "Installiere SpeechRecognition und PyAudio für Spracheingabe.",
        "it": "Installa SpeechRecognition e PyAudio per abilitare l'input vocale.",
        "pt": "Instale SpeechRecognition e PyAudio para ativar a entrada de voz.",
        "pl": "Zainstaluj SpeechRecognition i PyAudio, aby włączyć wprowadzanie głosowe.",
        "tr": "Ses girişini etkinleştirmek için SpeechRecognition ve PyAudio'yu kurun.",
        "ar": "ثبّت SpeechRecognition وPyAudio لتفعيل الإدخال الصوتي.",
    },
    "language_saved": {
        "en": "Assistant and interface language saved.",
        "uk": "Мову помічника та інтерфейсу збережено.",
        "es": "Se guardó el idioma del asistente y de la interfaz.",
        "fr": "La langue de l’assistant et de l’interface a été enregistrée.",
        "de": "Die Sprach- und Oberflächeneinstellung wurde gespeichert.",
        "it": "La lingua dell’assistente e dell’interfaccia è stata salvata.",
        "pt": "O idioma do assistente e da interface foi guardado.",
        "pl": "Zapisano język asystenta i interfejsu.",
        "tr": "Asistan ve arayüz dili kaydedildi.",
        "ar": "تم حفظ لغة المساعد والواجهة.",
    },
    "new_conversation": {
        "en": "New conversation started.", "uk": "Розпочато нову розмову.",
        "es": "Se inició una nueva conversación.", "fr": "Nouvelle conversation démarrée.",
        "de": "Eine neue Unterhaltung wurde gestartet.",
        "it": "È iniziata una nuova conversazione.", "pt": "Foi iniciada uma nova conversa.",
        "pl": "Rozpoczęto nową rozmowę.", "tr": "Yeni bir sohbet başlatıldı.",
        "ar": "بدأت محادثة جديدة.",
    },
    "error_title": {
        "en": "Error", "uk": "Помилка", "es": "Error", "fr": "Erreur",
        "de": "Fehler", "it": "Errore", "pt": "Erro", "pl": "Błąd",
        "tr": "Hata", "ar": "خطأ",
    },
    "warning_title": {
        "en": "Warning", "uk": "Попередження", "es": "Aviso", "fr": "Avertissement",
        "de": "Warnung", "it": "Avviso", "pt": "Aviso", "pl": "Ostrzeżenie",
        "tr": "Uyarı", "ar": "تحذير",
    },
    "success_title": {
        "en": "Success", "uk": "Успіх", "es": "Éxito", "fr": "Réussite",
        "de": "Erfolg", "it": "Operazione riuscita", "pt": "Sucesso",
        "pl": "Sukces", "tr": "Başarılı", "ar": "تم بنجاح",
    },
    "enter_credentials": {
        "en": "Enter your username and password.",
        "uk": "Введіть ім’я користувача та пароль.",
        "es": "Introduce tu nombre de usuario y contraseña.",
        "fr": "Saisissez votre nom d’utilisateur et votre mot de passe.",
        "de": "Gib deinen Benutzernamen und dein Passwort ein.",
        "it": "Inserisci il nome utente e la password.",
        "pt": "Introduza o nome de utilizador e a palavra-passe.",
        "pl": "Wpisz nazwę użytkownika i hasło.",
        "tr": "Kullanıcı adınızı ve parolanızı girin.",
        "ar": "أدخل اسم المستخدم وكلمة المرور.",
    },
    "enter_recovery": {
        "en": "Enter the original username and password.",
        "uk": "Введіть початкові ім’я користувача та пароль.",
        "es": "Introduce el nombre de usuario y la contraseña originales.",
        "fr": "Saisissez le nom d’utilisateur et le mot de passe d’origine.",
        "de": "Gib den ursprünglichen Benutzernamen und das Passwort ein.",
        "it": "Inserisci il nome utente e la password originali.",
        "pt": "Introduza o nome de utilizador e a palavra-passe originais.",
        "pl": "Wpisz oryginalną nazwę użytkownika i hasło.",
        "tr": "Özgün kullanıcı adını ve parolayı girin.",
        "ar": "أدخل اسم المستخدم وكلمة المرور الأصليين.",
    },
    "enter_location": {
        "en": "Enter a location.", "uk": "Введіть локацію.",
        "es": "Introduce una ubicación.", "fr": "Saisissez un lieu.",
        "de": "Gib einen Standort ein.", "it": "Inserisci una località.",
        "pt": "Introduza uma localização.", "pl": "Wpisz lokalizację.",
        "tr": "Bir konum girin.", "ar": "أدخل موقعًا.",
    },
    "last_login_attempt": {
        "en": "Warning: one wrong password will delete this account.",
        "uk": "Увага: ще один неправильний пароль призведе до видалення акаунта.",
        "es": "Aviso: otra contraseña incorrecta eliminará esta cuenta.",
        "fr": "Attention : un autre mot de passe erroné supprimera ce compte.",
        "de": "Warnung: Ein weiteres falsches Passwort löscht dieses Konto.",
        "it": "Attenzione: un'altra password errata eliminerà questo account.",
        "pt": "Aviso: outra palavra-passe incorreta eliminará esta conta.",
        "pl": "Uwaga: jeszcze jedno błędne hasło spowoduje usunięcie konta.",
        "tr": "Uyarı: bir yanlış parola daha bu hesabı silecek.",
        "ar": "تحذير: ستؤدي كلمة مرور خاطئة أخرى إلى حذف هذا الحساب.",
    },
    "last_recovery_attempt": {
        "en": "Warning: one wrong recovery password will permanently disable recovery.",
        "uk": "Увага: ще один неправильний пароль назавжди вимкне відновлення.",
        "es": "Aviso: otra contraseña de recuperación incorrecta inhabilitará la recuperación.",
        "fr": "Attention : un autre mot de passe erroné désactivera définitivement la récupération.",
        "de": "Warnung: Ein weiteres falsches Wiederherstellungspasswort deaktiviert die Wiederherstellung dauerhaft.",
        "it": "Attenzione: un'altra password errata disabiliterà definitivamente il recupero.",
        "pt": "Aviso: outra palavra-passe incorreta desativará permanentemente a recuperação.",
        "pl": "Uwaga: jeszcze jedno błędne hasło na stałe wyłączy odzyskiwanie.",
        "tr": "Uyarı: bir yanlış kurtarma parolası daha kurtarmayı kalıcı olarak devre dışı bırakır.",
        "ar": "تحذير: ستؤدي كلمة مرور استرداد خاطئة أخرى إلى تعطيل الاسترداد نهائيًا.",
    },
    "account_deleted_recoverable": {
        "en": "The account was deleted after three wrong passwords. You can restore it once.",
        "uk": "Акаунт видалено після трьох неправильних паролів. Його можна відновити один раз.",
        "es": "La cuenta se eliminó tras tres contraseñas incorrectas. Puedes restaurarla una vez.",
        "fr": "Le compte a été supprimé après trois erreurs. Vous pouvez le récupérer une fois.",
        "de": "Das Konto wurde nach drei falschen Passwörtern gelöscht. Du kannst es einmal wiederherstellen.",
        "it": "L'account è stato eliminato dopo tre password errate. Puoi recuperarlo una volta.",
        "pt": "A conta foi eliminada após três palavras-passe incorretas. Pode recuperá-la uma vez.",
        "pl": "Konto usunięto po trzech błędnych hasłach. Możesz je odzyskać jeden raz.",
        "tr": "Hesap üç yanlış parola sonrasında silindi. Hesabı bir kez kurtarabilirsiniz.",
        "ar": "حُذف الحساب بعد ثلاث كلمات مرور خاطئة. يمكنك استعادته مرة واحدة.",
    },
    "account_deleted_forever": {
        "en": "This account has been permanently deleted and cannot be restored.",
        "uk": "Цей акаунт видалено назавжди й відновити його неможливо.",
        "es": "Esta cuenta se eliminó permanentemente y no se puede restaurar.",
        "fr": "Ce compte a été supprimé définitivement et ne peut pas être récupéré.",
        "de": "Dieses Konto wurde dauerhaft gelöscht und kann nicht wiederhergestellt werden.",
        "it": "Questo account è stato eliminato definitivamente e non può essere recuperato.",
        "pt": "Esta conta foi eliminada permanentemente e não pode ser recuperada.",
        "pl": "To konto zostało trwale usunięte i nie można go odzyskać.",
        "tr": "Bu hesap kalıcı olarak silindi ve kurtarılamaz.",
        "ar": "حُذف هذا الحساب نهائيًا ولا يمكن استعادته.",
    },
    "attempts_remaining": {
        "en": "Incorrect username or password. {left} attempt(s) remaining.",
        "uk": "Неправильне ім’я користувача або пароль. Залишилося спроб: {left}.",
        "es": "Nombre de usuario o contraseña incorrectos. Intentos restantes: {left}.",
        "fr": "Nom d’utilisateur ou mot de passe incorrect. Tentatives restantes : {left}.",
        "de": "Benutzername oder Passwort falsch. Verbleibende Versuche: {left}.",
        "it": "Nome utente o password errati. Tentativi rimanenti: {left}.",
        "pt": "Nome de utilizador ou palavra-passe incorretos. Tentativas restantes: {left}.",
        "pl": "Nieprawidłowa nazwa użytkownika lub hasło. Pozostałe próby: {left}.",
        "tr": "Kullanıcı adı veya parola yanlış. Kalan deneme: {left}.",
        "ar": "اسم المستخدم أو كلمة المرور غير صحيحة. المحاولات المتبقية: {left}.",
    },
    "recovery_attempts_remaining": {
        "en": "Incorrect username or password. {left} recovery attempt(s) remaining.",
        "uk": "Неправильне ім’я користувача або пароль. Спроб відновлення залишилося: {left}.",
        "es": "Nombre de usuario o contraseña incorrectos. Intentos de recuperación restantes: {left}.",
        "fr": "Nom d’utilisateur ou mot de passe incorrect. Tentatives de récupération restantes : {left}.",
        "de": "Benutzername oder Passwort falsch. Verbleibende Wiederherstellungsversuche: {left}.",
        "it": "Nome utente o password errati. Tentativi di recupero rimanenti: {left}.",
        "pt": "Nome de utilizador ou palavra-passe incorretos. Tentativas de recuperação restantes: {left}.",
        "pl": "Nieprawidłowa nazwa użytkownika lub hasło. Pozostałe próby odzyskiwania: {left}.",
        "tr": "Kullanıcı adı veya parola yanlış. Kalan kurtarma denemesi: {left}.",
        "ar": "اسم المستخدم أو كلمة المرور غير صحيحة. محاولات الاسترداد المتبقية: {left}.",
    },
    "operation_failed": {
        "en": "The operation failed: {error}",
        "uk": "Не вдалося виконати дію: {error}",
        "es": "No se pudo completar la operación: {error}",
        "fr": "L’opération a échoué : {error}",
        "de": "Der Vorgang ist fehlgeschlagen: {error}",
        "it": "Operazione non riuscita: {error}",
        "pt": "A operação falhou: {error}",
        "pl": "Nie udało się wykonać operacji: {error}",
        "tr": "İşlem başarısız oldu: {error}",
        "ar": "فشلت العملية: {error}",
    },
    "name_bad": {
        "en": "Name must contain only letters, spaces, and hyphens.",
        "uk": "Ім’я може містити лише літери, пробіли та дефіси.",
        "es": "El nombre solo puede contener letras, espacios y guiones.",
        "fr": "Le nom ne peut contenir que des lettres, des espaces et des tirets.",
        "de": "Der Name darf nur Buchstaben, Leerzeichen und Bindestriche enthalten.",
        "it": "Il nome può contenere solo lettere, spazi e trattini.",
        "pt": "O nome só pode conter letras, espaços e hífenes.",
        "pl": "Imię może zawierać tylko litery, spacje i łączniki.",
        "tr": "Ad yalnızca harf, boşluk ve kısa çizgi içerebilir.",
        "ar": "يجب أن يحتوي الاسم على حروف ومسافات وواصلات فقط.",
    },
    "exists": {
        "en": "An account with this name already exists.",
        "uk": "Акаунт із таким ім’ям уже існує.",
        "es": "Ya existe una cuenta con este nombre.",
        "fr": "Un compte portant ce nom existe déjà.",
        "de": "Ein Konto mit diesem Namen existiert bereits.",
        "it": "Esiste già un account con questo nome.",
        "pt": "Já existe uma conta com este nome.",
        "pl": "Konto o tej nazwie już istnieje.",
        "tr": "Bu ada sahip bir hesap zaten var.",
        "ar": "يوجد حساب بهذا الاسم بالفعل.",
    },
    "underage": {
        "en": "You must be at least 18 years old to use B.U.T.L.E.R.",
        "uk": "Щоб користуватися B.U.T.L.E.R., вам має бути щонайменше 18 років.",
        "es": "Debes tener al menos 18 años para usar B.U.T.L.E.R.",
        "fr": "Vous devez avoir au moins 18 ans pour utiliser B.U.T.L.E.R.",
        "de": "Du musst mindestens 18 Jahre alt sein, um B.U.T.L.E.R. zu nutzen.",
        "it": "Devi avere almeno 18 anni per usare B.U.T.L.E.R.",
        "pt": "Tem de ter pelo menos 18 anos para utilizar o B.U.T.L.E.R.",
        "pl": "Aby korzystać z B.U.T.L.E.R., musisz mieć co najmniej 18 lat.",
        "tr": "B.U.T.L.E.R.'i kullanmak için en az 18 yaşında olmalısınız.",
        "ar": "يجب ألا يقل عمرك عن 18 عامًا لاستخدام B.U.T.L.E.R.",
    },
    "port_busy": {
        "en": "Port {p} is already in use on this computer.",
        "uk": "Порт {p} уже використовується на цьому комп’ютері.",
        "es": "El puerto {p} ya está en uso en este equipo.",
        "fr": "Le port {p} est déjà utilisé sur cet ordinateur.",
        "de": "Port {p} wird auf diesem Computer bereits verwendet.",
        "it": "La porta {p} è già in uso su questo computer.",
        "pt": "A porta {p} já está a ser utilizada neste computador.",
        "pl": "Port {p} jest już używany na tym komputerze.",
        "tr": "{p} numaralı bağlantı noktası bu bilgisayarda zaten kullanılıyor.",
        "ar": "المنفذ {p} مستخدم بالفعل على هذا الكمبيوتر.",
    },
    "pw_mismatch": {
        "en": "Passwords do not match.",
        "uk": "Паролі не збігаються.",
        "es": "Las contraseñas no coinciden.",
        "fr": "Les mots de passe ne correspondent pas.",
        "de": "Die Passwörter stimmen nicht überein.",
        "it": "Le password non coincidono.",
        "pt": "As palavras-passe não coincidem.",
        "pl": "Hasła nie są zgodne.",
        "tr": "Parolalar eşleşmiyor.",
        "ar": "كلمتا المرور غير متطابقتين.",
    },
    "pw_short": {
        "en": "Password must be at least 8 characters.",
        "uk": "Пароль має містити щонайменше 8 символів.",
        "es": "La contraseña debe tener al menos 8 caracteres.",
        "fr": "Le mot de passe doit comporter au moins 8 caractères.",
        "de": "Das Passwort muss mindestens 8 Zeichen lang sein.",
        "it": "La password deve contenere almeno 8 caratteri.",
        "pt": "A palavra-passe deve ter pelo menos 8 caracteres.",
        "pl": "Hasło musi mieć co najmniej 8 znaków.",
        "tr": "Parola en az 8 karakter uzunluğunda olmalıdır.",
        "ar": "يجب ألا تقل كلمة المرور عن 8 أحرف.",
    },
    "pw_digit": {
        "en": "Password needs at least one digit.",
        "uk": "Пароль має містити щонайменше одну цифру.",
        "es": "La contraseña debe incluir al menos un número.",
        "fr": "Le mot de passe doit contenir au moins un chiffre.",
        "de": "Das Passwort muss mindestens eine Ziffer enthalten.",
        "it": "La password deve contenere almeno una cifra.",
        "pt": "A palavra-passe deve incluir pelo menos um número.",
        "pl": "Hasło musi zawierać co najmniej jedną cyfrę.",
        "tr": "Parola en az bir rakam içermelidir.",
        "ar": "يجب أن تحتوي كلمة المرور على رقم واحد على الأقل.",
    },
    "pw_upper": {
        "en": "Password needs an uppercase letter.",
        "uk": "Пароль має містити велику літеру.",
        "es": "La contraseña debe incluir una letra mayúscula.",
        "fr": "Le mot de passe doit contenir une majuscule.",
        "de": "Das Passwort muss einen Großbuchstaben enthalten.",
        "it": "La password deve contenere una lettera maiuscola.",
        "pt": "A palavra-passe deve incluir uma letra maiúscula.",
        "pl": "Hasło musi zawierać wielką literę.",
        "tr": "Parola en az bir büyük harf içermelidir.",
        "ar": "يجب أن تحتوي كلمة المرور على حرف كبير.",
    },
    "pw_lower": {
        "en": "Password needs a lowercase letter.",
        "uk": "Пароль має містити малу літеру.",
        "es": "La contraseña debe incluir una letra minúscula.",
        "fr": "Le mot de passe doit contenir une minuscule.",
        "de": "Das Passwort muss einen Kleinbuchstaben enthalten.",
        "it": "La password deve contenere una lettera minuscola.",
        "pt": "A palavra-passe deve incluir uma letra minúscula.",
        "pl": "Hasło musi zawierać małą literę.",
        "tr": "Parola en az bir küçük harf içermelidir.",
        "ar": "يجب أن تحتوي كلمة المرور على حرف صغير.",
    },
    "pw_special": {
        "en": "Password needs a special character.",
        "uk": "Пароль має містити спеціальний символ.",
        "es": "La contraseña debe incluir un carácter especial.",
        "fr": "Le mot de passe doit contenir un caractère spécial.",
        "de": "Das Passwort muss ein Sonderzeichen enthalten.",
        "it": "La password deve contenere un carattere speciale.",
        "pt": "A palavra-passe deve incluir um caráter especial.",
        "pl": "Hasło musi zawierać znak specjalny.",
        "tr": "Parola en az bir özel karakter içermelidir.",
        "ar": "يجب أن تحتوي كلمة المرور على رمز خاص.",
    },
    "registered": {
        "en": "Registration complete, {n}! You can now sign in.",
        "uk": "Реєстрацію завершено, {n}! Тепер можна увійти.",
        "es": "Registro completado, ¡{n}! Ya puedes iniciar sesión.",
        "fr": "Inscription terminée, {n} ! Vous pouvez vous connecter.",
        "de": "Registrierung abgeschlossen, {n}! Du kannst dich jetzt anmelden.",
        "it": "Registrazione completata, {n}! Ora puoi accedere.",
        "pt": "Registo concluído, {n}! Já pode iniciar sessão.",
        "pl": "Rejestracja zakończona, {n}! Możesz się teraz zalogować.",
        "tr": "Kayıt tamamlandı, {n}! Artık giriş yapabilirsiniz.",
        "ar": "اكتمل التسجيل، {n}! يمكنك تسجيل الدخول الآن.",
    },
    "account_resurrected": {
        "en": "Account restored, {n}. Welcome back!",
        "uk": "Акаунт відновлено, {n}. З поверненням!",
        "es": "Cuenta restaurada, {n}. ¡Te damos la bienvenida!",
        "fr": "Compte récupéré, {n}. Ravi de vous revoir !",
        "de": "Konto wiederhergestellt, {n}. Willkommen zurück!",
        "it": "Account ripristinato, {n}. Bentornato!",
        "pt": "Conta recuperada, {n}. Boas-vindas de volta!",
        "pl": "Konto odzyskane, {n}. Witaj ponownie!",
        "tr": "Hesap kurtarıldı, {n}. Tekrar hoş geldiniz!",
        "ar": "تمت استعادة الحساب، {n}. مرحبًا بعودتك!",
    },
    "monitor_title": {
        "en": "PC MONITOR", "uk": "МОНІТОРИНГ ПК", "es": "MONITOR DEL PC",
        "fr": "MONITEUR DU PC", "de": "PC-MONITOR", "it": "MONITOR PC",
        "pt": "MONITOR DO PC", "pl": "MONITOR KOMPUTERA",
        "tr": "BİLGİSAYAR İZLEYİCİSİ", "ar": "مراقبة الكمبيوتر",
    },
    "monitor_cpu": {
        "en": "CPU", "uk": "ПРОЦЕСОР", "es": "CPU", "fr": "PROCESSEUR",
        "de": "CPU", "it": "CPU", "pt": "CPU", "pl": "PROCESOR",
        "tr": "İŞLEMCİ", "ar": "المعالج",
    },
    "monitor_memory": {
        "en": "MEMORY", "uk": "ПАМ’ЯТЬ", "es": "MEMORIA", "fr": "MÉMOIRE",
        "de": "ARBEITSSPEICHER", "it": "MEMORIA", "pt": "MEMÓRIA",
        "pl": "PAMIĘĆ", "tr": "BELLEK", "ar": "الذاكرة",
    },
    "monitor_storage": {
        "en": "STORAGE", "uk": "ДИСК", "es": "ALMACENAMIENTO", "fr": "STOCKAGE",
        "de": "SPEICHER", "it": "ARCHIVIAZIONE", "pt": "ARMAZENAMENTO",
        "pl": "DYSK", "tr": "DEPOLAMA", "ar": "التخزين",
    },
    "monitor_network": {
        "en": "NETWORK", "uk": "МЕРЕЖА", "es": "RED", "fr": "RÉSEAU",
        "de": "NETZWERK", "it": "RETE", "pt": "REDE", "pl": "SIEĆ",
        "tr": "AĞ", "ar": "الشبكة",
    },
    "monitor_uptime": {
        "en": "Uptime", "uk": "Час роботи", "es": "Tiempo activo",
        "fr": "Durée de fonctionnement", "de": "Betriebszeit",
        "it": "Tempo di attività", "pt": "Tempo ligado", "pl": "Czas pracy",
        "tr": "Çalışma süresi", "ar": "مدة التشغيل",
    },
    "monitor_cores": {
        "en": "{count} logical cores", "uk": "{count} логічних ядер",
        "es": "{count} núcleos lógicos", "fr": "{count} cœurs logiques",
        "de": "{count} logische Kerne", "it": "{count} core logici",
        "pt": "{count} núcleos lógicos", "pl": "{count} rdzeni logicznych",
        "tr": "{count} mantıksal çekirdek", "ar": "{count} نواة منطقية",
    },
    "monitor_loading": {
        "en": "Collecting first sample…", "uk": "Збираємо перші дані…",
        "es": "Recopilando la primera muestra…", "fr": "Collecte du premier échantillon…",
        "de": "Erste Messung wird erfasst…", "it": "Raccolta del primo campione…",
        "pt": "A recolher a primeira amostra…", "pl": "Zbieranie pierwszej próbki…",
        "tr": "İlk ölçüm alınıyor…", "ar": "جارٍ جمع العينة الأولى…",
    },
    "monitor_unavailable": {
        "en": "Metrics unavailable on this system", "uk": "Метрики недоступні в цій системі",
        "es": "Métricas no disponibles en este sistema", "fr": "Mesures indisponibles sur ce système",
        "de": "Messwerte auf diesem System nicht verfügbar",
        "it": "Metriche non disponibili su questo sistema",
        "pt": "Métricas indisponíveis neste sistema",
        "pl": "Dane niedostępne w tym systemie",
        "tr": "Bu sistemde ölçümler kullanılamıyor",
        "ar": "المقاييس غير متاحة على هذا النظام",
    },
    "monitor_error": {
        "en": "System monitor could not read local metrics.",
        "uk": "Моніторингу системи не вдалося прочитати локальні показники.",
        "es": "El monitor no pudo leer las métricas locales.",
        "fr": "Le moniteur n’a pas pu lire les mesures locales.",
        "de": "Der Systemmonitor konnte lokale Messwerte nicht lesen.",
        "it": "Il monitor di sistema non è riuscito a leggere le metriche locali.",
        "pt": "O monitor do sistema não conseguiu ler as métricas locais.",
        "pl": "Monitor systemu nie mógł odczytać lokalnych danych.",
        "tr": "Sistem izleyicisi yerel ölçümleri okuyamadı.",
        "ar": "تعذرت قراءة المقاييس المحلية بواسطة مراقب النظام.",
    },
    "voice_speak": {
        "en": "Speak replies", "uk": "Озвучувати відповіді", "es": "Leer respuestas",
        "fr": "Lire les réponses", "de": "Antworten vorlesen", "it": "Leggi risposte",
        "pt": "Ler respostas", "pl": "Czytaj odpowiedzi", "tr": "Yanıtları seslendir",
        "ar": "نطق الردود",
    },
    "voice_speak_on": {
        "en": "Speech output on", "uk": "Озвучення увімкнено",
        "es": "Voz activada", "fr": "Voix activée", "de": "Sprachausgabe aktiviert",
        "it": "Voce attivata", "pt": "Voz ativada", "pl": "Czytanie włączone",
        "tr": "Sesli yanıt açık", "ar": "النطق مُفعّل",
    },
    "voice_speak_off": {
        "en": "Speech output off", "uk": "Озвучення вимкнено",
        "es": "Voz desactivada", "fr": "Voix désactivée", "de": "Sprachausgabe deaktiviert",
        "it": "Voce disattivata", "pt": "Voz desativada", "pl": "Czytanie wyłączone",
        "tr": "Sesli yanıt kapalı", "ar": "النطق مُعطّل",
    },
    "voice_output_unavailable": {
        "en": "Speech output unavailable",
        "uk": "Голосове озвучення недоступне",
        "es": "Salida de voz no disponible",
        "fr": "Sortie vocale indisponible",
        "de": "Sprachausgabe nicht verfügbar",
        "it": "Output vocale non disponibile",
        "pt": "Saída de voz indisponível",
        "pl": "Odczytywanie głosowe niedostępne",
        "tr": "Sesli yanıt kullanılamıyor",
        "ar": "الإخراج الصوتي غير متاح",
    },
    "voice_output_install": {
        "en": "Install requirements-voice.txt for Edge TTS playback; pyttsx3 is the local fallback.",
        "uk": "Установіть залежності з requirements-voice.txt для Edge TTS; pyttsx3 працює як локальний резерв.",
        "es": "Instala requirements-voice.txt para Edge TTS; pyttsx3 es el motor local alternativo.",
        "fr": "Installez requirements-voice.txt pour Edge TTS ; pyttsx3 sert de solution locale de secours.",
        "de": "Installiere requirements-voice.txt für Edge TTS; pyttsx3 ist die lokale Ausweichlösung.",
        "it": "Installa requirements-voice.txt per Edge TTS; pyttsx3 è l’alternativa locale.",
        "pt": "Instale requirements-voice.txt para Edge TTS; pyttsx3 é a alternativa local.",
        "pl": "Zainstaluj requirements-voice.txt dla Edge TTS; pyttsx3 jest lokalnym rozwiązaniem zapasowym.",
        "tr": "Edge TTS için requirements-voice.txt dosyasını kurun; pyttsx3 yerel yedek seçenektir.",
        "ar": "ثبّت requirements-voice.txt لاستخدام Edge TTS؛ ويعمل pyttsx3 كخيار محلي احتياطي.",
    },
    "voice_output_failed": {
        "en": "Speech output failed. Check the network, Edge TTS, and audio device.",
        "uk": "Не вдалося озвучити відповідь. Перевірте мережу, Edge TTS та аудіопристрій.",
        "es": "Falló la salida de voz. Comprueba el motor de voz y el dispositivo de audio.",
        "fr": "La synthèse vocale a échoué. Vérifiez le moteur vocal et le périphérique audio.",
        "de": "Sprachausgabe fehlgeschlagen. Prüfe Sprach-Engine und Audiogerät.",
        "it": "Sintesi vocale non riuscita. Controlla il motore vocale e il dispositivo audio.",
        "pt": "A saída de voz falhou. Verifique o motor de voz e o dispositivo de áudio.",
        "pl": "Odczytywanie nie powiodło się. Sprawdź syntezator mowy i urządzenie audio.",
        "tr": "Sesli yanıt başarısız oldu. Konuşma motorunu ve ses aygıtını kontrol edin.",
        "ar": "تعذر إخراج الصوت. تحقق من محرك تحويل النص إلى كلام وجهاز الصوت.",
    },
    "voice_network_error": {
        "en": "Online speech recognition is unavailable. Check your internet connection.",
        "uk": "Онлайн-розпізнавання мовлення недоступне. Перевірте підключення до інтернету.",
        "es": "El reconocimiento de voz en línea no está disponible. Comprueba tu conexión.",
        "fr": "La reconnaissance vocale en ligne est indisponible. Vérifiez votre connexion.",
        "de": "Die Online-Spracherkennung ist nicht verfügbar. Prüfe deine Internetverbindung.",
        "it": "Il riconoscimento vocale online non è disponibile. Controlla la connessione.",
        "pt": "O reconhecimento de voz online está indisponível. Verifique a ligação.",
        "pl": "Rozpoznawanie mowy online jest niedostępne. Sprawdź połączenie.",
        "tr": "Çevrimiçi konuşma tanıma kullanılamıyor. İnternet bağlantınızı kontrol edin.",
        "ar": "التعرف على الكلام عبر الإنترنت غير متاح. تحقق من اتصالك بالإنترنت.",
    },
    "voice_device_error": {
        "en": "Microphone unavailable. Check that it is connected and allowed.",
        "uk": "Мікрофон недоступний. Перевірте підключення та дозвіл на доступ.",
        "es": "Micrófono no disponible. Comprueba que esté conectado y autorizado.",
        "fr": "Microphone indisponible. Vérifiez sa connexion et son autorisation.",
        "de": "Mikrofon nicht verfügbar. Prüfe Verbindung und Zugriffsberechtigung.",
        "it": "Microfono non disponibile. Controlla il collegamento e i permessi.",
        "pt": "Microfone indisponível. Verifique a ligação e as permissões.",
        "pl": "Mikrofon niedostępny. Sprawdź połączenie i uprawnienia.",
        "tr": "Mikrofon kullanılamıyor. Bağlantıyı ve erişim iznini kontrol edin.",
        "ar": "الميكروفون غير متاح. تحقق من توصيله والسماح بالوصول إليه.",
    },
}

LOCAL_UI_TEXT = {
    "assistant_title": {"en": "Your assistant, ready to help", "uk": "Ваш помічник готовий допомогти", "es": "Tu asistente está listo para ayudar", "fr": "Votre assistant est prêt à vous aider", "de": "Dein Assistent hilft dir gern", "it": "Il tuo assistente è pronto ad aiutarti", "pt": "O seu assistente está pronto para ajudar", "pl": "Twój asystent jest gotowy do pomocy", "tr": "Asistanınız yardıma hazır", "ar": "مساعدك جاهز للمساعدة"},
    "voice": {"en": "Voice", "uk": "Голос", "es": "Voz", "fr": "Voix", "de": "Spracheingabe", "it": "Voce", "pt": "Voz", "pl": "Głos", "tr": "Ses", "ar": "الصوت", "ja": "音声"},
    "listening": {"en": "Listening…", "uk": "Слухаю…", "es": "Escuchando…", "fr": "Écoute…", "de": "Ich höre zu…", "it": "In ascolto…", "pt": "A ouvir…", "pl": "Słucham…", "tr": "Dinliyorum…", "ar": "جارٍ الاستماع…", "ja": "聞き取り中…"},
    "no_speech": {"en": "No speech detected. Try again.", "uk": "Мовлення не розпізнано. Спробуйте ще раз.", "es": "No se detectó voz. Inténtalo de nuevo.", "fr": "Aucune voix détectée. Réessayez.", "de": "Keine Sprache erkannt. Versuche es erneut.", "it": "Nessuna voce rilevata. Riprova.", "pt": "Não foi detetada fala. Tente novamente.", "pl": "Nie wykryto mowy. Spróbuj ponownie.", "tr": "Konuşma algılanmadı. Tekrar deneyin.", "ar": "لم يتم اكتشاف كلام. حاول مرة أخرى.", "ja": "音声を検出できませんでした。もう一度お試しください。"},
    "cancelled": {"en": "Cancelled.", "uk": "Скасовано.", "es": "Cancelado.", "fr": "Annulé.", "de": "Abgebrochen.", "it": "Annullato.", "pt": "Cancelado.", "pl": "Anulowano.", "tr": "İptal edildi.", "ar": "تم الإلغاء.", "ja": "キャンセルしました。"},
    "launch_title": {"en": "QUICK START", "uk": "ШВИДКИЙ СТАРТ", "es": "INICIO RÁPIDO", "fr": "DÉMARRAGE RAPIDE", "de": "SCHNELLSTART", "it": "PARTENZA RAPIDA", "pt": "INÍCIO RÁPIDO", "pl": "SZYBKI START", "tr": "HIZLI BAŞLANGIÇ", "ar": "بداية سريعة"},
    "launch_security": {"en": "Run host check", "uk": "Перевірити пристрій", "es": "Revisar el equipo", "fr": "Vérifier l’appareil", "de": "Gerät prüfen", "it": "Controlla dispositivo", "pt": "Verificar dispositivo", "pl": "Sprawdź urządzenie", "tr": "Cihazı denetle", "ar": "افحص الجهاز"},
    "launch_review": {"en": "Review code", "uk": "Перевірити код", "es": "Revisar código", "fr": "Analyser le code", "de": "Code prüfen", "it": "Analizza il codice", "pt": "Rever código", "pl": "Sprawdź kod", "tr": "Kodu incele", "ar": "راجع الشيفرة"},
    "launch_brief": {"en": "Daily briefing", "uk": "План на день", "es": "Resumen diario", "fr": "Point du jour", "de": "Tagesüberblick", "it": "Riepilogo del giorno", "pt": "Resumo diário", "pl": "Plan dnia", "tr": "Günlük özet", "ar": "موجز اليوم"},
    "launch_focus": {"en": "Focus session", "uk": "Сесія фокусу", "es": "Sesión de enfoque", "fr": "Session focus", "de": "Fokussitzung", "it": "Sessione focus", "pt": "Sessão de foco", "pl": "Sesja skupienia", "tr": "Odak oturumu", "ar": "جلسة تركيز"},
    "launch_ocr": {"en": "Read an image", "uk": "Розпізнати зображення", "es": "Leer una imagen", "fr": "Lire une image", "de": "Bild auslesen", "it": "Leggi un’immagine", "pt": "Ler uma imagem", "pl": "Odczytaj obraz", "tr": "Görseli oku", "ar": "اقرأ صورة"},
    "launch_file": {"en": "Open a file safely", "uk": "Безпечно відкрити файл", "es": "Abrir archivo de forma segura", "fr": "Ouvrir un fichier en sécurité", "de": "Datei sicher öffnen", "it": "Apri file in modo sicuro", "pt": "Abrir ficheiro com segurança", "pl": "Bezpiecznie otwórz plik", "tr": "Dosyayı güvenle aç", "ar": "فتح ملف بأمان"},
    "work_profile": {"en": "ACTIVE PROFILE", "uk": "АКТИВНИЙ ПРОФІЛЬ", "es": "PERFIL ACTIVO", "fr": "PROFIL ACTIF", "de": "AKTIVES PROFIL", "it": "PROFILO ATTIVO", "pt": "PERFIL ATIVO", "pl": "AKTYWNY PROFIL", "tr": "ETKİN PROFİL", "ar": "الملف النشط"},
    "profile_changed": {"en": "I’m ready to help in {mode} mode. What should we tackle first?", "uk": "Готовий допомагати в режимі «{mode}». З чого почнемо?", "es": "Listo para ayudarte en modo {mode}. ¿Por dónde empezamos?", "fr": "Prêt à vous aider en mode {mode}. Par quoi commence-t-on ?", "de": "Ich helfe dir jetzt im Modus {mode}. Womit sollen wir anfangen?", "it": "Pronto ad aiutarti in modalità {mode}. Da dove iniziamo?", "pt": "Pronto para ajudar no modo {mode}. Por onde começamos?", "pl": "Mogę pomóc w trybie {mode}. Od czego zaczynamy?", "tr": "{mode} modunda yardıma hazırım. Nereden başlayalım?", "ar": "أنا مستعد للمساعدة في وضع {mode}. بماذا نبدأ؟"},
    "settings": {"en": "Settings", "uk": "Налаштування", "es": "Ajustes", "fr": "Paramètres", "de": "Einstellungen", "it": "Impostazioni", "pt": "Definições", "pl": "Ustawienia", "tr": "Ayarlar", "ar": "الإعدادات"},
    "ai_key_title": {"en": "Set up AI access", "uk": "Налаштувати доступ до ШІ", "ja": "AI接続を設定"},
    "ai_key_setup": {"en": "Configure AI API key", "uk": "Налаштувати ключ API для ШІ", "ja": "AI APIキーを設定"},
    "ai_key_explain": {"en": "Paste an Anthropic API key to enable Ask AI. It is saved on this computer in a private file. When you ask AI, your prompt is sent to Anthropic and API charges may apply. You can remove the saved key in Settings.", "uk": "Вставте ключ API Anthropic, щоб увімкнути запитання до ШІ. Ключ буде збережено на цьому комп’ютері в приватному файлі. Запитання надсилатимуться до Anthropic; можливі витрати за API. Видалити ключ можна в налаштуваннях.", "ja": "Anthropic APIキーを入力するとAIを利用できます。キーはこの端末のユーザー専用ファイルに保存されます。AIへの質問はAnthropicに送信され、API料金が発生する場合があります。保存したキーは設定から削除できます。"},
    "ai_key_env_note": {"en": "ANTHROPIC_API_KEY is set in your environment and takes priority over the saved key.", "uk": "У середовищі задано ANTHROPIC_API_KEY. Він має пріоритет над збереженим ключем.", "ja": "環境変数ANTHROPIC_API_KEYが設定されており、保存キーより優先されます。"},
    "ai_key_status_saved": {"en": "An API key is configured.", "uk": "Ключ API налаштовано.", "ja": "APIキーは設定済みです。"},
    "ai_key_status_missing": {"en": "No API key configured yet. Local tools still work without one.", "uk": "Ключ API ще не налаштовано. Локальні інструменти працюють і без нього.", "ja": "APIキーは未設定です。キーがなくてもローカル機能は利用できます。"},
    "ai_key_save": {"en": "Save key", "uk": "Зберегти ключ", "ja": "キーを保存"},
    "ai_key_remove": {"en": "Remove saved key", "uk": "Видалити збережений ключ", "ja": "保存キーを削除"},
    "ai_key_skip": {"en": "Skip for now", "uk": "Поки пропустити", "ja": "今はスキップ"},
    "ai_key_open_account": {"en": "Get an API key", "uk": "Отримати ключ API", "ja": "APIキーを取得"},
    "tools": {"en": "LOCAL TOOLS", "uk": "ЛОКАЛЬНІ ІНСТРУМЕНТИ", "es": "HERRAMIENTAS LOCALES", "fr": "OUTILS LOCAUX", "de": "LOKALE WERKZEUGE", "it": "STRUMENTI LOCALI", "pt": "FERRAMENTAS LOCAIS", "pl": "NARZĘDZIA LOKALNE", "tr": "YEREL ARAÇLAR", "ar": "أدوات محلية", "ja": "ローカル機能"},
    "online_tools": {"en": "ONLINE TOOLS", "uk": "ОНЛАЙН-ІНСТРУМЕНТИ", "ja": "オンライン機能"},
    "online_tools_hint": {"en": "Internet access is used only while Online mode is enabled.", "uk": "Інтернет використовується лише в онлайн-режимі.", "ja": "オンラインモード中のみインターネットを使用します。"},
    "online_tools_locked": {"en": "Enable Online mode to use these features.", "uk": "Увімкніть онлайн-режим, щоб користуватися цими функціями.", "ja": "これらの機能を使うにはオンラインモードを有効にしてください。"},
    "web_search": {"en": "Search the web", "uk": "Пошук в інтернеті", "ja": "ウェブ検索"},
    "online_weather": {"en": "Weather by city", "uk": "Погода за містом", "ja": "都市の天気"},
    "online_ai": {"en": "Ask online AI", "uk": "Запитати онлайн-ШІ", "ja": "オンラインAIに質問"},
    "ai_question": {"en": "Question for AI", "uk": "Запитання для ШІ", "ja": "AIへの質問"},
    "search_query": {"en": "Search query", "uk": "Пошуковий запит", "ja": "検索キーワード"},
    "city_label": {"en": "City", "uk": "Місто", "ja": "都市"},
    "computer_info": {"en": "COMPUTER INFORMATION", "uk": "ІНФОРМАЦІЯ ПРО КОМП’ЮТЕР", "es": "INFORMACIÓN DEL EQUIPO", "fr": "INFORMATIONS SUR L’ORDINATEUR", "de": "COMPUTERINFORMATIONEN", "it": "INFORMAZIONI SUL COMPUTER", "pt": "INFORMAÇÕES DO COMPUTADOR", "pl": "INFORMACJE O KOMPUTERZE", "tr": "BİLGİSAYAR BİLGİLERİ", "ar": "معلومات الكمبيوتر"},
    "workbench_title": {"en": "SECURITY WORKBENCH", "uk": "РОБОЧА СТАНЦІЯ БЕЗПЕКИ", "es": "PANEL DE SEGURIDAD", "fr": "POSTE DE CYBERSÉCURITÉ", "de": "SICHERHEITS-WERKBANK", "it": "POSTAZIONE SICUREZZA", "pt": "BANCADA DE SEGURANÇA", "pl": "STANOWISKO BEZPIECZEŃSTWA", "tr": "GÜVENLİK ÇALIŞMA ALANI", "ar": "منصة الأمن السيبراني"},
    "workbench_detail": {"en": "LOCAL DEVICE  ·  READ-ONLY CHECKS  ·  NO NETWORK SCANS", "uk": "ЛОКАЛЬНИЙ ПРИСТРІЙ  ·  ПЕРЕВІРКИ БЕЗ ЗМІН  ·  БЕЗ СКАНУВАННЯ МЕРЕЖІ", "es": "DISPOSITIVO LOCAL  ·  COMPROBACIONES DE SOLO LECTURA  ·  SIN ESCANEOS DE RED", "fr": "APPAREIL LOCAL  ·  CONTRÔLES EN LECTURE SEULE  ·  AUCUN SCAN RÉSEAU", "de": "LOKALES GERÄT  ·  NUR LESEZUGRIFF  ·  KEINE NETZWERKSCANS", "it": "DISPOSITIVO LOCALE  ·  CONTROLLI IN SOLA LETTURA  ·  NESSUNA SCANSIONE DI RETE", "pt": "DISPOSITIVO LOCAL  ·  VERIFICAÇÕES SÓ DE LEITURA  ·  SEM VARREDURAS DE REDE", "pl": "URZĄDZENIE LOKALNE  ·  KONTROLE TYLKO DO ODCZYTU  ·  BEZ SKANOWANIA SIECI", "tr": "YEREL CİHAZ  ·  SALT OKUNUR DENETİMLER  ·  AĞ TARAMASI YOK", "ar": "جهاز محلي  ·  فحوصات للقراءة فقط  ·  لا يوجد فحص للشبكة"},
    "offline_badge": {"en": "●  OFFLINE · PRIVATE", "uk": "●  ОФЛАЙН · ПРИВАТНО", "es": "●  SIN CONEXIÓN · PRIVADO", "fr": "●  HORS LIGNE · PRIVÉ", "de": "●  OFFLINE · PRIVAT", "it": "●  OFFLINE · PRIVATO", "pt": "●  OFFLINE · PRIVADO", "pl": "●  OFFLINE · PRYWATNIE", "tr": "●  ÇEVRİMDIŞI · GİZLİ", "ar": "●  دون اتصال · خاص"},
    "online_badge": {"en": "●  ONLINE · AI & WEB", "uk": "●  ОНЛАЙН · ШІ ТА ВЕБ", "es": "●  EN LÍNEA · IA Y WEB", "fr": "●  EN LIGNE · IA ET WEB", "de": "●  ONLINE · KI & WEB", "it": "●  ONLINE · IA E WEB", "pt": "●  ONLINE · IA E WEB", "pl": "●  ONLINE · AI I WWW", "tr": "●  ÇEVRİMİÇİ · YZ VE WEB", "ar": "●  متصل · الذكاء الاصطناعي والويب"},
    "switch_online": {"en": "Switch to online", "uk": "Увімкнути онлайн", "es": "Activar conexión", "fr": "Passer en ligne", "de": "Online aktivieren", "it": "Passa online", "pt": "Ativar online", "pl": "Włącz tryb online", "tr": "Çevrimiçine geç", "ar": "التبديل إلى الاتصال"},
    "switch_offline": {"en": "Switch to offline", "uk": "Увімкнути офлайн", "es": "Activar modo sin conexión", "fr": "Passer hors ligne", "de": "Offline aktivieren", "it": "Passa offline", "pt": "Ativar offline", "pl": "Włącz tryb offline", "tr": "Çevrimdışına geç", "ar": "التبديل إلى عدم الاتصال"},
    "privacy": {"en": "Privacy", "uk": "Конфіденційність", "es": "Privacidad", "fr": "Confidentialité", "de": "Datenschutz", "it": "Privacy", "pt": "Privacidade", "pl": "Prywatność", "tr": "Gizlilik", "ar": "الخصوصية"},
    "offline_privacy": {"en": "Offline mode: no cloud AI or internet commands. System checks stay on this computer.", "uk": "Офлайн-режим: без хмарного ШІ та інтернет-команд. Перевірки системи виконуються на цьому комп’ютері.", "es": "Modo sin conexión: sin IA en la nube ni comandos de Internet. Las comprobaciones son locales.", "fr": "Hors ligne : pas d’IA cloud ni de commandes Internet. Les vérifications restent locales.", "de": "Offline: keine Cloud-KI oder Internetbefehle. Systemprüfungen bleiben lokal.", "it": "Offline: niente IA cloud o comandi Internet. I controlli restano locali.", "pt": "Offline: sem IA na nuvem ou comandos da Internet. As verificações são locais.", "pl": "Offline: bez AI w chmurze i poleceń internetowych. Kontrole są lokalne.", "tr": "Çevrimdışı: bulut yapay zekâsı ve internet komutları kapalı. Sistem denetimleri yereldir.", "ar": "دون اتصال: لا ذكاء اصطناعي سحابي ولا أوامر إنترنت. فحوص النظام محلية."},
    "online_privacy": {"en": "Online mode sends AI questions to Anthropic. API charges may apply. Review cited sources.", "uk": "Онлайн-режим надсилає запити до ШІ в Anthropic. Можлива оплата API. Перевіряйте джерела.", "es": "El modo en línea envía preguntas a Anthropic. Puede haber cargos de API. Revisa las fuentes.", "fr": "Le mode en ligne envoie les questions à Anthropic. Des frais API peuvent s’appliquer. Vérifiez les sources.", "de": "Online werden KI-Fragen an Anthropic gesendet. API-Kosten können anfallen. Quellen prüfen.", "it": "La modalità online invia le domande ad Anthropic. Potrebbero esserci costi API. Verifica le fonti.", "pt": "O modo online envia perguntas à Anthropic. Podem aplicar-se custos de API. Verifique as fontes.", "pl": "Tryb online wysyła pytania do Anthropic. Mogą obowiązywać opłaty API. Sprawdzaj źródła.", "tr": "Çevrimiçi mod soruları Anthropic'e gönderir. API ücreti olabilir. Kaynakları inceleyin.", "ar": "يرسل الوضع المتصل الأسئلة إلى Anthropic. قد تُفرض رسوم API. تحقق من المصادر."},
    "help_hint": {"en": "Type help for commands. Ctrl+L focuses chat; Ctrl+Enter sends.", "uk": "Введіть help, щоб переглянути команди. Ctrl+L — поле чату; Ctrl+Enter — надіслати.", "es": "Escribe help para ver comandos. Ctrl+L enfoca el chat; Ctrl+Enter envía.", "fr": "Saisissez help pour les commandes. Ctrl+L place le curseur dans le chat ; Ctrl+Entrée envoie.", "de": "Gib help für Befehle ein. Strg+L fokussiert den Chat; Strg+Eingabe sendet.", "it": "Scrivi help per i comandi. Ctrl+L mette a fuoco la chat; Ctrl+Invio invia.", "pt": "Escreva help para ver comandos. Ctrl+L foca o chat; Ctrl+Enter envia.", "pl": "Wpisz help, aby zobaczyć polecenia. Ctrl+L przechodzi do czatu; Ctrl+Enter wysyła.", "tr": "Komutlar için help yazın. Ctrl+L sohbete odaklanır; Ctrl+Enter gönderir.", "ar": "اكتب help للأوامر. Ctrl+L للانتقال إلى الدردشة وCtrl+Enter للإرسال."},
    "send": {"en": "Send", "uk": "Надіслати", "es": "Enviar", "fr": "Envoyer", "de": "Senden", "it": "Invia", "pt": "Enviar", "pl": "Wyślij", "tr": "Gönder", "ar": "إرسال"},
    "you_label": {"en": "You", "uk": "Ви", "es": "Tú", "fr": "Vous", "de": "Du", "it": "Tu", "pt": "Você", "pl": "Ty", "tr": "Siz", "ar": "أنت"},
    "composer_hint": {"en": "What would you like help with?", "uk": "З чим допомогти?", "es": "¿En qué puedo ayudarte?", "fr": "Comment puis-je vous aider ?", "de": "Wobei kann ich dir helfen?", "it": "In cosa posso aiutarti?", "pt": "Em que posso ajudar?", "pl": "W czym mogę pomóc?", "tr": "Nasıl yardımcı olabilirim?", "ar": "بماذا يمكنني مساعدتك؟"},
    "export_ocr": {"en": "Export OCR text", "uk": "Експортувати OCR-текст", "es": "Exportar texto OCR", "fr": "Exporter le texte OCR", "de": "OCR-Text exportieren", "it": "Esporta testo OCR", "pt": "Exportar texto OCR", "pl": "Eksportuj tekst OCR", "tr": "OCR metnini dışa aktar", "ar": "تصدير نص OCR"},
    "save_ai_reply": {"en": "Save AI reply", "uk": "Зберегти відповідь ШІ", "es": "Guardar respuesta de IA", "fr": "Enregistrer la réponse IA", "de": "KI-Antwort speichern", "it": "Salva risposta IA", "pt": "Guardar resposta da IA", "pl": "Zapisz odpowiedź AI", "tr": "Yapay zekâ yanıtını kaydet", "ar": "حفظ رد الذكاء الاصطناعي"},
    "save_reply_hint": {"en": "Edit the reply to keep the useful part. Memories are limited to 400 characters.", "uk": "Відредагуйте відповідь, залишивши корисну частину. Спогад обмежено 400 символами.", "es": "Edita la respuesta y conserva lo útil. El recuerdo admite hasta 400 caracteres.", "fr": "Modifiez la réponse pour garder l’essentiel. La mémoire est limitée à 400 caractères.", "de": "Bearbeite die Antwort und behalte das Wesentliche. Der Speicher ist auf 400 Zeichen begrenzt.", "it": "Modifica la risposta per conservare la parte utile. Memoria limitata a 400 caratteri.", "pt": "Edite a resposta para guardar a parte útil. A memória está limitada a 400 caracteres.", "pl": "Edytuj odpowiedź, aby zachować przydatną część. Pamięć ma limit 400 znaków.", "tr": "Yararlı kısmı bırakmak için yanıtı düzenleyin. Bellek 400 karakterle sınırlıdır.", "ar": "عدّل الرد للاحتفاظ بالجزء المفيد. الذاكرة محدودة بـ 400 حرف."},
    "ready_online": {"en": "Ready · Online mode", "uk": "Готово · онлайн-режим", "es": "Listo · modo en línea", "fr": "Prêt · mode en ligne", "de": "Bereit · Online-Modus", "it": "Pronto · modalità online", "pt": "Pronto · modo online", "pl": "Gotowe · tryb online", "tr": "Hazır · çevrimiçi", "ar": "جاهز · وضع الاتصال"},
    "ready_offline": {"en": "Ready · Offline mode", "uk": "Готово · офлайн-режим", "es": "Listo · sin conexión", "fr": "Prêt · hors ligne", "de": "Bereit · Offline-Modus", "it": "Pronto · modalità offline", "pt": "Pronto · modo offline", "pl": "Gotowe · tryb offline", "tr": "Hazır · çevrimdışı", "ar": "جاهز · دون اتصال"},
    "working_online": {"en": "Working online…", "uk": "Працюю онлайн…", "es": "Procesando en línea…", "fr": "Traitement en ligne…", "de": "Online wird gearbeitet…", "it": "Elaborazione online…", "pt": "A processar online…", "pl": "Pracuję online…", "tr": "Çevrimiçi çalışıyor…", "ar": "جارٍ العمل عبر الإنترنت…"},
    "working_offline": {"en": "Working locally…", "uk": "Працюю локально…", "es": "Procesando localmente…", "fr": "Traitement local…", "de": "Lokal wird gearbeitet…", "it": "Elaborazione locale…", "pt": "A processar localmente…", "pl": "Pracuję lokalnie…", "tr": "Yerel olarak çalışıyor…", "ar": "جارٍ العمل محليًا…"},
    "system_status": {"en": "System status", "uk": "Стан системи", "es": "Estado del sistema", "fr": "État du système", "de": "Systemstatus", "it": "Stato del sistema", "pt": "Estado do sistema", "pl": "Stan systemu", "tr": "Sistem durumu", "ar": "حالة النظام"},
    "computer_specs": {"en": "PC specifications", "uk": "Характеристики ПК", "es": "Especificaciones del PC", "fr": "Caractéristiques du PC", "de": "PC-Spezifikationen", "it": "Specifiche PC", "pt": "Especificações do PC", "pl": "Specyfikacja komputera", "tr": "Bilgisayar özellikleri", "ar": "مواصفات الكمبيوتر"},
    "code_review": {"en": "Review code", "uk": "Аналіз коду", "es": "Revisar código", "fr": "Analyser le code", "de": "Code prüfen", "it": "Analizza il codice", "pt": "Rever código", "pl": "Analizuj kod", "tr": "Kodu incele", "ar": "مراجعة الشيفرة"},
    "security_check": {"en": "Read-only security check", "uk": "Перевірка безпеки (лише читання)", "es": "Comprobación de seguridad", "fr": "Vérification de sécurité", "de": "Sicherheitsprüfung", "it": "Controllo di sicurezza", "pt": "Verificação de segurança", "pl": "Kontrola bezpieczeństwa", "tr": "Güvenlik denetimi", "ar": "فحص الأمان"},
    "security_list": {"en": "Security checklist", "uk": "Контрольний список безпеки", "es": "Lista de seguridad", "fr": "Liste de sécurité", "de": "Sicherheits-Checkliste", "it": "Lista di sicurezza", "pt": "Lista de segurança", "pl": "Lista kontrolna bezpieczeństwa", "tr": "Güvenlik kontrol listesi", "ar": "قائمة الأمان"},
    "kali_guide": {"en": "Safe Kali lab guide", "uk": "Безпечна лабораторія Kali", "es": "Guía de laboratorio Kali", "fr": "Guide de labo Kali", "de": "Sicherer Kali-Laborguide", "it": "Guida al lab Kali", "pt": "Guia de laboratório Kali", "pl": "Bezpieczne laboratorium Kali", "tr": "Güvenli Kali laboratuvarı", "ar": "دليل مختبر كالي الآمن"},
    "offline_intro": {"en": "Hi, I’m B.U.T.L.E.R. Tell me what you’re working on and we’ll take it one step at a time. This chat stays offline.", "uk": "Вітаю, я B.U.T.L.E.R. Розкажіть, над чим працюєте, і розберемося крок за кроком. Цей чат працює офлайн.", "es": "Hola, soy B.U.T.L.E.R. Cuéntame qué necesitas y lo resolveremos paso a paso. Este chat funciona sin conexión.", "fr": "Bonjour, je suis B.U.T.L.E.R. Dites-moi ce que vous cherchez à faire et avançons étape par étape. Cette discussion reste hors ligne.", "de": "Hallo, ich bin B.U.T.L.E.R. Erzähl mir, woran du arbeitest, dann gehen wir es Schritt für Schritt an. Dieser Chat bleibt offline.", "it": "Ciao, sono B.U.T.L.E.R. Dimmi a cosa stai lavorando e lo affrontiamo un passo alla volta. Questa chat resta offline.", "pt": "Olá, sou o B.U.T.L.E.R. Diga-me no que está a trabalhar e avançamos passo a passo. Esta conversa fica offline.", "pl": "Cześć, jestem B.U.T.L.E.R. Powiedz, nad czym pracujesz, a przejdziemy przez to krok po kroku. Ten czat działa offline.", "tr": "Merhaba, ben B.U.T.L.E.R. Üzerinde çalıştığın şeyi anlat, adım adım ilerleyelim. Bu sohbet çevrimdışı kalır.", "ar": "مرحبًا، أنا B.U.T.L.E.R. أخبرني بما تعمل عليه وسنتقدم خطوة بخطوة. تبقى هذه المحادثة دون اتصال."},
    "online_intro": {"en": "Hi, I’m B.U.T.L.E.R. Ask me a question or tell me what you’re trying to figure out. I can search the web too; your prompt goes to Anthropic and API charges may apply.", "uk": "Вітаю, я B.U.T.L.E.R. Поставте запитання або розкажіть, що потрібно з’ясувати. Я також можу шукати в інтернеті; запит надсилається до Anthropic, можливі витрати API.", "es": "Hola, soy B.U.T.L.E.R. Pregúntame algo o cuéntame qué quieres resolver. También puedo buscar en la web; tu consulta se envía a Anthropic y puede tener coste.", "fr": "Bonjour, je suis B.U.T.L.E.R. Posez-moi une question ou dites-moi ce que vous cherchez à comprendre. Je peux aussi chercher sur le Web ; votre demande est envoyée à Anthropic et peut entraîner des frais.", "de": "Hallo, ich bin B.U.T.L.E.R. Stell mir eine Frage oder erzähl, was du herausfinden möchtest. Ich kann auch im Web suchen; deine Anfrage geht an Anthropic und kann Kosten verursachen.", "it": "Ciao, sono B.U.T.L.E.R. Fammi una domanda o dimmi cosa vuoi capire. Posso anche cercare sul web; la richiesta viene inviata ad Anthropic e potrebbe avere un costo.", "pt": "Olá, sou o B.U.T.L.E.R. Faça uma pergunta ou diga-me o que quer descobrir. Também posso pesquisar na web; o pedido é enviado à Anthropic e pode ter custos.", "pl": "Cześć, jestem B.U.T.L.E.R. Zadaj pytanie lub powiedz, co chcesz ustalić. Mogę też szukać w sieci; zapytanie trafia do Anthropic i może kosztować.", "tr": "Merhaba, ben B.U.T.L.E.R. Bir soru sor ya da neyi çözmeye çalıştığını anlat. Web'de de arayabilirim; sorun Anthropic'e gönderilir ve ücret doğabilir.", "ar": "مرحبًا، أنا B.U.T.L.E.R. اسألني أو أخبرني بما تريد معرفته. يمكنني البحث على الويب؛ يُرسل طلبك إلى Anthropic وقد تُفرض رسوم."},
    "offline_help": {"en": "A few ways to start: try a calculation, ask for the time, set a timer, save a note, or explore the security tools.", "uk": "Можна почати з обчислення, запитати час, встановити таймер, зберегти нотатку або скористатися інструментами безпеки.", "es": "Para empezar: prueba un cálculo, pregunta la hora, configura un temporizador, guarda una nota o explora las herramientas de seguridad.", "fr": "Pour commencer : faites un calcul, demandez l’heure, réglez un minuteur, notez quelque chose ou explorez les outils de sécurité.", "de": "Zum Einstieg: Rechne etwas aus, frage nach der Uhrzeit, stelle einen Timer, speichere eine Notiz oder entdecke die Sicherheitstools.", "it": "Per iniziare: fai un calcolo, chiedi l’ora, imposta un timer, salva una nota o esplora gli strumenti di sicurezza.", "pt": "Para começar: faça um cálculo, pergunte as horas, defina um temporizador, guarde uma nota ou explore as ferramentas de segurança.", "pl": "Na początek: oblicz coś, zapytaj o godzinę, ustaw minutnik, zapisz notatkę lub sprawdź narzędzia bezpieczeństwa.", "tr": "Başlamak için hesaplama yap, saati sor, zamanlayıcı kur, not kaydet veya güvenlik araçlarına göz at.", "ar": "للبدء: جرّب عملية حسابية أو اسأل عن الوقت أو اضبط مؤقتًا أو احفظ ملاحظة أو استكشف أدوات الأمان."},
    "online_help": {"en": "Ask anything you’re curious about. I’ll show citations for web-grounded answers so you can judge the sources yourself.", "uk": "Запитуйте про все, що цікавить. Я покажу джерела для відповідей із вебпошуку, щоб ви могли самі оцінити їхню надійність.", "es": "Pregunta lo que te interese. Mostraré las fuentes de las respuestas web para que puedas valorarlas.", "fr": "Posez vos questions. J’afficherai les sources des réponses issues du Web pour que vous puissiez les évaluer.", "de": "Frag, was dich interessiert. Bei Webantworten zeige ich Quellen, damit du sie selbst beurteilen kannst.", "it": "Chiedi ciò che ti incuriosisce. Mostrerò le fonti delle risposte basate sul web, così potrai valutarle.", "pt": "Pergunte o que lhe interessa. Vou mostrar as fontes das respostas da web para que as possa avaliar.", "pl": "Pytaj o to, co Cię ciekawi. Pokażę źródła odpowiedzi z sieci, aby można je było ocenić.", "tr": "Merak ettiğini sor. Web yanıtlarının kaynaklarını gösteririm; güvenilirliğini sen değerlendirirsin.", "ar": "اسأل عما يثير فضولك. سأعرض مصادر الإجابات المستندة إلى الويب لتتمكن من تقييمها."},
    "settings_saved": {"en": "Settings saved. Assistant language: {language}.", "uk": "Налаштування збережено. Мова помічника: {language}.", "es": "Ajustes guardados. Idioma del asistente: {language}.", "fr": "Paramètres enregistrés. Langue de l’assistant : {language}.", "de": "Einstellungen gespeichert. Assistentensprache: {language}.", "it": "Impostazioni salvate. Lingua dell’assistente: {language}.", "pt": "Definições guardadas. Idioma do assistente: {language}.", "pl": "Ustawienia zapisane. Język asystenta: {language}.", "tr": "Ayarlar kaydedildi. Asistan dili: {language}.", "ar": "تم حفظ الإعدادات. لغة المساعد: {language}."},
    "enable_online_title": {"en": "Enable online mode?", "uk": "Увімкнути онлайн-режим?", "es": "¿Activar el modo en línea?", "fr": "Activer le mode en ligne ?", "de": "Online-Modus aktivieren?", "it": "Attivare la modalità online?", "pt": "Ativar o modo online?", "pl": "Włączyć tryb online?", "tr": "Çevrimiçi mod açılsın mı?", "ar": "هل تريد تفعيل وضع الاتصال؟"},
    "enable_online_body": {"en": "Questions may be sent to Anthropic for AI answers and web search. API use may incur charges. Continue?", "uk": "Запити можуть надсилатися до Anthropic для відповідей ШІ та вебпошуку. API може бути платним. Продовжити?", "es": "Las preguntas pueden enviarse a Anthropic para respuestas de IA y búsquedas web. Puede haber cargos. ¿Continuar?", "fr": "Les questions peuvent être envoyées à Anthropic pour l’IA et la recherche Web. Des frais peuvent s’appliquer. Continuer ?", "de": "Fragen können für KI-Antworten und Websuche an Anthropic gesendet werden. Es können Kosten entstehen. Fortfahren?", "it": "Le domande possono essere inviate ad Anthropic per risposte IA e ricerca web. Potrebbero esserci costi. Continuare?", "pt": "As perguntas podem ser enviadas à Anthropic para respostas de IA e pesquisa web. Podem existir custos. Continuar?", "pl": "Pytania mogą być wysyłane do Anthropic w celu uzyskania odpowiedzi AI i wyszukiwania. Mogą wystąpić opłaty. Kontynuować?", "tr": "Sorular yapay zekâ yanıtları ve web araması için Anthropic'e gönderilebilir. Ücret uygulanabilir. Devam edilsin mi?", "ar": "قد تُرسل الأسئلة إلى Anthropic لإجابات الذكاء الاصطناعي والبحث. قد تُفرض رسوم. هل تريد المتابعة؟"},
    "online_enabled": {"en": "Online mode enabled. Review the cited sources before relying on them.", "uk": "Онлайн-режим увімкнено. Перевіряйте джерела перед використанням.", "es": "Modo en línea activado. Revisa las fuentes citadas.", "fr": "Mode en ligne activé. Vérifiez les sources citées.", "de": "Online-Modus aktiviert. Prüfe zitierte Quellen.", "it": "Modalità online attiva. Verifica le fonti citate.", "pt": "Modo online ativado. Verifique as fontes citadas.", "pl": "Tryb online włączony. Sprawdzaj cytowane źródła.", "tr": "Çevrimiçi mod açık. Kaynakları inceleyin.", "ar": "تم تفعيل الوضع المتصل. تحقق من المصادر."},
    "offline_enabled": {"en": "Offline mode enabled. Internet commands and AI are disabled.", "uk": "Офлайн-режим увімкнено. Інтернет-команди та ШІ вимкнено.", "es": "Modo sin conexión activado. IA e Internet desactivados.", "fr": "Mode hors ligne activé. IA et Internet désactivés.", "de": "Offline-Modus aktiviert. Internetbefehle und KI sind deaktiviert.", "it": "Modalità offline attiva. IA e Internet sono disattivati.", "pt": "Modo offline ativado. IA e Internet desativadas.", "pl": "Tryb offline włączony. Internet i AI są wyłączone.", "tr": "Çevrimdışı mod açık. İnternet ve yapay zekâ kapalı.", "ar": "تم تفعيل وضع عدم الاتصال. تم تعطيل الإنترنت والذكاء الاصطناعي."},
    "general_tab": {"en": "General", "uk": "Загальні", "es": "General", "fr": "Général", "de": "Allgemein", "it": "Generale", "pt": "Geral", "pl": "Ogólne", "tr": "Genel", "ar": "عام"},
    "voice_tab": {"en": "Voice", "uk": "Голос"},
    "voice_output_enabled": {"en": "Speak assistant replies aloud", "uk": "Озвучувати відповіді помічника"},
    "voice_name_label": {"en": "Butler voice", "uk": "Голос Батлера"},
    "voice_provider_label": {"en": "Speech provider", "uk": "Постачальник голосу"},
    "voice_provider_system": {"en": "Edge TTS · natural (local fallback)", "uk": "Edge TTS · природний (локальний резерв)"},
    "voice_provider_elevenlabs": {"en": "ElevenLabs · natural voice", "uk": "ElevenLabs · природний голос"},
    "elevenlabs_voice_id": {"en": "ElevenLabs voice ID", "uk": "ID голосу ElevenLabs"},
    "elevenlabs_key_label": {"en": "ElevenLabs API key", "uk": "API-ключ ElevenLabs"},
    "elevenlabs_key_save": {"en": "Save key", "uk": "Зберегти ключ"},
    "elevenlabs_key_remove": {"en": "Remove key", "uk": "Видалити ключ"},
    "elevenlabs_key_saved": {"en": "ElevenLabs key is saved securely on this device.", "uk": "Ключ ElevenLabs надійно збережено на цьому пристрої."},
    "elevenlabs_key_missing": {"en": "No ElevenLabs key saved.", "uk": "Ключ ElevenLabs не збережено."},
    "elevenlabs_key_required": {"en": "Save an ElevenLabs API key before enabling this provider.", "uk": "Збережіть API-ключ ElevenLabs, перш ніж увімкнути цього постачальника."},
    "elevenlabs_playback_install": {"en": "Install sounddevice from requirements-voice.txt to play ElevenLabs audio.", "uk": "Установіть sounddevice з requirements-voice.txt для відтворення голосу ElevenLabs."},
    "elevenlabs_invalid_voice_id": {"en": "Enter a valid ElevenLabs voice ID (letters, numbers, hyphens, or underscores).", "uk": "Введіть коректний ID голосу ElevenLabs (літери, цифри, дефіси або підкреслення)."},
    "elevenlabs_privacy": {"en": "ElevenLabs speech synthesis sends assistant reply text to ElevenLabs and may use your account quota. The API key is stored locally, not in UI preferences.", "uk": "Синтез мовлення ElevenLabs надсилає текст відповіді ElevenLabs і може витрачати ліміт вашого облікового запису. API-ключ зберігається локально, а не в налаштуваннях інтерфейсу."},
    "elevenlabs_preview_failed": {"en": "ElevenLabs could not create or play the preview. Check the API key, voice ID, internet connection, and account quota.", "uk": "ElevenLabs не вдалося створити або відтворити зразок. Перевірте API-ключ, ID голосу, інтернет-з’єднання та ліміт облікового запису."},
    "voice_auto": {"en": "Automatic · match assistant language", "uk": "Автоматично · відповідно до мови помічника"},
    "voice_rate_label": {"en": "Speaking rate", "uk": "Швидкість мовлення"},
    "voice_volume_label": {"en": "Speech volume", "uk": "Гучність мовлення"},
    "voice_preview": {"en": "Preview voice", "uk": "Прослухати голос"},
    "voice_settings_hint": {"en": "Choose a natural English or Ukrainian voice; automatic selection follows the assistant language.", "uk": "Оберіть природний англійський або український голос; автоматичний вибір відповідає мові помічника."},
    "edge_tts_privacy": {"en": "Edge TTS sends reply text to Microsoft over the internet. If it is unavailable, speech falls back to local pyttsx3.", "uk": "Edge TTS надсилає текст відповіді до Microsoft через інтернет. Якщо сервіс недоступний, мовлення переходить на локальний pyttsx3."},
    "voice_test_english": {"en": "Hello, I am B.U.T.L.E.R., your personal assistant.", "uk": "Вітаю, я Батлер, ваш персональний помічник."},
    "voice_test_ukrainian": {"en": "Hello, I am B.U.T.L.E.R., your personal assistant.", "uk": "Вітаю, я Батлер, ваш персональний помічник."},
    "network_tab": {"en": "Network / Tor", "uk": "Мережа / Tor", "es": "Red / Tor", "fr": "Réseau / Tor", "de": "Netzwerk / Tor", "it": "Rete / Tor", "pt": "Rede / Tor", "pl": "Sieć / Tor", "tr": "Ağ / Tor", "ar": "الشبكة / Tor"},
    "permissions_tab": {"en": "Permissions", "uk": "Дозволи", "es": "Permisos", "fr": "Autorisations", "de": "Berechtigungen", "it": "Permessi", "pt": "Permissões", "pl": "Uprawnienia", "tr": "İzinler", "ar": "الأذونات"},
    "security_tab": {"en": "Security", "uk": "Безпека", "es": "Seguridad", "fr": "Sécurité", "de": "Sicherheit", "it": "Sicurezza", "pt": "Segurança", "pl": "Bezpieczeństwo", "tr": "Güvenlik", "ar": "الأمان"},
    "feedback_tab": {"en": "Feedback", "uk": "Відгук", "es": "Comentarios", "fr": "Commentaires", "de": "Feedback", "it": "Feedback", "pt": "Comentários", "pl": "Opinie", "tr": "Geri bildirim", "ar": "ملاحظات"},
    "feedback_local_note": {
        "en": "Share a bug report, idea, or general note. Feedback is saved only on this device.",
        "uk": "Поділіться повідомленням про помилку, ідеєю або загальним відгуком. Дані зберігаються лише на цьому пристрої.",
    },
    "feedback_category": {"en": "Category", "uk": "Категорія"},
    "feedback_general": {"en": "General", "uk": "Загальне"},
    "feedback_bug": {"en": "Bug report", "uk": "Повідомлення про помилку"},
    "feedback_idea": {"en": "Idea", "uk": "Ідея"},
    "feedback_prompt": {
        "en": "What happened, or what would you like to see?",
        "uk": "Що сталося або що ви хотіли б бачити?",
    },
    "save_feedback": {"en": "Save feedback", "uk": "Зберегти відгук"},
    "feedback_saved_inline": {"en": "Saved locally.", "uk": "Збережено локально."},
    "feedback_character_count": {"en": "{count} / 5,000 characters", "uk": "{count} / 5 000 символів"},
    "personality_label": {"en": "Butler personality", "uk": "Особистість дворецького"},
    "personality_gentleman": {"en": "Gentleman", "uk": "Джентльмен"},
    "personality_analyst": {"en": "Analyst", "uk": "Аналітик"},
    "personality_witty": {"en": "Witty Butler", "uk": "Дотепний дворецький"},
    "personality_executive": {"en": "Executive", "uk": "Керівник"},
    "personality_hint": {
        "en": "Choose the tone for online and local AI replies.",
        "uk": "Оберіть тон відповідей онлайн- і локального ШІ.",
    },
    "analyze_chat": {"en": "Analyze text", "uk": "Проаналізувати текст"},
    "composer_multiline_hint": {
        "en": "Enter adds a line · Ctrl+Enter sends",
        "uk": "Enter додає рядок · Ctrl+Enter надсилає",
    },
    "composer_placeholder": {
        "en": "Message B.U.T.L.E.R…",
        "uk": "Напишіть повідомлення B.U.T.L.E.R…",
    },
    "feedback_priority": {"en": "Priority", "uk": "Пріоритет"},
    "feedback_low": {"en": "Low", "uk": "Низький"},
    "feedback_normal": {"en": "Normal", "uk": "Звичайний"},
    "feedback_high": {"en": "High", "uk": "Високий"},
    "feedback_steps": {"en": "Steps to reproduce", "uk": "Кроки для відтворення"},
    "feedback_attach_screenshot": {"en": "Attach screenshot…", "uk": "Додати знімок екрана…"},
    "feedback_remove_screenshot": {"en": "Remove", "uk": "Видалити"},
    "feedback_screenshot_types": {"en": "Screenshot (PNG or GIF)", "uk": "Знімок екрана (PNG або GIF)"},
    "feedback_include_system": {
        "en": "Include app version, OS, and Python version with this feedback",
        "uk": "Додати версію застосунку, ОС і Python до цього відгуку",
    },
    "feedback_system_privacy": {
        "en": "Included by default. Uncheck to omit it. No username, device name, or network details are included.",
        "uk": "Додається за замовчуванням. Зніміть прапорець, щоб не додавати. Ім’я користувача, назва пристрою та мережеві дані не включаються.",
    },
    "feedback_history": {"en": "Review saved feedback…", "uk": "Переглянути збережені відгуки…"},
    "feedback_search": {"en": "Search", "uk": "Пошук"},
    "feedback_date_filter": {"en": "Date (YYYY-MM-DD)", "uk": "Дата (РРРР-ММ-ДД)"},
    "feedback_date_column": {"en": "Date", "uk": "Дата"},
    "feedback_category_column": {"en": "Category", "uk": "Категорія"},
    "feedback_priority_column": {"en": "Priority", "uk": "Пріоритет"},
    "feedback_summary_column": {"en": "Feedback", "uk": "Відгук"},
    "feedback_all_categories": {"en": "All categories", "uk": "Усі категорії"},
    "feedback_no_entries": {"en": "No saved feedback matches these filters.", "uk": "За цими фільтрами відгуків не знайдено."},
    "feedback_export": {"en": "Export selected / all…", "uk": "Експортувати вибране / усе…"},
    "feedback_delete": {"en": "Delete selected", "uk": "Видалити вибране"},
    "feedback_delete_all": {"en": "Delete all", "uk": "Видалити все"},
    "feedback_confirm_delete": {"en": "Delete the selected feedback and its attached screenshot?", "uk": "Видалити вибраний відгук і прикріплений знімок екрана?"},
    "feedback_confirm_delete_all": {"en": "Delete all feedback saved on this device and its attached screenshots?", "uk": "Видалити всі відгуки на цьому пристрої та прикріплені знімки екрана?"},
    "feedback_export_types": {"en": "Feedback archive", "uk": "Архів відгуків"},
    "feedback_view_title": {"en": "Saved feedback", "uk": "Збережені відгуки"},
    "feedback_steps_limit": {"en": "Reproduction steps are limited to 2,000 characters.", "uk": "Кроки для відтворення обмежено 2 000 символами."},
    "license_tab": {"en": "License", "uk": "Ліцензія", "es": "Licencia", "fr": "Licence", "de": "Lizenz", "it": "Licenza", "pt": "Licença", "pl": "Licencja", "tr": "Lisans", "ar": "الترخيص"},
    "focus_length": {"en": "Session length · minutes", "uk": "Тривалість сесії · хвилини", "es": "Duración · minutos", "fr": "Durée · minutes", "de": "Dauer · Minuten", "it": "Durata · minuti", "pt": "Duração · minutos", "pl": "Czas sesji · minuty", "tr": "Oturum süresi · dakika", "ar": "مدة الجلسة · دقائق"},
    "work_profile_label": {"en": "Work profile", "uk": "Робочий профіль", "es": "Perfil de trabajo", "fr": "Profil de travail", "de": "Arbeitsprofil", "it": "Profilo di lavoro", "pt": "Perfil de trabalho", "pl": "Profil pracy", "tr": "Çalışma profili", "ar": "ملف العمل"},
    "gaming_specs": {"en": "Gaming PC specs", "uk": "Характеристики ПК для ігор", "es": "Especificaciones para juegos", "fr": "Caractéristiques PC jeux", "de": "Gaming-PC-Daten", "it": "Specifiche PC gaming", "pt": "Especificações para jogos", "pl": "Specyfikacja komputera do gier", "tr": "Oyun bilgisayarı özellikleri", "ar": "مواصفات كمبيوتر الألعاب"},
    "license_summary": {"en": "The project code and bundled logo are under MIT. Optional tools and remote services follow their own terms. The project name and logo remain project identifiers.", "uk": "Код проєкту та логотип поширюються за MIT. Додаткові інструменти й віддалені сервіси мають власні умови. Назва та логотип є позначеннями проєкту."},
    "export_chat": {"en": "Export conversation", "uk": "Експортувати розмову", "es": "Exportar conversación", "fr": "Exporter la conversation", "de": "Gespräch exportieren", "it": "Esporta conversazione", "pt": "Exportar conversa", "pl": "Eksportuj rozmowę", "tr": "Sohbeti dışa aktar", "ar": "تصدير المحادثة"},
    "clear_chat": {"en": "New conversation", "uk": "Нова розмова", "es": "Nueva conversación", "fr": "Nouvelle conversation", "de": "Neues Gespräch", "it": "Nuova conversazione", "pt": "Nova conversa", "pl": "Nowa rozmowa", "tr": "Yeni sohbet", "ar": "محادثة جديدة"},
    "clear_chat_title": {"en": "Start a new conversation?", "uk": "Почати нову розмову?", "es": "¿Iniciar una conversación nueva?", "fr": "Démarrer une nouvelle conversation ?", "de": "Ein neues Gespräch beginnen?", "it": "Iniziare una nuova conversazione?", "pt": "Iniciar uma nova conversa?", "pl": "Rozpocząć nową rozmowę?", "tr": "Yeni sohbet başlatılsın mı?", "ar": "هل تريد بدء محادثة جديدة؟"},
    "clear_chat_body": {"en": "This clears the current conversation from this device, including its in-memory AI context. It cannot remove data already sent to an online provider or saved memories. Continue?", "uk": "Це очистить поточну розмову та локальний контекст ШІ на цьому пристрої. Це не видаляє дані, вже надіслані онлайн-сервісу, або збережені спогади. Продовжити?", "es": "Esto borra la conversación actual y el contexto local de IA. No elimina datos ya enviados al proveedor ni los recuerdos guardados. ¿Continuar?", "fr": "Cela efface la conversation et le contexte IA local. Les données déjà envoyées au fournisseur et les souvenirs enregistrés ne sont pas supprimés. Continuer ?", "de": "Dies löscht das aktuelle Gespräch und den lokalen KI-Kontext. Bereits gesendete Daten und gespeicherte Erinnerungen bleiben bestehen. Fortfahren?", "it": "Questo cancella la conversazione e il contesto IA locale. Non elimina i dati già inviati al provider né i ricordi salvati. Continuare?", "pt": "Isto apaga a conversa atual e o contexto local da IA. Não remove dados já enviados nem memórias guardadas. Continuar?", "pl": "Spowoduje to usunięcie bieżącej rozmowy i lokalnego kontekstu AI. Nie usunie danych już wysłanych ani zapisanych wspomnień. Kontynuować?", "tr": "Bu işlem mevcut sohbeti ve yerel yapay zekâ bağlamını siler. Sağlayıcıya gönderilmiş verileri veya kayıtlı anıları silmez. Devam edilsin mi?", "ar": "سيؤدي هذا إلى مسح المحادثة الحالية وسياق الذكاء الاصطناعي المحلي. لن يحذف البيانات المرسلة سابقًا أو الذكريات المحفوظة. هل تريد المتابعة؟"},
    "apply_settings": {"en": "Apply settings", "uk": "Застосувати", "es": "Aplicar ajustes", "fr": "Appliquer", "de": "Einstellungen übernehmen", "it": "Applica", "pt": "Aplicar definições", "pl": "Zastosuj", "tr": "Ayarları uygula", "ar": "تطبيق الإعدادات"},
    "close": {"en": "Close", "uk": "Закрити", "es": "Cerrar", "fr": "Fermer", "de": "Schließen", "it": "Chiudi", "pt": "Fechar", "pl": "Zamknij", "tr": "Kapat", "ar": "إغلاق"},
    "profile": {"en": "Personal information", "uk": "Особисті дані"},
    "profile_name": {"en": "Username", "uk": "Ім'я користувача"},
    "profile_nickname": {"en": "Nickname", "uk": "Нікнейм"},
    "profile_language": {"en": "Interface language", "uk": "Мова інтерфейсу"},
    "profile_created": {"en": "Profile created", "uk": "Дата створення профілю"},
    "profile_nickname_invalid": {
        "en": "Nickname must be 30 characters or fewer.",
        "uk": "Нікнейм має містити не більше 30 символів.",
    },
    "profile_about": {"en": "About me", "uk": "Про мене"},
    "profile_photo": {"en": "Choose photo…", "uk": "Вибрати фото…"},
    "profile_photo_remove": {"en": "Remove photo", "uk": "Видалити фото"},
    "profile_photo_empty": {"en": "No photo", "uk": "Немає фото"},
    "profile_local_note": {
        "en": "Profile details are saved on this computer.",
        "uk": "Дані профілю зберігаються на цьому комп’ютері.",
    },
    "profile_name_required": {
        "en": "Enter a name of up to 60 characters.",
        "uk": "Введіть ім’я довжиною до 60 символів.",
    },
    "profile_about_invalid": {
        "en": "About me must be 160 characters or fewer.",
        "uk": "Поле «Про мене» має містити не більше 160 символів.",
    },
    "profile_photo_invalid": {
        "en": "Choose a readable PNG or GIF image, or remove the current photo.",
        "uk": "Виберіть доступне зображення PNG або GIF чи видаліть поточне фото.",
    },
    "profile_catalog": {"en": "Work profile catalog", "uk": "Каталог робочих профілів"},
    "edit_profile": {"en": "Edit profile…", "uk": "Редагувати профіль…"},
    "profile_current": {"en": "CURRENT PROFILE", "uk": "ПОТОЧНИЙ ПРОФІЛЬ"},
    "theme_label": {"en": "Interface theme", "uk": "Тема інтерфейсу", "es": "Tema de interfaz", "fr": "Thème de l’interface", "de": "Oberflächendesign", "it": "Tema dell’interfaccia", "pt": "Tema da interface", "pl": "Motyw interfejsu", "tr": "Arayüz teması", "ar": "سمة الواجهة"},
    "accent_color_label": {"en": "Theme accent color", "uk": "Акцентний колір теми", "ja": "テーマのアクセントカラー"},
    "custom_color": {"en": "Custom color…", "uk": "Власний колір…", "ja": "カスタムカラー…"},
    "display_size": {"en": "Display size", "uk": "Розмір інтерфейсу", "ja": "表示サイズ"},
    "size_compact": {"en": "Compact", "uk": "Компактний", "ja": "コンパクト"},
    "size_comfortable": {"en": "Comfortable", "uk": "Зручний", "ja": "標準"},
    "size_large": {"en": "Large", "uk": "Великий", "ja": "大きめ"},
    "choose_color_part": {"en": "Click a color strip or choose what to change", "uk": "Натисніть смугу кольору або виберіть елемент", "ja": "色の帯をクリックするか、変更する項目を選択"},
    "color_background": {"en": "Background", "uk": "Тло", "ja": "背景"},
    "color_panel": {"en": "Panel", "uk": "Панель", "ja": "パネル"},
    "color_panel_light": {"en": "Raised panel", "uk": "Світла панель", "ja": "明るいパネル"},
    "color_border": {"en": "Borders", "uk": "Межі", "ja": "境界線"},
    "color_text": {"en": "Text", "uk": "Текст", "ja": "テキスト"},
    "color_muted": {"en": "Secondary text", "uk": "Другорядний текст", "ja": "補助テキスト"},
    "color_accent": {"en": "Accent", "uk": "Акцент", "ja": "アクセント"},
    "assistant_language_label": {"en": "Assistant language", "uk": "Мова помічника", "es": "Idioma del asistente", "fr": "Langue de l’assistant", "de": "Assistentensprache", "it": "Lingua dell’assistente", "pt": "Idioma do assistente", "pl": "Język asystenta", "tr": "Asistan dili", "ar": "لغة المساعد"},
    "browser_label": {"en": "Search browser", "uk": "Браузер для пошуку", "es": "Navegador de búsqueda", "fr": "Navigateur de recherche", "de": "Suchbrowser", "it": "Browser di ricerca", "pt": "Navegador de pesquisa", "pl": "Przeglądarka wyszukiwania", "tr": "Arama tarayıcısı", "ar": "متصفح البحث"},
}

_JAPANESE_UI = {
    "assistant_title": "いつでもお手伝いします", "launch_title": "クイックスタート",
    "launch_security": "端末をチェック", "launch_review": "コードを確認",
    "launch_ocr": "画像の文字を読む", "launch_focus": "集中セッション",
    "launch_file": "ファイルを安全に開く", "work_profile": "現在のプロフィール",
    "workbench_title": "セキュリティワークステーション", "workbench_detail": "ローカル端末 · 読み取り専用チェック · 変更なし",
    "settings": "設定", "privacy": "プライバシー", "help_hint": "困ったときはチャットで質問してください。",
    "ai_key_title": "AI接続を設定", "ai_key_setup": "AI APIキーを設定",
    "ai_key_explain": "Anthropic APIキーを入力するとAIを利用できます。キーはこの端末のユーザー専用ファイルに保存されます。AIへの質問はAnthropicに送信され、API料金が発生する場合があります。保存したキーは設定から削除できます。",
    "ai_key_env_note": "環境変数ANTHROPIC_API_KEYが設定されており、保存キーより優先されます。",
    "ai_key_status_saved": "APIキーは設定済みです。", "ai_key_status_missing": "APIキーは未設定です。キーがなくてもローカル機能は利用できます。",
    "ai_key_save": "キーを保存", "ai_key_remove": "保存キーを削除", "ai_key_skip": "今はスキップ", "ai_key_open_account": "APIキーを取得",
    "general_tab": "一般", "network_tab": "ネットワーク / Tor", "permissions_tab": "権限",
    "security_tab": "セキュリティ", "feedback_tab": "フィードバック",
    "apply_settings": "設定を適用", "close": "閉じる", "theme_label": "テーマ",
    "accent_color_label": "テーマのアクセントカラー", "custom_color": "カスタムカラー…",
    "choose_color_part": "色の帯をクリックするか、変更する項目を選択", "color_background": "背景", "color_panel": "パネル",
    "display_size": "表示サイズ", "size_compact": "コンパクト", "size_comfortable": "標準", "size_large": "大きめ",
    "color_panel_light": "明るいパネル", "color_border": "境界線", "color_text": "テキスト",
    "color_muted": "補助テキスト", "color_accent": "アクセント",
    "assistant_language_label": "アシスタントの言語", "browser_label": "検索ブラウザー",
    "composer_hint": "何をお手伝いしましょうか？", "send": "送信", "you_label": "あなた",
    "offline_badge": "● オフライン · プライベート", "online_badge": "● オンライン · AIとウェブ",
    "switch_online": "オンラインにする", "switch_offline": "オフラインにする",
    "online_privacy": "オンラインでは質問がAnthropicに送信されます。API料金がかかる場合があります。出典をご確認ください。",
    "offline_privacy": "オフラインモード: アカウント、クラウドAI、インターネットコマンドは使用しません。",
    "enable_online_title": "オンラインモードを有効にしますか？",
    "enable_online_body": "AI回答やウェブ検索のため、質問がAnthropicに送信される場合があります。API料金が発生することがあります。続行しますか？",
    "online_enabled": "オンラインモードを有効にしました。回答の出典をご確認ください。",
    "offline_enabled": "オフラインモードに切り替えました。",
    "ready_online": "準備完了 · オンライン", "ready_offline": "準備完了 · オフライン",
    "working_online": "オンラインで処理中…", "working_offline": "処理中…",
    "online_intro": "こんにちは、B.U.T.L.E.R.です。質問や、取り組んでいることを教えてください。オンラインではAIとウェブ検索を利用できます。",
    "offline_intro": "こんにちは、B.U.T.L.E.R.です。オフラインでPC情報、計算、メモ、タイマーなどをお手伝いします。",
    "online_help": "ウェブ回答には出典を表示します。発行元と更新日を確認し、大切な情報は別の信頼できる情報源でも確認してください。",
    "profile_changed": "{mode}プロフィールでお手伝いします。何から始めましょうか？",
    "code_review": "コードレビュー", "export_ocr": "OCRテキストを書き出す",
    "save_ai_reply": "AIの回答を保存", "save_reply_hint": "役立つ回答を個人メモとしてこの端末に保存します。",
    "settings_saved": "設定を保存しました。", "memory_saved": "この端末に記憶を保存しました。",
    "license_tab": "ライセンス",
    "focus_length": "セッション時間 · 分",
    "work_profile_label": "アシスタントのプロフィール",
    "gaming_specs": "ゲーム用PC仕様",
    "license_summary": "プロジェクトのコードと同梱ロゴはMITライセンスです。追加ツールや外部サービスにはそれぞれの利用条件が適用されます。プロジェクト名とロゴは本プロジェクトを示すものです。",
    "export_chat": "会話を書き出す", "clear_chat": "新しい会話",
    "clear_chat_title": "新しい会話を始めますか？",
    "clear_chat_body": "この端末の現在の会話とAIコンテキストを消去します。オンラインサービスに送信済みのデータや保存した記憶は削除されません。続けますか？",
    "help_hint": "コマンドは help。Ctrl+L で入力欄へ、Ctrl+Enter で送信。",
    "tools": "操作", "computer_info": "コンピューター情報",
    "online_tools": "オンライン機能", "online_tools_hint": "オンラインモード中のみインターネットを使用します。",
    "online_tools_locked": "これらの機能を使うにはオンラインモードを有効にしてください。",
    "web_search": "ウェブ検索", "online_weather": "都市の天気", "online_ai": "オンラインAIに質問",
    "ai_question": "AIへの質問", "search_query": "検索キーワード", "city_label": "都市",
    "system_status": "システム状態", "computer_specs": "PC仕様",
    "security_check": "読み取り専用のセキュリティ確認",
}
for _key, _translation in _JAPANESE_UI.items():
    if _key in LOCAL_UI_TEXT:
        LOCAL_UI_TEXT[_key]["ja"] = _translation

COLORS = {
    "background": "#0b1115",
    "panel": "#121a20",
    "panel_light": "#1b272e",
    "border": "#2a3940",
    "text": "#e9f1f1",
    "muted": "#9aabad",
    "accent": "#7bd3bd",
    "accent_hover": "#9be4d0",
}

THEMES = {
    "Dark": dict(COLORS),
    "Light": {
        "background": "#f2f0ec", "panel": "#faf8f4", "panel_light": "#eeece7",
        "border": "#d8d4cc", "text": "#34343a", "muted": "#686873",
        "accent": "#367b7e", "accent_hover": "#4d8d90",
    },
    "Ocean": {
        "background": "#071b2b", "panel": "#0b2a40", "panel_light": "#123b55",
        "border": "#24506a", "text": "#e1f5ff", "muted": "#91b7cb",
        "accent": "#43c6e8", "accent_hover": "#71dcf4",
    },
    "Forest": {
        "background": "#101b18", "panel": "#1b2b24", "panel_light": "#263b31",
        "border": "#3a5547", "text": "#edf7ef", "muted": "#a4b9aa",
        "accent": "#74d49a", "accent_hover": "#93e8b3",
    },
    "SOC Blue": {
        "background": "#050a16", "panel": "#0b1425", "panel_light": "#101f36",
        "border": "#24466d", "text": "#e8f1ff", "muted": "#8fa7c6",
        "accent": "#36a3ff", "accent_hover": "#76c2ff",
    },
    "Terminal": {
        "background": "#070d09", "panel": "#0d1710", "panel_light": "#14251a",
        "border": "#294630", "text": "#e5ffe9", "muted": "#91b49a",
        "accent": "#42e879", "accent_hover": "#79ff9d",
    },
    "Red Team": {
        "background": "#10090d", "panel": "#1d1118", "panel_light": "#2d1723",
        "border": "#503042", "text": "#fff0f3", "muted": "#c4a1ad",
        "accent": "#ff526b", "accent_hover": "#ff8798",
    },
    "Graphite": {
        "background": "#111318", "panel": "#191c22", "panel_light": "#232831",
        "border": "#343b47", "text": "#f0f1f4", "muted": "#a1a8b3",
        "accent": "#97a9c5", "accent_hover": "#bbcce4",
    },
    "Arctic": {
        "background": "#e9edef", "panel": "#f4f6f5", "panel_light": "#e6ebeb",
        "border": "#cbd3d5", "text": "#2d3a40", "muted": "#64747a",
        "accent": "#527b91", "accent_hover": "#698da0",
    },
    "Sakura": {
        "background": "#f7f1f5", "panel": "#fffafd", "panel_light": "#f1e5ec",
        "border": "#ddc3d2", "text": "#30232b", "muted": "#765e6c",
        "accent": "#d64f83", "accent_hover": "#ed78a2",
    },
}


def _toggle_fullscreen(root: tk.Misc, _event: tk.Event | None = None) -> str:
    root.attributes("-fullscreen", not bool(root.attributes("-fullscreen")))
    return "break"


def _enable_fullscreen(root: tk.Misc) -> None:
    root.attributes("-fullscreen", True)
    root.bind("<F11>", lambda event: _toggle_fullscreen(root, event), add="+")
    root.bind("<Escape>", lambda event: _toggle_fullscreen(root, event), add="+")


def _rounded_button_image(root: tk.Misc, color: str) -> tk.PhotoImage:
    image = tk.PhotoImage(master=root, width=20, height=20)
    radius = 6
    for y in range(20):
        distance = radius - y - 0.5 if y < radius else y - (20 - radius) + 0.5
        inset = math.ceil(radius - math.sqrt(radius ** 2 - distance ** 2)) if y < radius or y >= 20 - radius else 0
        if inset < 10:
            image.put(color, to=(inset, y, 20 - inset, y + 1))
    return image


def _round_button_corners(style: ttk.Style, owner: object, root: tk.Misc) -> None:
    button_layout = [
        ("Button.border", {
            "sticky": "nswe",
            "children": [
                ("Button.focus", {
                    "sticky": "nswe",
                    "children": [
                        ("Button.padding", {
                            "sticky": "nswe",
                            "children": [("Button.label", {"sticky": "nswe"})],
                        }),
                    ],
                }),
            ],
        }),
    ]
    palettes = {
        "Accent.TButton": (COLORS["accent"], COLORS["accent_hover"], COLORS["border"]),
        "Quiet.TButton": (COLORS["panel_light"], COLORS["border"], COLORS["panel"]),
        "Launch.TButton": (COLORS["panel_light"], COLORS["border"], COLORS["panel"]),
        "Section.TButton": (COLORS["panel"], COLORS["panel_light"], COLORS["panel"]),
    }
    images: list[tk.PhotoImage] = []
    for style_name, (normal_color, active_color, disabled_color) in palettes.items():
        normal = _rounded_button_image(root, normal_color)
        active = _rounded_button_image(root, active_color)
        disabled = _rounded_button_image(root, disabled_color)
        images.extend((normal, active, disabled))
        element_name = f"{style_name.replace('.', '_')}.rounded"
        style.element_create(
            element_name, "image", normal,
            ("active", active), ("pressed", active), ("disabled", disabled),
            border=(6, 6), sticky="nsew",
        )
        layout = [
            (element_name, {
                **button_layout[0][1],
                "children": button_layout[0][1]["children"],
            }),
        ]
        style.layout(style_name, layout)
    setattr(owner, "_rounded_button_images", images)


class RecentCommandMixin:
    RECENT_COMMAND_LIMIT = 10

    def _init_recent_commands(self) -> None:
        saved_recent = self.preferences.get("recent_commands", [])
        seen: set[str] = set()
        normalized: list[str] = []
        if isinstance(saved_recent, list):
            for command in saved_recent:
                if not isinstance(command, str):
                    continue
                command = command.strip()
                key = command.casefold()
                if command and key not in seen:
                    seen.add(key)
                    normalized.append(command)
                if len(normalized) == self.RECENT_COMMAND_LIMIT:
                    break
        self._recent_commands = normalized
        self._recent_command_cursor = -1

    def _remember_command(self, command: str) -> None:
        command = command.strip()
        if not command:
            return
        key = command.casefold()
        self._recent_commands = [
            item for item in self._recent_commands
            if item.strip().casefold() != key
        ]
        self._recent_commands.insert(0, command)
        self._recent_commands = self._recent_commands[:self.RECENT_COMMAND_LIMIT]
        self._recent_command_cursor = -1
        self.preferences["recent_commands"] = list(self._recent_commands)
        try:
            preferences.save(self.preferences)
        except OSError as exc:
            log.warning("Could not save recent commands (%s)", type(exc).__name__)
        self._refresh_recent_commands()

    def _clear_recent_commands(self) -> None:
        self._recent_commands.clear()
        self._recent_command_cursor = -1
        self.preferences["recent_commands"] = []
        try:
            preferences.save(self.preferences)
        except OSError as exc:
            log.warning("Could not clear recent commands (%s)", type(exc).__name__)
        self._refresh_recent_commands()

    def _refresh_recent_commands(self) -> None:
        if not hasattr(self, "_recent_commands_list"):
            return
        self._recent_commands_list.delete(0, "end")
        for command in self._recent_commands:
            self._recent_commands_list.insert("end", command)
        if hasattr(self, "_clear_recent_button"):
            self._clear_recent_button.configure(
                state="normal" if self._recent_commands else "disabled",
            )

    def _build_recent_commands_panel(self, parent: tk.Misc) -> None:
        header = ttk.Frame(parent, style="Panel.TFrame")
        header.pack(fill="x", pady=(10, 4))
        ttk.Label(
            header, text="Recent commands", style="Muted.TLabel",
            font=("TkDefaultFont", 8, "bold"),
        ).pack(side="left")
        self._clear_recent_button = ttk.Button(
            header, text="Clear", style="Quiet.TButton",
            command=self._clear_recent_commands,
        )
        self._clear_recent_button.pack(side="right")

        recent_frame = ttk.Frame(parent, style="Panel.TFrame")
        recent_frame.pack(fill="x", pady=(0, 6))
        recent_frame.columnconfigure(0, weight=1)
        self._recent_commands_list = tk.Listbox(
            recent_frame, height=5, activestyle="dotbox", relief="flat",
            background=COLORS["panel_light"], foreground=COLORS["text"],
            selectbackground=COLORS["accent"], selectforeground="#06141c",
            highlightthickness=1, highlightbackground=COLORS["border"],
            font=("TkDefaultFont", max(8, round(9 * getattr(self, "_text_scale", lambda: 1.0)()))),
        )
        recent_scroll = ttk.Scrollbar(
            recent_frame, orient="vertical", command=self._recent_commands_list.yview,
        )
        self._recent_commands_list.configure(yscrollcommand=recent_scroll.set)
        self._recent_commands_list.grid(row=0, column=0, sticky="ew")
        recent_scroll.grid(row=0, column=1, sticky="ns")
        self._recent_commands_list.bind("<Double-1>", self._repeat_recent_command)
        self._recent_commands_list.bind("<Return>", self._repeat_recent_command)
        self._refresh_recent_commands()

    def _repeat_recent_command(self, _event: tk.Event) -> str:
        selection = self._recent_commands_list.curselection()
        if not selection:
            return "break"
        command = self._recent_commands_list.get(selection[0])
        self._send_text(command)
        return "break"

    def _bind_command_entry_history(self, entry: ttk.Entry, value: tk.StringVar) -> None:
        def navigate(event: tk.Event) -> str:
            if not self._recent_commands:
                return "break"
            if event.keysym == "Up":
                self._recent_command_cursor = min(
                    len(self._recent_commands) - 1,
                    self._recent_command_cursor + 1,
                )
            elif event.keysym == "Down":
                self._recent_command_cursor -= 1
                if self._recent_command_cursor < 0:
                    value.set("")
                    return "break"
            else:
                self._recent_command_cursor = -1
                return "break" if event.keysym in {"Return", "KP_Enter"} else None
            value.set(self._recent_commands[self._recent_command_cursor])
            entry.icursor("end")
            return "break"

        entry.bind("<KeyPress-Up>", navigate)
        entry.bind("<KeyPress-Down>", navigate)
        entry.bind("<KeyPress>", lambda event: (
            setattr(self, "_recent_command_cursor", -1)
            if event.keysym not in {"Up", "Down", "Return", "KP_Enter"}
            else None
        ))


class JarvisApp(RecentCommandMixin):

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.preferences = preferences.load()
        self._init_recent_commands()
        self.users = auth.load_users()
        self.recovery_records = auth.load_recovery_records()
        self.current_user: auth.User | None = None
        self.session: Session | None = None
        self._events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="jarvis")
        self._busy = False
        self._fields: dict[str, ttk.Entry] = {}
        self._chat_messages: list[tuple[str, str, str]] = []
        self._language_picker_widget: ttk.Combobox | None = None
        self._monitor = SystemMonitor()
        self._monitor_timer: str | None = None
        self._monitor_error_logged = False
        self._monitor_sample_count = 0
        self._event_poll_timer: str | None = None
        self._speech_enabled = False
        self._speech_generation = 0
        self._speech_button: ttk.Button | None = None
        self._language_var = tk.StringVar(value=self._language_label("en"))
        self._brand_mark, self._brand_hero, self._brand_compact = _load_brand_images(
            root, COLORS["text"], COLORS["accent"],
        )

        config.setup_logging()
        self.root.title(PRODUCT_TITLE)
        self.root.geometry("1180x800")
        self.root.minsize(760, 580)
        self.root.configure(bg=COLORS["background"])
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._configure_styles()
        self.show_auth("login")
        self._event_poll_timer = self.root.after(100, self._poll_events)

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            "TFrame", background=COLORS["background"],
        )
        style.configure(
            "Panel.TFrame", background=COLORS["panel"],
        )
        style.configure(
            "Metric.TFrame", background=COLORS["panel_light"],
        )
        style.configure(
            "TLabel", background=COLORS["background"], foreground=COLORS["text"],
            font=("TkDefaultFont", 10),
        )
        style.configure(
            "TNotebook", background=COLORS["panel"], borderwidth=0,
            tabmargins=(0, 0, 0, 0),
        )
        style.configure(
            "TNotebook.Tab", background=COLORS["panel_light"],
            foreground=COLORS["muted"], padding=(14, 9), borderwidth=0,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", COLORS["accent"]), ("active", COLORS["border"])],
            foreground=[("selected", COLORS["background"]), ("active", COLORS["text"])],
        )
        style.configure(
            "TCheckbutton", background=COLORS["panel"], foreground=COLORS["text"],
            padding=(2, 5),
        )
        style.map(
            "TCheckbutton",
            background=[("active", COLORS["panel"])],
            foreground=[("disabled", COLORS["muted"])],
        )
        style.configure(
            "TScale", background=COLORS["panel"], troughcolor=COLORS["border"],
        )
        style.configure(
            "TSeparator", background=COLORS["border"],
        )
        style.configure(
            "Panel.TLabel", background=COLORS["panel"], foreground=COLORS["text"],
        )
        style.configure(
            "Muted.TLabel", background=COLORS["panel"], foreground=COLORS["muted"],
        )
        style.configure(
            "Metric.TLabel", background=COLORS["panel_light"], foreground=COLORS["text"],
        )
        style.configure(
            "MetricMuted.TLabel", background=COLORS["panel_light"],
            foreground=COLORS["muted"],
        )
        style.configure(
            "Title.TLabel", background=COLORS["background"], foreground=COLORS["text"],
            font=("TkDefaultFont", 25, "bold"),
        )
        style.configure(
            "Subtitle.TLabel", background=COLORS["background"], foreground=COLORS["muted"],
        )
        style.configure(
            "TEntry", fieldbackground=COLORS["panel_light"], foreground=COLORS["text"],
            insertcolor=COLORS["text"], bordercolor=COLORS["border"],
            lightcolor=COLORS["border"], darkcolor=COLORS["border"], padding=9,
        )
        style.map("TEntry", bordercolor=[("focus", COLORS["accent"])])
        style.configure(
            "TCombobox", fieldbackground=COLORS["panel_light"],
            background=COLORS["panel_light"], foreground=COLORS["text"],
            arrowcolor=COLORS["text"], padding=7,
        )
        style.map(
            "TCombobox", fieldbackground=[("readonly", COLORS["panel_light"])],
            selectbackground=[("readonly", COLORS["panel_light"])],
            selectforeground=[("readonly", COLORS["text"])],
            bordercolor=[("focus", COLORS["accent"])],
        )
        style.configure(
            "Accent.TButton", background=COLORS["accent"], foreground="#06141c",
            font=("TkDefaultFont", 10, "bold"), padding=(16, 10), borderwidth=0,
        )
        style.map(
            "Accent.TButton",
            background=[("active", COLORS["accent_hover"]), ("disabled", COLORS["border"])],
            foreground=[("disabled", COLORS["muted"])],
        )
        style.configure(
            "Quiet.TButton", background=COLORS["panel_light"], foreground=COLORS["text"],
            padding=(12, 8), borderwidth=0,
        )
        style.map("Quiet.TButton", background=[("active", COLORS["border"])])
        style.configure(
            "Launch.TButton", background=COLORS["panel_light"],
            foreground=COLORS["text"], padding=(12, 10), borderwidth=0,
            font=("TkDefaultFont", 10, "bold"),
        )
        style.map(
            "Launch.TButton", background=[("active", COLORS["border"])],
            foreground=[("active", COLORS["accent"])],
        )
        style.configure(
            "Section.TButton", background=COLORS["panel"],
            foreground=COLORS["accent"], anchor="w", padding=(6, 8), borderwidth=0,
            font=("TkDefaultFont", 9, "bold"),
        )
        style.map("Section.TButton", background=[("active", COLORS["panel_light"])])
        style.configure(
            "TScrollbar", background=COLORS["panel_light"],
            troughcolor=COLORS["panel"], bordercolor=COLORS["panel"],
            arrowcolor=COLORS["muted"],
        )
        _round_button_corners(style, self, self.root)
        style.configure(
            "Monitor.Horizontal.TProgressbar", troughcolor=COLORS["border"],
            background=COLORS["accent"], bordercolor=COLORS["panel_light"],
            lightcolor=COLORS["accent"], darkcolor=COLORS["accent"],
        )
        style.configure(
            "TScrollbar", background=COLORS["panel_light"],
            troughcolor=COLORS["panel"], bordercolor=COLORS["panel"],
            arrowcolor=COLORS["muted"],
        )

    def _language_label(self, code: str) -> str:
        if code not in LANGUAGE_NAMES:
            code = "en"
        return f"{code} — {LANGUAGE_NAMES[code]}"

    def _ui(self, key: str, **values: object) -> str:
        text = UI_TEXT[key].get(get_lang(), UI_TEXT[key]["en"])
        return text.format(**values) if values else text

    def _message(self, key: str, **values: object) -> str:
        if key in UI_TEXT:
            return self._ui(key, **values)
        return t(key, **values)

    def _clear(self) -> None:
        for child in self.root.winfo_children():
            child.destroy()

    def _language_picker(self, parent: ttk.Frame) -> ttk.Combobox:
        picker = ttk.Combobox(
            parent,
            textvariable=self._language_var,
            values=[self._language_label(code) for code in SUPPORTED],
            state="readonly",
            width=22,
        )
        picker.bind("<<ComboboxSelected>>", self._language_changed)
        return picker

    def _language_changed(self, _event: tk.Event | None = None) -> None:
        code = self._language_var.get().split(" — ", maxsplit=1)[0]
        if code not in SUPPORTED:
            code = "en"
            self._language_var.set(self._language_label(code))
        if self.current_user is None:
            set_lang(code)
            saved_values = {key: entry.get() for key, entry in self._fields.items()}
            mode = self._auth_mode
            self.show_auth(mode)
            for key, value in saved_values.items():
                if key in self._fields:
                    self._fields[key].insert(0, value)
            return
        previous = self.current_user.lang
        self.current_user.lang = code
        try:
            auth.save_users(self.users)
        except OSError as exc:
            self.current_user.lang = previous
            self._language_var.set(self._language_label(previous))
            set_lang(previous)
            log.exception("Could not save the selected B.U.T.L.E.R. language")
            messagebox.showerror(self._ui("error_title"), str(exc), parent=self.root)
            return
        set_lang(code)
        if self.session is not None and self.current_user is not None:
            user, session = self.current_user, self.session
            messages = list(self._chat_messages)
            old_speaker = session.speaker
            old_speaker.close()
            session.speaker = self._new_speaker(self._speech_enabled, code)
            self._open_chat(user, session=session, messages=messages)
        self._set_status(self._ui("language_saved"))

    def show_auth(self, mode: str) -> None:
        self.current_user = None
        self._auth_mode = mode
        self._fields = {}
        self._clear()

        page = ttk.Frame(self.root, padding=(32, 24))
        page.pack(fill="both", expand=True)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=1)

        brand = ttk.Frame(page)
        brand.grid(row=0, column=0, sticky="ew", pady=(8, 24))
        logo = self._brand_hero if mode == "login" else self._brand_compact
        if logo is not None:
            ttk.Label(brand, image=logo).pack(anchor="center", pady=(0, 2))
        ttk.Label(
            brand, text="B.U.T.L.E.R.", style="Title.TLabel",
            font=("TkDefaultFont", 23, "bold"),
        ).pack(anchor="center")
        ttk.Label(
            brand, text=f"VANILLA EDITION  {DISPLAY_VERSION}",
            style="Subtitle.TLabel", font=("TkDefaultFont", 8, "bold"),
        ).pack(anchor="center", pady=(2, 0))
        ttk.Label(
            brand, text=self._ui("tagline"),
            style="Subtitle.TLabel",
        ).pack(anchor="center", pady=(5, 0))

        card = ttk.Frame(page, style="Panel.TFrame", padding=(34, 30))
        card.grid(row=1, column=0, sticky="n", ipadx=5)
        card.columnconfigure(0, weight=1)
        ttk.Label(
            card, text=self._ui("language"), style="Muted.TLabel",
        ).grid(row=0, column=0, sticky="w")
        self._language_picker(card).grid(row=1, column=0, sticky="ew", pady=(6, 18))

        tabs = ttk.Frame(card, style="Panel.TFrame")
        tabs.grid(row=2, column=0, sticky="ew", pady=(0, 17))
        for key, target in (
            ("sign_in_tab", "login"), ("create_tab", "register"),
            ("restore_tab", "recover"),
        ):
            style = "Accent.TButton" if mode == target else "Quiet.TButton"
            ttk.Button(
                tabs, text=self._ui(key), style=style,
                command=lambda selected=target: self.show_auth(selected),
            ).pack(side="left", expand=True, fill="x", padx=3)

        form = ttk.Frame(card, style="Panel.TFrame")
        form.grid(row=3, column=0, sticky="ew")
        form.columnconfigure(0, weight=1)
        if mode == "login":
            ttk.Label(form, text=self._ui("welcome_back"), font=("TkDefaultFont", 16, "bold"),
                      style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 12))
            self._add_field(form, self._ui("username"), "name", row=1)
            self._add_field(form, self._message("pw"), "password", row=2, secret=True)
            self._action_button(form, self._ui("sign_in_tab"), self._login, row=3)
        elif mode == "register":
            ttk.Label(form, text=self._ui("create_heading"), font=("TkDefaultFont", 16, "bold"),
                      style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 12))
            for row, (label_key, key, secret) in enumerate((
                ("name", "name", False), ("age", "age", False),
                ("location", "location", False), ("ip", "ip", False),
                ("port", "port", False), ("pw", "password", True),
                ("confirm_password", "confirm", True),
            ), start=1):
                self._add_field(form, self._message(label_key), key, row, secret)
            self._action_button(form, self._ui("create_tab"), self._register, row=8)
        else:
            ttk.Label(form, text=self._ui("restore_heading"), font=("TkDefaultFont", 16, "bold"),
                      style="Panel.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 7))
            ttk.Label(
                form, text=self._ui("restore_hint"),
                style="Muted.TLabel", wraplength=410,
            ).grid(row=1, column=0, sticky="w", pady=(0, 12))
            self._add_field(form, self._ui("original_username"), "name", row=2)
            self._add_field(form, self._ui("original_password"), "password", row=3, secret=True)
            self._action_button(form, self._ui("verify_continue"), self._verify_recovery, row=4)

        ttk.Label(
            card,
            text=self._ui("password_privacy"),
            style="Muted.TLabel", wraplength=420,
        ).grid(row=4, column=0, sticky="w", pady=(19, 0))

    def _add_field(
        self, parent: ttk.Frame, label: str, key: str, row: int, secret: bool = False,
    ) -> ttk.Entry:
        field_frame = ttk.Frame(parent, style="Panel.TFrame")
        field_frame.grid(row=row, column=0, sticky="ew", pady=5)
        field_frame.columnconfigure(0, weight=1)
        ttk.Label(field_frame, text=label, style="Panel.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 5),
        )
        entry = ttk.Entry(field_frame, show="•" if secret else "")
        entry.grid(row=1, column=0, sticky="ew")
        self._fields[key] = entry
        return entry

    def _action_button(
        self, parent: ttk.Frame, label: str, command: Callable[[], None], row: int,
    ) -> None:
        ttk.Button(
            parent, text=label, style="Accent.TButton", command=command,
        ).grid(row=row, column=0, sticky="ew", pady=(15, 2))

    def _value(self, key: str) -> str:
        return self._fields[key].get()

    def _login(self) -> None:
        name, password = self._value("name").strip(), self._value("password")
        if not name or not password:
            messagebox.showwarning(
                self._ui("warning_title"), self._ui("enter_credentials"), parent=self.root,
            )
            return
        key = name.lower()
        user_before = self.users.get(key)
        try:
            user = auth.authenticate(self.users, self.recovery_records, name, password)
            auth.save_users(self.users)
            auth.save_recovery_records(self.recovery_records)
        except (OSError, ValueError) as exc:
            log.exception("Sign in failed")
            messagebox.showerror(self._ui("error_title"), str(exc), parent=self.root)
            return
        if user is not None:
            self._language_var.set(self._language_label(user.lang))
            set_lang(user.lang)
            self._open_chat(user)
            return
        if user_before is not None and key not in self.users:
            record = self.recovery_records.get(key)
            if record and record.recoverable:
                messagebox.showwarning(
                    self._ui("warning_title"),
                    self._ui("account_deleted_recoverable"),
                    parent=self.root,
                )
                self.show_auth("recover")
            else:
                messagebox.showerror(
                    self._ui("error_title"), self._ui("account_deleted_forever"),
                    parent=self.root,
                )
            return
        failures = user_before.failed if user_before else 0
        remaining = max(0, config.MAX_ATTEMPTS - failures)
        messagebox.showerror(
            self._ui("error_title"), self._ui("attempts_remaining", left=remaining),
            parent=self.root,
        )
        if user_before and failures == config.MAX_ATTEMPTS - 1:
            messagebox.showwarning(
                self._ui("warning_title"), self._ui("last_login_attempt"),
                parent=self.root,
            )

    def _register(self) -> None:
        name = self._value("name").strip()
        age_text = self._value("age").strip()
        location = self._value("location").strip()
        ip = self._value("ip").strip()
        port_text = self._value("port").strip()
        password = self._value("password")
        if err := auth.validate_name(name):
            messagebox.showerror(self._ui("error_title"), self._message(err), parent=self.root)
            return
        if name.lower() in self.users or name.lower() in self.recovery_records:
            messagebox.showerror(
                self._ui("error_title"), self._message("exists"), parent=self.root,
            )
            return
        if not age_text.isdigit():
            messagebox.showerror(
                self._ui("error_title"), self._message("age_num"), parent=self.root,
            )
            return
        age = int(age_text)
        if age < config.MIN_AGE:
            messagebox.showerror(
                self._ui("error_title"), self._message("underage"), parent=self.root,
            )
            return
        if not location:
            messagebox.showerror(
                self._ui("error_title"), self._ui("enter_location"), parent=self.root,
            )
            return
        if err := auth.validate_ip(ip):
            messagebox.showerror(self._ui("error_title"), self._message(err), parent=self.root)
            return
        if err := auth.validate_port(port_text):
            messagebox.showerror(self._ui("error_title"), self._message(err), parent=self.root)
            return
        port = int(port_text)
        if not auth.port_is_free(port):
            messagebox.showerror(
                self._ui("error_title"), self._message("port_busy", p=port), parent=self.root,
            )
            return
        if err := auth.password_error(password):
            messagebox.showerror(self._ui("error_title"), self._message(err), parent=self.root)
            return
        if self._value("confirm") != password:
            messagebox.showerror(
                self._ui("error_title"), self._message("pw_mismatch"), parent=self.root,
            )
            return
        code = self._language_var.get().split(" — ", maxsplit=1)[0]
        try:
            user = auth.create_user(
                self.users, name, age, location, ip, port, password, code,
                self.recovery_records,
            )
            auth.save_users(self.users)
        except (auth.UserExists, auth.Underage, OSError, ValueError) as exc:
            log.exception("Could not create the B.U.T.L.E.R. account")
            messagebox.showerror(self._ui("error_title"), str(exc), parent=self.root)
            return
        messagebox.showinfo(
            self._ui("success_title"), self._message("registered", n=user.name),
            parent=self.root,
        )
        self.show_auth("login")

    def _verify_recovery(self) -> None:
        name, password = self._value("name").strip(), self._value("password")
        if not name or not password:
            messagebox.showwarning(
                self._ui("warning_title"), self._ui("enter_recovery"), parent=self.root,
            )
            return
        try:
            record = auth.authenticate_deleted_account(
                self.recovery_records, name, password,
            )
            auth.save_recovery_records(self.recovery_records)
        except (OSError, ValueError) as exc:
            log.exception("Account recovery verification failed")
            messagebox.showerror(self._ui("error_title"), str(exc), parent=self.root)
            return
        if record is None:
            saved = self.recovery_records.get(name.lower())
            if saved is not None and not saved.recoverable:
                messagebox.showerror(
                    self._ui("error_title"), self._ui("account_deleted_forever"),
                    parent=self.root,
                )
            else:
                remaining = max(0, config.MAX_ATTEMPTS - (saved.failed if saved else 0))
                messagebox.showerror(
                    self._ui("error_title"),
                    self._ui("recovery_attempts_remaining", left=remaining),
                    parent=self.root,
                )
                if saved and saved.failed == config.MAX_ATTEMPTS - 1:
                    messagebox.showwarning(
                        self._ui("warning_title"), self._ui("last_recovery_attempt"),
                        parent=self.root,
                    )
            return
        self._render_recovery_profile(record)

    def _render_recovery_profile(self, record: auth.RecoveryRecord) -> None:
        self._clear()
        page = ttk.Frame(self.root, padding=36)
        page.pack(fill="both", expand=True)
        page.columnconfigure(0, weight=1)
        card = ttk.Frame(page, style="Panel.TFrame", padding=30)
        card.pack(anchor="center", pady=25)
        card.columnconfigure(0, weight=1)
        ttk.Label(card, text=self._ui("profile_heading"),
                  font=("TkDefaultFont", 17, "bold"), style="Panel.TLabel").grid(
                      row=0, column=0, sticky="w", pady=(0, 6),
                  )
        ttk.Label(card, text=self._ui("restoring_account", name=record.name),
                  style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(0, 12))
        self._fields = {}
        for row, (label_key, key) in enumerate((
            ("age", "age"), ("location", "location"),
            ("ip", "ip"), ("port", "port"),
        ), start=2):
            self._add_field(card, self._message(label_key), key, row)
        ttk.Button(
            card, text=self._ui("restore_tab"), style="Accent.TButton",
            command=lambda: self._complete_recovery(record),
        ).grid(row=6, column=0, sticky="ew", pady=(14, 0))

    def _complete_recovery(self, record: auth.RecoveryRecord) -> None:
        age_text = self._value("age").strip()
        location, ip = self._value("location").strip(), self._value("ip").strip()
        port_text = self._value("port").strip()
        if not age_text.isdigit():
            messagebox.showerror(
                self._ui("error_title"), self._message("age_num"), parent=self.root,
            )
            return
        age = int(age_text)
        if age < config.MIN_AGE:
            messagebox.showerror(
                self._ui("error_title"), self._message("underage"), parent=self.root,
            )
            return
        if not location:
            messagebox.showerror(
                self._ui("error_title"), self._ui("enter_location"), parent=self.root,
            )
            return
        if err := auth.validate_ip(ip):
            messagebox.showerror(self._ui("error_title"), self._message(err), parent=self.root)
            return
        if err := auth.validate_port(port_text):
            messagebox.showerror(self._ui("error_title"), self._message(err), parent=self.root)
            return
        port = int(port_text)
        if not auth.port_is_free(port):
            messagebox.showerror(
                self._ui("error_title"), self._message("port_busy", p=port), parent=self.root,
            )
            return
        code = self._language_var.get().split(" — ", maxsplit=1)[0]
        try:
            user = auth.resurrect_account(
                self.users, self.recovery_records, record, age, location, ip, port, code,
            )
            auth.save_users(self.users)
            auth.save_recovery_records(self.recovery_records)
        except (auth.UserExists, auth.Underage, OSError, ValueError) as exc:
            log.exception("Could not restore the B.U.T.L.E.R. account")
            messagebox.showerror(self._ui("error_title"), str(exc), parent=self.root)
            return
        messagebox.showinfo(
            self._ui("success_title"), self._message("account_resurrected", n=user.name),
            parent=self.root,
        )
        self._language_var.set(self._language_label(user.lang))
        set_lang(user.lang)
        self._open_chat(user)

    def _open_chat(
        self,
        user: auth.User,
        session: Session | None = None,
        messages: list[tuple[str, str, str]] | None = None,
    ) -> None:
        self._cancel_monitor_timer()
        self.current_user = user
        self.session = session or Session(user, Speaker(enabled=False, lang=user.lang))
        self._clear()

        shell = ttk.Frame(self.root, padding=20)
        shell.pack(fill="both", expand=True)
        shell.rowconfigure(2, weight=1)
        shell.columnconfigure(1, weight=1)

        header = ttk.Frame(shell, style="Panel.TFrame", padding=(20, 14))
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        if self._brand_mark is not None:
            ttk.Label(header, image=self._brand_mark, style="Panel.TLabel").pack(
                side="left", padx=(0, 9),
            )
        ttk.Label(header, text="B.U.T.L.E.R.", font=("TkDefaultFont", 17, "bold"),
                  style="Panel.TLabel").pack(side="left")
        ttk.Label(
            header, text=f"  {self._ui('online', name=user.name)}",
            style="Muted.TLabel",
        ).pack(
            side="left", padx=(8, 0),
        )
        self._language_picker_widget = self._language_picker(header)
        self._language_picker_widget.pack(side="right", padx=(10, 0))
        self._new_chat_button = ttk.Button(
            header, text=self._ui("new_chat"), style="Quiet.TButton",
            command=self._new_chat,
        )
        self._new_chat_button.pack(side="right", padx=(0, 8))
        self._logout_button = ttk.Button(
            header, text=self._ui("logout"), style="Quiet.TButton", command=self._logout,
        )
        self._logout_button.pack(side="right")

        self._create_monitor_panel(shell)

        sidebar = ttk.Frame(shell, style="Panel.TFrame", padding=16)
        sidebar.grid(row=2, column=0, sticky="nsw", padx=(0, 12))
        ttk.Label(sidebar, text=self._ui("sidebar_title"), style="Muted.TLabel",
                  font=("TkDefaultFont", 9, "bold")).pack(anchor="w", pady=(2, 12))
        ttk.Label(
            sidebar, text=self._ui("sidebar_hint"),
            style="Panel.TLabel", wraplength=175, justify="left",
        ).pack(anchor="w", pady=(0, 16))
        for label_key, prompt_key in (
            ("quick_help", "help"), ("quick_time", "time"),
            ("quick_profile", "profile"), ("quick_status", "status"),
        ):
            ttk.Button(
                sidebar, text=self._message(label_key), style="Quiet.TButton",
                command=lambda key=prompt_key: self._send_text(self._quick_prompt(key)),
            ).pack(fill="x", pady=4)
        self._build_recent_commands_panel(sidebar)
        ttk.Separator(sidebar).pack(fill="x", pady=17)
        ttk.Label(sidebar, text=self._ui("privacy_title"), style="Muted.TLabel",
                  font=("TkDefaultFont", 9, "bold")).pack(anchor="w", pady=(0, 6))
        ttk.Label(
            sidebar,
            text=self._ui("privacy_detail"),
            style="Muted.TLabel", wraplength=175, justify="left",
        ).pack(anchor="w")

        conversation = ttk.Frame(shell, style="Panel.TFrame", padding=16)
        conversation.grid(row=2, column=1, sticky="nsew")
        conversation.rowconfigure(0, weight=1)
        conversation.columnconfigure(0, weight=1)
        self._chat = tk.Text(
            conversation, wrap="word", state="disabled", relief="flat",
            background=COLORS["panel"], foreground=COLORS["text"],
            insertbackground=COLORS["text"], padx=10, pady=10,
            font=("TkDefaultFont", 11), spacing1=3, spacing3=8,
        )
        scroll = ttk.Scrollbar(conversation, command=self._chat.yview)
        self._chat.configure(yscrollcommand=scroll.set)
        self._chat.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self._chat.tag_configure("assistant", foreground=COLORS["accent"],
                                 font=("TkDefaultFont", 10, "bold"))
        self._chat.tag_configure("user", foreground="#a5b4fc",
                                 font=("TkDefaultFont", 10, "bold"))
        self._chat.tag_configure("body", foreground=COLORS["text"])
        self._chat_messages = []
        if messages is None:
            self._append_message("assistant", t("online", n=user.name), "assistant")
            self._append_message("assistant", t("help"), "body")
        else:
            for speaker, text, tag in messages:
                self._append_message(speaker, text, tag)

        composer = ttk.Frame(conversation, style="Panel.TFrame")
        composer.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        composer.columnconfigure(0, weight=1)
        self._message_var = tk.StringVar()
        self._message_entry = ttk.Entry(composer, textvariable=self._message_var)
        self._message_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self._message_entry.bind("<Return>", self._on_return)
        self._bind_command_entry_history(self._message_entry, self._message_var)
        self._speech_button = ttk.Button(
            composer,
            text=self._ui("voice_speak_on" if self._speech_enabled else "voice_speak_off"),
            style="Quiet.TButton",
            command=self._toggle_speech,
        )
        self._speech_button.grid(row=0, column=1, padx=(0, 8))
        self._voice_button = ttk.Button(
            composer, text=self._ui("voice"), style="Quiet.TButton", command=self._listen,
        )
        self._voice_button.grid(row=0, column=2, padx=(0, 8))
        ttk.Button(
            composer, text=self._ui("send"), style="Accent.TButton", command=self._send,
        ).grid(row=0, column=3)
        self._status_var = tk.StringVar(value=self._ui("ready"))
        ttk.Label(conversation, textvariable=self._status_var,
                  style="Muted.TLabel").grid(row=2, column=0, columnspan=2,
                                             sticky="w", pady=(8, 0))
        self._message_entry.focus_set()
        self._refresh_monitor()

    def _create_monitor_panel(self, parent: ttk.Frame) -> None:
        panel = ttk.Frame(parent, style="Panel.TFrame", padding=(14, 10))
        panel.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        for column in range(4):
            panel.columnconfigure(column, weight=1, uniform="monitor")

        ttk.Label(
            panel, text=self._ui("monitor_title"), style="Muted.TLabel",
            font=("TkDefaultFont", 9, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))
        self._monitor_uptime_var = tk.StringVar()
        ttk.Label(
            panel, textvariable=self._monitor_uptime_var, style="Muted.TLabel",
        ).grid(row=0, column=1, columnspan=3, sticky="e", pady=(0, 8))

        self._monitor_value_labels: dict[str, ttk.Label] = {}
        self._monitor_detail_labels: dict[str, ttk.Label] = {}
        self._monitor_bars: dict[str, ttk.Progressbar] = {}
        self._monitor_cards: dict[str, ttk.Frame] = {}
        self._monitor_compact = False
        for column, key in enumerate(("cpu", "memory", "storage", "network")):
            card = ttk.Frame(panel, style="Metric.TFrame", padding=(10, 8))
            self._monitor_cards[key] = card
            card.grid(
                row=1, column=column, sticky="nsew",
                padx=(0 if column == 0 else 4, 0 if column == 3 else 4),
            )
            card.columnconfigure(0, weight=1)
            ttk.Label(
                card, text=self._ui(f"monitor_{key}"), style="MetricMuted.TLabel",
                font=("TkDefaultFont", 8, "bold"),
            ).grid(row=0, column=0, sticky="w")
            value = ttk.Label(
                card, text="—", style="Metric.TLabel",
                font=("TkDefaultFont", 12, "bold"),
            )
            value.grid(row=1, column=0, sticky="w", pady=(4, 2))
            detail = ttk.Label(
                card, text="", style="MetricMuted.TLabel",
                font=("TkDefaultFont", 8),
            )
            detail.grid(row=2, column=0, sticky="w")
            self._monitor_value_labels[key] = value
            self._monitor_detail_labels[key] = detail
            if key != "network":
                bar = ttk.Progressbar(
                    card, maximum=100, mode="determinate",
                    style="Monitor.Horizontal.TProgressbar",
                )
                bar.grid(row=3, column=0, sticky="ew", pady=(7, 0))
                self._monitor_bars[key] = bar
        panel.bind("<Configure>", self._layout_monitor_cards, add="+")

    def _layout_monitor_cards(self, event: tk.Event) -> None:
        compact = event.width < 980
        if compact == self._monitor_compact:
            return
        self._monitor_compact = compact
        columns = 2 if compact else 4
        for column in range(4):
            event.widget.columnconfigure(column, weight=1 if column < columns else 0)
        for index, key in enumerate(("cpu", "memory", "storage", "network")):
            row, column = divmod(index, columns)
            self._monitor_cards[key].grid(
                row=row + 1, column=column, sticky="nsew",
                padx=(0 if column == 0 else 4, 0 if column == columns - 1 else 4),
                pady=(0 if row == 0 else 6, 0),
            )

    def _refresh_monitor(self) -> None:
        self._monitor_timer = None
        if not hasattr(self, "_monitor_value_labels"):
            return
        try:
            snapshot = self._monitor.sample()
        except (OSError, ValueError, IndexError):
            if not self._monitor_error_logged:
                log.exception("Could not read local system metrics")
                self._monitor_error_logged = True
            self._show_monitor_unavailable()
        else:
            self._monitor_error_logged = False
            self._render_monitor(snapshot)
        if self.session is not None and self.root.winfo_exists():
            self._monitor_timer = self.root.after(1000, self._refresh_monitor)

    def _cancel_monitor_timer(self) -> None:
        if self._monitor_timer is not None:
            self.root.after_cancel(self._monitor_timer)
            self._monitor_timer = None

    def _show_monitor_unavailable(self) -> None:
        for key in self._monitor_value_labels:
            self._monitor_value_labels[key].configure(text="—")
            self._monitor_detail_labels[key].configure(text=self._ui("monitor_unavailable"))
            if key in self._monitor_bars:
                self._monitor_bars[key].configure(value=0)
        self._monitor_uptime_var.set(self._ui("monitor_error"))

    def _render_monitor(self, snapshot: SystemSnapshot) -> None:
        self._monitor_sample_count += 1
        self._render_percent_metric(
            "cpu", snapshot.cpu_percent,
            self._ui("monitor_loading")
            if snapshot.cpu_percent is None and self._monitor_sample_count < 2
            else self._ui("monitor_unavailable")
            if snapshot.cpu_percent is None
            else self._ui("monitor_cores", count=processor_count()),
        )
        memory_detail = (
            f"{format_bytes(snapshot.memory_used_bytes)} / "
            f"{format_bytes(snapshot.memory_total_bytes)}"
        ) if snapshot.memory_total_bytes is not None else self._ui("monitor_unavailable")
        self._render_percent_metric("memory", snapshot.memory_percent, memory_detail)
        disk_detail = (
            f"{format_bytes(snapshot.disk_used_bytes)} / {format_bytes(snapshot.disk_total_bytes)}"
        )
        self._render_percent_metric("storage", snapshot.disk_percent, disk_detail)
        receive = format_rate(snapshot.network_receive_bytes_per_second)
        send = format_rate(snapshot.network_send_bytes_per_second)
        self._monitor_value_labels["network"].configure(text=f"↓ {receive}  ↑ {send}")
        if snapshot.network_receive_bytes_per_second is None:
            network_detail = (
                self._ui("monitor_loading")
                if self._monitor_sample_count < 2
                else self._ui("monitor_unavailable")
            )
        else:
            network_detail = ""
        self._monitor_detail_labels["network"].configure(text=network_detail)
        uptime = format_uptime(snapshot.uptime_seconds)
        self._monitor_uptime_var.set(f"{self._ui('monitor_uptime')}: {uptime}")

    def _render_percent_metric(
        self, key: str, percentage: float | None, detail: str,
    ) -> None:
        if percentage is None:
            value = "—"
            progress = 0
        else:
            value = f"{percentage:.0f}%"
            progress = max(0, min(100, percentage))
        self._monitor_value_labels[key].configure(text=value)
        self._monitor_detail_labels[key].configure(text=detail)
        if key in self._monitor_bars:
            self._monitor_bars[key].configure(value=progress)

    def _append_message(self, speaker: str, text: str, tag: str) -> None:
        if not hasattr(self, "_chat") or not self._chat.winfo_exists():
            return
        self._chat_messages.append((speaker, text, tag))
        self._chat.configure(state="normal")
        speaker_label = "B.U.T.L.E.R." if speaker == "assistant" else self._ui("you")
        self._chat.insert("end", f"{speaker_label}\n", tag)
        self._chat.insert("end", f"{text}\n\n", "body")
        self._chat.configure(state="disabled")
        self._chat.see("end")

    def _set_status(self, text: str) -> None:
        if hasattr(self, "_status_var"):
            self._status_var.set(text)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self._message_entry.configure(state=state)
        self._voice_button.configure(state=state)
        if self._speech_button is not None:
            self._speech_button.configure(state=state)
        if self._language_picker_widget is not None:
            self._language_picker_widget.configure(state="disabled" if busy else "readonly")
        self._new_chat_button.configure(state=state)
        self._logout_button.configure(state=state)
        self._set_status(self._ui("thinking") if busy else self._ui("ready"))

    def _quick_prompt(self, key: str) -> str:
        if key == "help":
            return key
        lang = self.current_user.lang if self.current_user else "en"
        return QUICK_PROMPTS[key].get(lang, QUICK_PROMPTS[key]["en"])

    def _new_chat(self) -> None:
        if self.session is None or self._busy:
            return
        self.session.history.clear()
        self._chat.configure(state="normal")
        self._chat.delete("1.0", "end")
        self._chat.configure(state="disabled")
        self._append_message("assistant", self._ui("new_conversation"), "assistant")
        self._set_status(self._ui("ready"))

    def _send(self) -> None:
        self._send_text(self._message_var.get())

    def _on_return(self, _event: tk.Event) -> str:
        self._send()
        return "break"

    def _send_text(self, text: str) -> None:
        text = text.strip()
        if not text or self._busy or self.session is None:
            return
        self._message_var.set("")
        if text.lower() not in {"clear chat", "new chat", "exit", "quit", "goodbye", "bye"}:
            self._remember_command(text)
        self._append_message("user", text, "user")
        if text.lower() in {"clear chat", "new chat"}:
            self._new_chat()
            return
        if text.lower() in {"exit", "quit", "goodbye", "bye"}:
            self._append_message("assistant", t("goodbye"), "assistant")
            self._logout()
            return
        session = self.session
        self._set_busy(True)

        def process() -> str:
            return handle(text, session)

        self._submit("reply", process)

    def _submit(self, event_name: str, work: Callable[[], object]) -> None:
        future: Future[object] = self._executor.submit(work)

        def done(completed: Future[object]) -> None:
            try:
                result = completed.result()
            except Exception as exc:
                self._events.put(("voice_error" if event_name == "voice" else "error", exc))
            else:
                self._events.put((event_name, result))

        future.add_done_callback(done)

    def _listen(self) -> None:
        if self._busy:
            return
        if not voice_input_installed():
            messagebox.showinfo(
                self._ui("voice_unavailable"), self._ui("voice_install"),
                parent=self.root,
            )
            return
        lang = self.current_user.lang if self.current_user else "en"
        self._set_busy(True)
        self._set_status(self._ui("listening"))
        self._submit("voice", lambda: listen_voice(lang))

    def _toggle_speech(self) -> None:
        if self._busy or self.session is None or self.current_user is None:
            return
        enabled = not self._speech_enabled
        provider = str(self.preferences.get("speech_provider", "system"))
        if enabled and not speech_output_available(provider):
            messagebox.showinfo(
                self._ui("voice_output_unavailable"),
                self._ui("voice_output_install") if provider == "system"
                else self._local_ui("elevenlabs_playback_install"),
                parent=self.root,
            )
            return
        if enabled and provider == "elevenlabs" and not secrets.load_elevenlabs_key():
            messagebox.showinfo(
                self._ui("voice_output_unavailable"),
                self._local_ui("elevenlabs_key_required"),
                parent=self.root,
            )
            return
        previous = self.session.speaker
        self.session.speaker = self._new_speaker(enabled, self.current_user.lang)
        previous.close()
        self._speech_enabled = enabled
        self._speech_button.configure(
            text=self._ui("voice_speak_on" if enabled else "voice_speak_off"),
        )
        self._set_status(
            self._ui("voice_speak_on" if enabled else "voice_speak_off"),
        )

    def _new_speaker(self, enabled: bool, lang: str) -> Speaker:
        self._speech_generation += 1
        generation = self._speech_generation
        return Speaker(
            enabled=enabled,
            lang=lang,
            on_error=lambda: self._events.put(("speech_error", generation)),
            voice_id=str(self.preferences.get("speech_voice", "auto")),
            rate=int(self.preferences.get("speech_rate", 175)),
            volume=float(self.preferences.get("speech_volume", 1.0)),
            provider=str(self.preferences.get("speech_provider", "system")),
            elevenlabs_voice_id=str(
                self.preferences.get("elevenlabs_voice_id", "EXAVITQu4vr4xnSDxMaL"),
            ),
        )

    def _poll_events(self) -> None:
        self._event_poll_timer = None
        try:
            while True:
                kind, value = self._events.get_nowait()
                if kind == "reply":
                    self._append_message("assistant", str(value), "assistant")
                    if self._speech_enabled and self.session is not None:
                        self.session.speaker.speak(str(value))
                    self._set_busy(False)
                    self._message_entry.focus_set()
                elif kind == "voice":
                    self._set_busy(False)
                    if value:
                        heard = str(value)
                        wake_command = strip_wake_word(heard)
                        command = wake_command if wake_command is not None else heard.strip()
                        if is_voice_cancel(command):
                            self._set_status(self._ui("cancelled"))
                        elif command:
                            self._send_text(command)
                        else:
                            self._set_status(self._ui("no_speech"))
                    else:
                        self._set_status(self._ui("no_speech"))
                elif kind == "voice_error":
                    self._set_busy(False)
                    if isinstance(value, VoiceRecognitionError):
                        message = self._ui("voice_network_error")
                    elif isinstance(value, VoiceUnavailable):
                        message = self._ui("voice_device_error")
                    else:
                        message = self._ui("operation_failed", error=value)
                        log.error("Voice input failed: %s", value)
                    self._set_status(message)
                    messagebox.showwarning(
                        self._ui("warning_title"), message, parent=self.root,
                    )
                elif kind == "speech_error":
                    if value != self._speech_generation:
                        continue
                    self._speech_enabled = False
                    if self._speech_button is not None:
                        self._speech_button.configure(text=self._ui("voice_speak_off"))
                    message = self._ui("voice_output_failed")
                    self._set_status(message)
                    messagebox.showwarning(
                        self._ui("warning_title"), message, parent=self.root,
                    )
                elif kind == "error":
                    if isinstance(value, BaseException):
                        log.error(
                            "B.U.T.L.E.R. background operation failed",
                            exc_info=(type(value), value, value.__traceback__),
                        )
                    else:
                        log.error("B.U.T.L.E.R. background operation failed: %s", value)
                    self._set_busy(False)
                    messagebox.showerror(
                        self._ui("error_title"),
                        self._ui("operation_failed", error=value),
                        parent=self.root,
                    )
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self._event_poll_timer = self.root.after(
                EVENT_POLL_INTERVAL_MS, self._poll_events,
            )

    def _logout(self) -> None:
        if self._busy:
            return
        self._cancel_monitor_timer()
        if self.session is not None:
            self.session.close()
            self.session.speaker.close()
        self.session = None
        self.current_user = None
        self._speech_enabled = False
        self._speech_generation += 1
        self.show_auth("login")

    def close(self) -> None:
        self._cancel_monitor_timer()
        if self._event_poll_timer is not None:
            self.root.after_cancel(self._event_poll_timer)
            self._event_poll_timer = None
        if self.session is not None:
            self.session.close()
            self.session.speaker.close()
        self._executor.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


class LocalJarvisApp(RecentCommandMixin):
    """Local-only desktop assistant; all commands run without cloud fallback."""

    COMMANDS = (
        ("System status", "system status"),
        ("PC specifications", "computer specs"),
        ("Read-only security check", "security check"),
    )
    RECENT_COMMAND_LIMIT = 10

    def __init__(self, root: tk.Tk, lang: str | None = None, *, online: bool = False) -> None:
        self.root = root
        self.online = online
        self.preferences = preferences.load()
        if not self.preferences["profile_created_at"]:
            self.preferences["profile_created_at"] = datetime.now().date().isoformat()
            try:
                preferences.save(self.preferences)
            except OSError as exc:
                log.error("Could not save profile creation date (%s)", type(exc).__name__)
                messagebox.showerror(
                    "Could not save profile date", str(exc), parent=root,
                )
        self.theme_name = str(self.preferences["theme"])
        theme_colors = self.preferences.get("theme_colors", {})
        saved_theme_colors = theme_colors.get(self.theme_name, {}) if isinstance(theme_colors, dict) else {}
        self._apply_theme_palette(
            self.theme_name, str(self.preferences.get("accent_color", "")),
            saved_theme_colors if isinstance(saved_theme_colors, dict) else {},
        )
        lang = normalize_language(lang or str(self.preferences["language"]))
        self.preferences["language"] = lang
        self._monitor_allowed = bool(self.preferences["system_monitor"])
        speech_provider = str(self.preferences["speech_provider"])
        self._speech_enabled = (
            bool(self.preferences["speech_enabled"])
            and speech_output_available(speech_provider)
            and (speech_provider != "elevenlabs" or bool(secrets.load_elevenlabs_key()))
        )
        self._brand_mark, _, _ = _load_brand_images(root, COLORS["text"], COLORS["accent"])
        self._events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._visible_messages: list[tuple[str, str]] = []
        self._last_ocr_text = ""
        self._last_ai_reply = ""
        self._focus_remaining = 0
        self._focus_minutes_var = tk.StringVar(value="25")
        self._focus_after_id: str | None = None
        self._focus_running = False
        self._init_recent_commands()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="jarvis-local")
        self._busy = False
        self._monitor_timer: str | None = None
        self._event_poll_timer: str | None = None
        self._ai_setup_timer: str | None = None
        self._monitor = SystemMonitor()
        set_lang(lang)
        local_user = auth.User(
            name="Local user",
            age=0,
            location="local",
            ip="127.0.0.1",
            port=0,
            salt="",
            pw_hash="",
            lang=lang,
            uid="local-mode",
        )
        self.session = Session(
            local_user, Speaker(
                enabled=self._speech_enabled,
                lang=lang,
                voice_id=str(self.preferences["speech_voice"]),
                rate=int(self.preferences["speech_rate"]),
                volume=float(self.preferences["speech_volume"]),
                provider=speech_provider,
                elevenlabs_voice_id=str(self.preferences["elevenlabs_voice_id"]),
            ), offline=not online,
            work_mode=str(self.preferences["work_mode"]),
            notification_handler=lambda message: self._events.put(("notification", message)),
        )

        self.root.title(PRODUCT_TITLE + " — Personal Assistant")
        try:
            # Tkinter removed the wm_class wrapper in newer Python releases.
            self.root.tk.call("wm", "class", self.root._w, "B.U.T.L.E.R.")
        except tk.TclError:
            pass
        self.root.geometry("1160x780")
        self.root.minsize(800, 580)
        self.root.configure(bg=COLORS["background"])
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._configure_local_styles()
        self._build_local_interface()
        self.root.bind_all("<Control-l>", self._focus_composer, add="+")
        self._event_poll_timer = self.root.after(100, self._poll_local_events)
        self._refresh_local_monitor()
        self._ai_setup_timer = self.root.after(350, self._maybe_offer_ai_setup)

    def _ai_key_is_configured(self) -> bool:
        return bool(os.environ.get("ANTHROPIC_API_KEY", "").strip() or secrets.load_ai_key())

    def _maybe_offer_ai_setup(self) -> None:
        self._ai_setup_timer = None
        if not self._ai_key_is_configured() and not self.preferences.get("ai_setup_dismissed", False):
            self._open_ai_key_setup(first_run=True)

    def _open_ai_key_setup(
        self, *, first_run: bool = False, status_changed: Callable[[], None] | None = None,
    ) -> None:
        window = tk.Toplevel(self.root)
        window.title(self._local_ui("ai_key_title"))
        window.transient(self.root)
        window.resizable(False, False)
        window.configure(bg=COLORS["background"])
        panel = ttk.Frame(window, style="Panel.TFrame", padding=18)
        panel.pack(fill="both", expand=True, padx=12, pady=12)
        ttk.Label(panel, text=self._local_ui("ai_key_title"), style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            panel, text=self._local_ui("ai_key_explain"), style="Muted.TLabel",
            wraplength=480, justify="left",
        ).pack(anchor="w", pady=(8, 12))
        if os.environ.get("ANTHROPIC_API_KEY", "").strip():
            ttk.Label(
                panel, text=self._local_ui("ai_key_env_note"), style="Muted.TLabel",
                wraplength=480,
            ).pack(anchor="w", pady=(0, 8))
        ttk.Label(panel, text=self._local_ui("ai_key_setup"), style="Muted.TLabel").pack(anchor="w")
        key_var = tk.StringVar()
        key_entry = ttk.Entry(panel, textvariable=key_var, show="●")
        key_entry.pack(fill="x", pady=(4, 8))
        reveal = tk.BooleanVar(value=False)

        def toggle_reveal() -> None:
            key_entry.configure(show="" if reveal.get() else "●")

        ttk.Checkbutton(panel, text="Show key", variable=reveal, command=toggle_reveal).pack(anchor="w")
        status = tk.StringVar(value=self._local_ui(
            "ai_key_status_saved" if self._ai_key_is_configured() else "ai_key_status_missing",
        ))
        ttk.Label(panel, textvariable=status, style="Muted.TLabel", wraplength=480).pack(anchor="w", pady=(8, 0))
        controls = ttk.Frame(panel, style="Panel.TFrame")
        controls.pack(fill="x", pady=(14, 0))

        def finish_setup() -> None:
            if first_run:
                self.preferences["ai_setup_dismissed"] = True
                try:
                    preferences.save(self.preferences)
                except OSError as exc:
                    log.warning("Could not save AI setup preference (%s)", type(exc).__name__)
            if status_changed:
                status_changed()
            window.destroy()

        def save_key() -> None:
            value = key_var.get().strip()
            if not value:
                messagebox.showwarning(self._local_ui("ai_key_title"), "Paste an API key first.", parent=window)
                key_entry.focus_set()
                return
            try:
                secrets.save_ai_key(value)
            except OSError as exc:
                messagebox.showerror(self._local_ui("ai_key_title"), f"Could not save the key: {exc}", parent=window)
                return
            status.set(self._local_ui("ai_key_status_saved"))
            if first_run:
                self.preferences["ai_setup_dismissed"] = True
                try:
                    preferences.save(self.preferences)
                except OSError as exc:
                    log.warning("Could not save AI setup preference (%s)", type(exc).__name__)
            if status_changed:
                status_changed()
            window.destroy()

        ttk.Button(
            controls, text=self._local_ui("ai_key_open_account"), style="Quiet.TButton",
            command=lambda: preferences.open_url("https://console.anthropic.com/settings/keys"),
        ).pack(side="left")
        ttk.Button(
            controls, text=self._local_ui("ai_key_save"), style="Accent.TButton",
            command=save_key,
        ).pack(side="right", padx=(6, 0))
        if not first_run:
            def remove_key() -> None:
                try:
                    secrets.delete_ai_key()
                except OSError as exc:
                    messagebox.showerror(self._local_ui("ai_key_title"), f"Could not remove the key: {exc}", parent=window)
                    return
                key_var.set("")
                status.set(self._local_ui("ai_key_status_missing" if not os.environ.get("ANTHROPIC_API_KEY", "").strip() else "ai_key_status_saved"))
                if status_changed:
                    status_changed()

            ttk.Button(
                controls, text=self._local_ui("ai_key_remove"), style="Quiet.TButton",
                command=remove_key,
            ).pack(side="right")
        ttk.Button(
            controls, text=self._local_ui("ai_key_skip"), style="Quiet.TButton",
            command=finish_setup,
        ).pack(side="right", padx=(0, 6))
        window.bind("<Return>", lambda _event: save_key())
        window.bind("<Escape>", lambda _event: finish_setup())
        window.protocol("WM_DELETE_WINDOW", finish_setup)
        window.grab_set()
        key_entry.focus_set()

    @staticmethod
    def _apply_theme_palette(
        name: str, accent_color: str = "", color_overrides: dict[str, str] | None = None,
    ) -> None:
        COLORS.clear()
        COLORS.update(THEMES.get(name, THEMES["Dark"]))
        if color_overrides:
            for key in ("background", "panel", "panel_light", "border", "text", "muted", "accent"):
                color = color_overrides.get(key, "")
                if len(color) == 7 and color.startswith("#"):
                    try:
                        int(color[1:], 16)
                    except ValueError:
                        continue
                    COLORS[key] = color.lower()
            accent_color = color_overrides.get("accent", accent_color)
        if len(accent_color) == 7 and accent_color.startswith("#"):
            try:
                red, green, blue = (int(accent_color[index:index + 2], 16) for index in (1, 3, 5))
            except ValueError:
                return
            COLORS["accent"] = accent_color.lower()
            COLORS["accent_hover"] = "#" + "".join(
                f"{min(255, round(channel + (255 - channel) * 0.22)):02x}"
                for channel in (red, green, blue)
            )

    def _text_scale(self) -> float:
        return {"compact": 0.92, "comfortable": 1.0, "large": 1.16}.get(
            str(self.preferences.get("text_size", "comfortable")), 1.0,
        )

    def _configure_local_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        scale = self._text_scale()
        font_size = lambda size: max(8, round(size * scale))
        pad = lambda value: max(4, round(value * scale))
        style.configure("TFrame", background=COLORS["background"])
        style.configure("Panel.TFrame", background=COLORS["panel"])
        style.configure(
            "TLabel", background=COLORS["background"], foreground=COLORS["text"],
            font=("TkDefaultFont", font_size(10)),
        )
        style.configure(
            "TNotebook", background=COLORS["panel"], borderwidth=0,
            tabmargins=(0, 0, 0, 0),
        )
        style.configure(
            "TNotebook.Tab", background=COLORS["panel_light"],
            foreground=COLORS["muted"], padding=(pad(14), pad(9)), borderwidth=0,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", COLORS["accent"]), ("active", COLORS["border"])],
            foreground=[("selected", COLORS["background"]), ("active", COLORS["text"])],
        )
        style.configure(
            "TCheckbutton", background=COLORS["panel"], foreground=COLORS["text"],
            padding=(pad(2), pad(5)),
        )
        style.map("TCheckbutton", background=[("active", COLORS["panel"])])
        style.configure(
            "TScale", background=COLORS["panel"], troughcolor=COLORS["border"],
        )
        style.configure("TSeparator", background=COLORS["border"])
        style.configure(
            "Panel.TLabel", background=COLORS["panel"], foreground=COLORS["text"],
        )
        style.configure(
            "Muted.TLabel", background=COLORS["panel"], foreground=COLORS["muted"],
        )
        style.configure(
            "Title.TLabel", background=COLORS["panel"], foreground=COLORS["text"],
            font=("TkDefaultFont", font_size(19), "bold"),
        )
        style.configure(
            "Metric.TLabel", background=COLORS["panel_light"], foreground=COLORS["text"],
            font=("TkDefaultFont", font_size(11), "bold"),
        )
        style.configure(
            "MetricMuted.TLabel", background=COLORS["panel_light"],
            foreground=COLORS["muted"], font=("TkDefaultFont", font_size(8), "bold"),
        )
        style.configure(
            "TEntry", fieldbackground=COLORS["panel_light"], foreground=COLORS["text"],
            insertcolor=COLORS["text"], bordercolor=COLORS["border"], padding=9,
        )
        style.map("TEntry", bordercolor=[("focus", COLORS["accent"])])
        style.configure(
            "TCombobox", fieldbackground=COLORS["panel_light"],
            background=COLORS["panel_light"], foreground=COLORS["text"],
            arrowcolor=COLORS["text"], padding=pad(7),
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", COLORS["panel_light"])],
            selectbackground=[("readonly", COLORS["panel_light"])],
            selectforeground=[("readonly", COLORS["text"])],
            bordercolor=[("focus", COLORS["accent"])],
        )
        style.configure(
            "Accent.TButton", background=COLORS["accent"], foreground="#06141c",
            font=("TkDefaultFont", font_size(10), "bold"), padding=(pad(16), pad(10)), borderwidth=0,
        )
        style.map(
            "Accent.TButton",
            background=[("active", COLORS["accent_hover"]), ("disabled", COLORS["border"])],
            foreground=[("disabled", COLORS["muted"])],
        )
        style.configure(
            "Quiet.TButton", background=COLORS["panel_light"], foreground=COLORS["text"],
            padding=(pad(12), pad(8)), borderwidth=0,
        )
        style.map("Quiet.TButton", background=[("active", COLORS["border"])])
        style.configure(
            "Launch.TButton", background=COLORS["panel_light"],
            foreground=COLORS["text"], padding=(pad(12), pad(10)), borderwidth=0,
            font=("TkDefaultFont", font_size(10), "bold"),
        )
        style.map(
            "Launch.TButton", background=[("active", COLORS["border"])],
            foreground=[("active", COLORS["accent"])],
        )
        style.configure(
            "Section.TButton", background=COLORS["panel"],
            foreground=COLORS["accent"], anchor="w", padding=(pad(6), pad(8)), borderwidth=0,
            font=("TkDefaultFont", font_size(9), "bold"),
        )
        style.map("Section.TButton", background=[("active", COLORS["panel_light"])])
        _round_button_corners(style, self, self.root)

    @staticmethod
    def _local_ui(key: str, **values: object) -> str:
        translations = LOCAL_UI_TEXT.get(key, UI_TEXT.get(key, {}))
        text = translations.get(get_lang(), translations.get("en", key))
        return text.format(**values) if values else text

    def _collapsible_title(self, key: str, expanded: bool) -> str:
        arrow = "▼" if expanded else "▶"
        return f"{arrow}  {self._local_ui(key)}"

    def _toggle_operations(self) -> None:
        self._operations_expanded = not self._operations_expanded
        if self._operations_expanded:
            self._operations_body.grid()
        else:
            self._operations_body.grid_remove()
        self._operations_button_text.set(
            self._collapsible_title("tools", self._operations_expanded),
        )

    def _toggle_computer_info(self) -> None:
        self._computer_info_expanded = not self._computer_info_expanded
        if self._computer_info_expanded:
            self._computer_metrics.grid()
        else:
            self._computer_metrics.grid_remove()
        self._computer_button_text.set(
            self._collapsible_title("computer_info", self._computer_info_expanded),
        )

    def _load_profile_avatar(self, path: str, size: int) -> tk.PhotoImage:
        image = tk.PhotoImage(master=self.root, file=path)
        factor = max(1, math.ceil(max(image.width(), image.height()) / size))
        return image.subsample(factor, factor)

    def _build_local_interface(self) -> None:
        shell = ttk.Frame(self.root, padding=20)
        self._local_shell = shell
        shell.pack(fill="both", expand=True)
        shell.rowconfigure(1, weight=1)
        shell.columnconfigure(1, weight=1)

        header = ttk.Frame(shell, style="Panel.TFrame", padding=(18, 14))
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        if self._brand_mark is not None:
            ttk.Label(header, image=self._brand_mark, style="Panel.TLabel").pack(
                side="left", padx=(0, 10),
            )
        else:
            orb = tk.Canvas(header, width=42, height=42, bg=COLORS["panel"], highlightthickness=0)
            orb.create_oval(4, 4, 38, 38, outline=COLORS["accent"], width=2)
            orb.create_oval(13, 13, 29, 29, fill=COLORS["accent"], outline="")
            orb.create_oval(18, 18, 24, 24, fill=COLORS["panel"], outline="")
            orb.pack(side="left", padx=(0, 10))
        ttk.Label(header, text="B.U.T.L.E.R.", style="Title.TLabel").pack(side="left")
        ttk.Label(
            header, text="  GNU/Linux · Cybersecurity · Open Source", style="Muted.TLabel",
        ).pack(side="left", padx=(8, 0), pady=(5, 0))
        self._mode_badge = ttk.Label(
            header, text="", foreground=COLORS["accent"],
            background=COLORS["panel"], font=("TkDefaultFont", 9, "bold"),
        )
        self._mode_badge.pack(side="right", pady=(4, 0))
        role_area = ttk.Frame(header, style="Panel.TFrame")
        role_area.pack(side="right", padx=(12, 18))
        ttk.Label(role_area, text=self._local_ui("work_profile"), style="Muted.TLabel",
                  font=("TkDefaultFont", 8, "bold")).pack(anchor="w")
        self._header_work_mode = tk.StringVar(
            value=display_work_mode(self.session.work_mode, get_lang()),
        )
        self._profile_description = tk.StringVar(
            value=PROFILE_DESCRIPTIONS.get(self.session.work_mode, PROFILE_DESCRIPTIONS["General"]),
        )
        role_picker = ttk.Combobox(
            role_area, textvariable=self._header_work_mode,
            values=tuple(display_work_mode(mode, get_lang()) for mode in WORK_MODES),
            state="readonly", width=21,
        )
        role_picker.pack(anchor="w", pady=(3, 0))
        role_picker.bind("<<ComboboxSelected>>", self._change_work_mode)
        ttk.Label(
            role_area, textvariable=self._profile_description, style="Muted.TLabel",
            width=25, justify="left",
        ).pack(anchor="w", pady=(4, 0))
        profile_image_path = str(self.preferences["profile_image"])
        self._profile_avatar_photo = None
        if profile_image_path:
            try:
                self._profile_avatar_photo = self._load_profile_avatar(profile_image_path, 36)
            except (OSError, tk.TclError) as exc:
                log.warning("Could not load saved profile image (%s)", type(exc).__name__)
        self._profile_button = ttk.Button(
            header,
            text=self._local_ui("settings"),
            style="Quiet.TButton",
            command=self._open_settings,
        )
        self._profile_button.pack(side="right", padx=(12, 4))
        selected_work_mode = tk.StringVar(value=self.session.work_mode)
        self._profile_catalog_mode = selected_work_mode

        sidebar_frame = ttk.Frame(shell, style="Panel.TFrame")
        sidebar_frame.grid(row=1, column=0, sticky="nsw", padx=(0, 14))
        sidebar_frame.rowconfigure(0, weight=1)
        sidebar_frame.columnconfigure(0, weight=1)
        sidebar_canvas = tk.Canvas(
            sidebar_frame, width=250, background=COLORS["panel"],
            highlightthickness=0, borderwidth=0,
        )
        sidebar_scrollbar = ttk.Scrollbar(
            sidebar_frame, orient="vertical", command=sidebar_canvas.yview,
        )
        sidebar_canvas.configure(yscrollcommand=sidebar_scrollbar.set)
        sidebar_canvas.grid(row=0, column=0, sticky="nsew")
        sidebar_scrollbar.grid(row=0, column=1, sticky="ns")
        sidebar = ttk.Frame(sidebar_canvas, style="Panel.TFrame", padding=14)
        sidebar_window = sidebar_canvas.create_window((0, 0), window=sidebar, anchor="nw")
        sidebar.bind(
            "<Configure>",
            lambda _event: sidebar_canvas.configure(scrollregion=sidebar_canvas.bbox("all")),
        )
        sidebar_canvas.bind(
            "<Configure>",
            lambda event: sidebar_canvas.itemconfigure(sidebar_window, width=event.width),
        )
        operations_panel = ttk.Frame(sidebar, style="Panel.TFrame")
        operations_panel.pack(fill="x", pady=(0, 8))
        self._operations_expanded = getattr(self, "_operations_expanded", True)
        self._operations_button_text = tk.StringVar(
            value=self._collapsible_title("tools", self._operations_expanded),
        )
        self._operations_button = ttk.Button(
            operations_panel, textvariable=self._operations_button_text,
            style="Section.TButton", command=self._toggle_operations,
        )
        self._operations_button.grid(row=0, column=0, sticky="ew")
        operations_panel.columnconfigure(0, weight=1)
        self._operations_body = ttk.Frame(operations_panel, style="Panel.TFrame")
        self._operations_body.grid(row=1, column=0, sticky="ew")
        if not self._operations_expanded:
            self._operations_body.grid_remove()
        command_keys = ("system_status", "computer_specs", "security_check")
        for key, (_, command) in zip(command_keys, self.COMMANDS):
            ttk.Button(
                self._operations_body, text=self._local_ui(key), style="Quiet.TButton",
                command=lambda prompt=command: self._send_text(prompt),
            ).pack(fill="x", pady=4)
        ttk.Button(
            self._operations_body, text="Network monitor · IOC / Suricata / Wireshark",
            style="Quiet.TButton", command=self._open_network_monitor,
        ).pack(fill="x", pady=4)
        ttk.Button(self._operations_body, text="Daily briefing", style="Quiet.TButton",
                   command=lambda: self._send_text("daily briefing")).pack(fill="x", pady=4)
        ttk.Button(self._operations_body, text=self._local_ui("gaming_specs"), style="Quiet.TButton",
                   command=lambda: self._send_text("gaming pc specs")).pack(fill="x", pady=4)
        ttk.Button(self._operations_body, text=self._local_ui("launch_focus"), style="Quiet.TButton",
                   command=self._start_focus_session).pack(fill="x", pady=4)
        ttk.Label(self._operations_body, text=self._local_ui("focus_length"),
                  style="Muted.TLabel").pack(anchor="w", pady=(5, 2))
        self._focus_length_picker = ttk.Combobox(
            self._operations_body, textvariable=self._focus_minutes_var,
            values=("15", "25", "45", "60"), state="readonly", width=8,
        )
        self._focus_length_picker.pack(anchor="w", fill="x", pady=(0, 6))
        self._focus_length_picker.bind("<<ComboboxSelected>>", self._focus_length_changed)
        ttk.Button(self._operations_body, text=self._local_ui("launch_file"), style="Quiet.TButton",
                   command=self._open_file).pack(fill="x", pady=4)
        ttk.Button(self._operations_body, text="Read image text (OCR)", style="Quiet.TButton",
                   command=self._choose_ocr_image).pack(fill="x", pady=4)
        ttk.Button(self._operations_body, text="Show saved memory", style="Quiet.TButton",
                   command=lambda: self._send_text("what do you remember about me")).pack(fill="x", pady=4)
        ttk.Button(self._operations_body, text=self._local_ui("export_chat"), style="Quiet.TButton",
                   command=self._export_conversation).pack(fill="x", pady=4)
        ttk.Button(self._operations_body, text=self._local_ui("clear_chat"), style="Quiet.TButton",
                   command=self._clear_local_conversation).pack(fill="x", pady=4)
        self._build_recent_commands_panel(self._operations_body)
        ttk.Separator(self._operations_body).pack(fill="x", pady=10)
        self._online_tools_expanded = getattr(self, "_online_tools_expanded", True)
        online_panel = ttk.Frame(sidebar, style="Panel.TFrame")
        online_panel.pack(fill="x", pady=(0, 8))
        self._online_tools_button_text = tk.StringVar(
            value=self._collapsible_title("online_tools", self._online_tools_expanded),
        )
        ttk.Button(
            online_panel, textvariable=self._online_tools_button_text,
            style="Section.TButton", command=self._toggle_online_tools,
        ).grid(row=0, column=0, sticky="ew")
        online_panel.columnconfigure(0, weight=1)
        self._online_tools_body = ttk.Frame(online_panel, style="Panel.TFrame")
        self._online_tools_body.grid(row=1, column=0, sticky="ew")
        if not self._online_tools_expanded:
            self._online_tools_body.grid_remove()
        self._online_tools_hint = tk.StringVar(value=self._local_ui("online_tools_hint"))
        ttk.Label(
            self._online_tools_body, textvariable=self._online_tools_hint,
            style="Muted.TLabel", wraplength=205, justify="left",
        ).pack(anchor="w", pady=(3, 5))
        self._online_tool_widgets = []
        ttk.Label(self._online_tools_body, text=self._local_ui("ai_question"),
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 2))
        self._online_ai_question = tk.StringVar()
        ai_entry = ttk.Entry(self._online_tools_body, textvariable=self._online_ai_question)
        ai_entry.pack(fill="x", pady=(0, 3))
        ai_entry.bind("<Return>", lambda _event: (self._ask_online_ai(), "break")[1])
        ai_button = ttk.Button(self._online_tools_body, text=self._local_ui("online_ai"),
                               style="Quiet.TButton", command=self._ask_online_ai)
        ai_button.pack(fill="x", pady=(0, 6))
        self._online_tool_widgets.extend((ai_entry, ai_button))
        ttk.Label(self._online_tools_body, text=self._local_ui("search_query"),
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 2))
        self._online_search_query = tk.StringVar()
        search_entry = ttk.Entry(self._online_tools_body, textvariable=self._online_search_query)
        search_entry.pack(fill="x", pady=(0, 3))
        search_entry.bind("<Return>", lambda _event: (self._run_online_search(), "break")[1])
        search_button = ttk.Button(self._online_tools_body, text=self._local_ui("web_search"),
                                   style="Quiet.TButton", command=self._run_online_search)
        search_button.pack(fill="x", pady=(0, 6))
        self._online_tool_widgets.extend((search_entry, search_button))
        ttk.Label(self._online_tools_body, text=self._local_ui("city_label"),
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 2))
        self._online_weather_city = tk.StringVar()
        weather_entry = ttk.Entry(self._online_tools_body, textvariable=self._online_weather_city)
        weather_entry.pack(fill="x", pady=(0, 3))
        weather_entry.bind("<Return>", lambda _event: (self._run_online_weather(), "break")[1])
        weather_button = ttk.Button(self._online_tools_body, text=self._local_ui("online_weather"),
                                    style="Quiet.TButton", command=self._run_online_weather)
        weather_button.pack(fill="x", pady=(0, 6))
        self._online_tool_widgets.extend((weather_entry, weather_button))
        review_button = ttk.Button(
            self._online_tools_body, text=self._local_ui("code_review"),
            style="Quiet.TButton", command=self._open_code_review,
        )
        review_button.pack(fill="x", pady=4)
        self._online_tool_widgets.append(review_button)
        self._mode_button = ttk.Button(
            sidebar, text="", style="Accent.TButton", command=self._toggle_online,
        )
        self._mode_button.pack(fill="x", pady=(0, 12))
        ttk.Button(
            sidebar, text=self._local_ui("settings"), style="Quiet.TButton",
            command=self._open_settings,
        ).pack(fill="x", pady=(0, 12))
        ttk.Label(
            sidebar, text=self._local_ui("privacy"), style="Muted.TLabel",
            font=("TkDefaultFont", 9, "bold"),
        ).pack(anchor="w", pady=(0, 6))
        self._privacy_text = ttk.Label(
            sidebar,
            style="Panel.TLabel", wraplength=190, justify="left",
        )
        self._privacy_text.pack(anchor="w")
        ttk.Label(
            sidebar, text=self._local_ui("help_hint"), style="Muted.TLabel",
            wraplength=190, justify="left",
        ).pack(anchor="w", pady=(14, 0))

        sidebar_scroll_tag = f"ButlerSidebarWheel{id(sidebar_canvas)}"

        def scroll_sidebar(event: tk.Event) -> str | None:
            widget = event.widget
            while widget is not None and widget is not sidebar_canvas:
                widget = getattr(widget, "master", None)
            if widget is not sidebar_canvas:
                return None
            number = getattr(event, "num", None)
            delta = getattr(event, "delta", 0)
            amount = -1 if number == 4 or (number not in {4, 5} and delta > 0) else 1
            sidebar_canvas.yview_scroll(amount, "units")
            return "break"

        def tag_sidebar_widgets(widget: tk.Misc) -> None:
            widget.bindtags((sidebar_scroll_tag, *widget.bindtags()))
            for child in widget.winfo_children():
                tag_sidebar_widgets(child)

        tag_sidebar_widgets(sidebar)
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.root.bind_class(sidebar_scroll_tag, sequence, scroll_sidebar, add="+")

        def clear_sidebar_bindings(event: tk.Event) -> None:
            if event.widget is sidebar_canvas:
                for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                    try:
                        self.root.unbind_class(sidebar_scroll_tag, sequence)
                    except tk.TclError:
                        pass

        sidebar_canvas.bind("<Destroy>", clear_sidebar_bindings, add="+")

        content = ttk.Frame(shell, style="Panel.TFrame", padding=14)
        content.grid(row=1, column=1, sticky="nsew")
        content.rowconfigure(3, weight=1)
        content.columnconfigure(0, weight=1)

        workbench = ttk.Frame(content, style="Panel.TFrame", padding=(12, 10))
        workbench.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self._workbench_rail = tk.Frame(
            workbench, width=3, background=COLORS["accent"], highlightthickness=0,
        )
        self._workbench_rail.pack(side="left", fill="y", padx=(0, 10))
        workbench_copy = ttk.Frame(workbench, style="Panel.TFrame")
        workbench_copy.pack(side="left", fill="x", expand=True)
        ttk.Label(
            workbench_copy, text=self._local_ui("workbench_title"), style="Panel.TLabel",
            font=("TkDefaultFont", 11, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            workbench_copy, text=self._local_ui("workbench_detail"), style="Muted.TLabel",
            font=("TkDefaultFont", 8, "bold"), wraplength=650,
        ).pack(anchor="w", pady=(3, 0))

        computer_panel = ttk.Frame(content, style="Panel.TFrame")
        computer_panel.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self._computer_info_expanded = getattr(self, "_computer_info_expanded", True)
        self._computer_button_text = tk.StringVar(
            value=self._collapsible_title("computer_info", self._computer_info_expanded),
        )
        computer_header = ttk.Button(
            computer_panel, textvariable=self._computer_button_text,
            style="Section.TButton", command=self._toggle_computer_info,
        )
        computer_header.grid(row=0, column=0, sticky="ew", padx=5, pady=(2, 4))
        computer_panel.columnconfigure(0, weight=1)
        metrics = ttk.Frame(computer_panel, style="Panel.TFrame")
        metrics.grid(row=1, column=0, sticky="ew")
        self._computer_metrics = metrics
        self._local_metric_cards: list[ttk.Frame] = []
        self._local_metrics_compact = False
        for index, (key, title) in enumerate((
            ("cpu", "CPU LOAD"),
            ("cpu_temperature", "CPU TEMP"),
            ("memory", "MEMORY"),
            ("storage", "DISK"),
            ("gpu_temperature", "GPU TEMP"),
            ("network", "NETWORK"),
        )):
            row, column = divmod(index, 3)
            metrics.columnconfigure(column, weight=1, uniform="local-metrics")
            card = ttk.Frame(metrics, style="Metric.TFrame", padding=(10, 8))
            self._local_metric_cards.append(card)
            card.grid(
                row=row, column=column, sticky="ew",
                padx=(0 if column == 0 else 5, 0), pady=(0 if row == 0 else 6, 0),
            )
            ttk.Label(card, text=title, style="MetricMuted.TLabel").pack(anchor="w")
            value = ttk.Label(card, text="—", style="Metric.TLabel")
            value.pack(anchor="w", pady=(4, 0))
            setattr(self, f"_local_metric_{key}", value)
        metrics.bind("<Configure>", self._layout_local_metric_cards, add="+")
        if not self._computer_info_expanded:
            metrics.grid_remove()

        launchpad = ttk.Frame(content, style="Panel.TFrame")
        launchpad.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        ttk.Label(
            launchpad, text=self._local_ui("launch_title"), style="Muted.TLabel",
            font=("TkDefaultFont", 8, "bold"),
        ).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 7))
        self._launch_buttons: list[ttk.Button] = []
        self._launch_compact = False
        for column in range(4):
            launchpad.columnconfigure(column, weight=1, uniform="launch-actions")
        for column, (key, command) in enumerate((
            ("launch_security", lambda: self._send_text("security check")),
            ("launch_review", self._open_code_review),
            ("launch_ocr", self._choose_ocr_image),
            ("launch_focus", self._start_focus_session),
        )):
            launch_button = ttk.Button(
                launchpad, text=self._local_ui(key), style="Launch.TButton", command=command,
            )
            self._launch_buttons.append(launch_button)
            launch_button.grid(row=1, column=column, sticky="ew", padx=(0 if column == 0 else 6, 0))
            if key == "launch_review":
                self._online_review_launch = launch_button
        launchpad.bind("<Configure>", self._layout_launch_buttons, add="+")

        conversation = ttk.Frame(content, style="Panel.TFrame")
        conversation.grid(row=3, column=0, sticky="nsew")
        conversation.rowconfigure(0, weight=1)
        conversation.columnconfigure(0, weight=1)
        self._local_chat = tk.Text(
            conversation, wrap="word", state="disabled", relief="flat",
            background=COLORS["panel"], foreground=COLORS["text"],
            insertbackground=COLORS["text"], padx=12, pady=12,
            font=("TkDefaultFont", max(9, round(11 * self._text_scale()))),
            spacing1=max(2, round(3 * self._text_scale())),
            spacing3=max(4, round(8 * self._text_scale())),
        )
        scroll = ttk.Scrollbar(conversation, command=self._local_chat.yview)
        self._local_chat.configure(yscrollcommand=scroll.set)
        self._local_chat.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self._local_chat.tag_configure(
            "assistant", foreground=COLORS["accent"],
            font=("TkDefaultFont", max(9, round(10 * self._text_scale())), "bold"),
        )
        self._local_chat.tag_configure(
            "user", foreground=COLORS["accent_hover"],
            font=("TkDefaultFont", max(9, round(10 * self._text_scale())), "bold"),
        )
        self._local_chat.tag_configure(
            "timestamp", foreground=COLORS["muted"],
            font=("TkDefaultFont", max(8, round(8 * self._text_scale()))),
        )
        self._local_chat.tag_configure(
            "assistant_body", foreground=COLORS["text"],
            lmargin1=12, lmargin2=12, rmargin=24,
            spacing1=4, spacing3=14,
        )
        self._local_chat.tag_configure(
            "user_body", foreground=COLORS["text"],
            lmargin1=24, lmargin2=24, rmargin=12,
            spacing1=4, spacing3=14,
        )
        if not self._visible_messages:
            self._append_local_message("assistant", self._local_ui("online_intro" if self.online else "offline_intro"))
            self._append_local_message("assistant", self._local_ui("online_help" if self.online else "offline_help"))
        else:
            for speaker, message in self._visible_messages:
                self._render_local_message(speaker, message)

        composer = ttk.Frame(content, style="Panel.TFrame")
        composer.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        composer.columnconfigure(0, weight=1)
        compose_frame = tk.Frame(
            composer, background=COLORS["panel_light"], borderwidth=0,
            highlightbackground=COLORS["border"], highlightcolor=COLORS["accent"],
            highlightthickness=1,
        )
        compose_frame.grid(row=0, column=0, sticky="ew")
        compose_frame.columnconfigure(0, weight=1)
        self._local_message_entry = tk.Text(
            compose_frame, height=2, wrap="word", undo=True,
            background=COLORS["panel_light"], foreground=COLORS["text"],
            insertbackground=COLORS["text"], relief="flat", borderwidth=0,
            highlightthickness=0, padx=10, pady=8,
            font=("TkDefaultFont", max(9, round(10 * self._text_scale()))),
        )
        self._local_message_entry.grid(
            row=0, column=0, columnspan=2, sticky="ew", padx=(1, 0), pady=(1, 0),
        )
        self._composer_placeholder = tk.Label(
            compose_frame, text=self._local_ui("composer_placeholder"),
            background=COLORS["panel_light"], foreground=COLORS["muted"],
            font=("TkDefaultFont", max(9, round(10 * self._text_scale()))),
            anchor="nw", cursor="xterm",
        )
        self._composer_placeholder.place(x=11, y=9)
        self._composer_placeholder.bind(
            "<Button-1>", lambda _event: self._local_message_entry.focus_set(),
        )
        self._local_message_entry.bind("<KeyRelease>", self._update_composer_placeholder, add="+")
        self._local_message_entry.bind("<FocusIn>", self._update_composer_placeholder, add="+")
        self._local_message_entry.bind("<FocusOut>", self._update_composer_placeholder, add="+")
        compose_scroll = ttk.Scrollbar(
            compose_frame, orient="vertical", command=self._local_message_entry.yview,
        )
        self._local_message_entry.configure(yscrollcommand=compose_scroll.set)
        compose_scroll.grid(row=0, column=2, sticky="ns", pady=(1, 0))
        self._local_message_entry.bind("<Control-Return>", self._send_local_entry)
        self._local_message_entry.bind("<Control-KP_Enter>", self._send_local_entry)
        self._local_message_entry.bind("<KeyPress-Up>", self._navigate_local_history)
        self._local_message_entry.bind("<KeyPress-Down>", self._navigate_local_history)
        compose_actions = tk.Frame(
            compose_frame, background=COLORS["panel_light"], borderwidth=0,
        )
        compose_actions.grid(
            row=1, column=0, columnspan=3, sticky="ew", padx=7, pady=(2, 6),
        )
        compose_actions.columnconfigure(1, weight=1)
        self._local_file_button = ttk.Button(
            compose_actions, text="+", width=3, style="Quiet.TButton",
            command=self._open_file,
        )
        self._local_file_button.grid(row=0, column=0, sticky="w")
        self._analyze_button = ttk.Button(
            compose_actions, text=self._local_ui("analyze_chat"), style="Quiet.TButton",
            command=self._analyze_composer,
        )
        self._analyze_button.grid(row=0, column=2, sticky="e", padx=(0, 8))
        self._local_voice_button = ttk.Button(
            compose_actions, text=f"🎙 {self._local_ui('voice')}", style="Quiet.TButton",
            command=self._listen_local,
        )
        self._local_voice_button.grid(row=0, column=3, sticky="e", padx=(0, 8))
        self._local_send_button = ttk.Button(
            compose_actions, text=self._local_ui("send"), style="Accent.TButton", command=self._send_local,
        )
        self._local_send_button.grid(row=0, column=4, sticky="e")
        self._local_message_entry.focus_set()
        self._update_composer_placeholder()

        self._local_status = tk.StringVar(value=self._local_ui("ready_online" if self.online else "ready_offline"))
        footer = ttk.Frame(content, style="Panel.TFrame")
        footer.grid(row=5, column=0, sticky="ew", pady=(9, 0))
        ttk.Label(
            footer, textvariable=self._local_status, style="Muted.TLabel",
        ).pack(side="left", anchor="w")
        self._focus_label = tk.StringVar(value="Focus ready · 25:00")
        ttk.Label(footer, textvariable=self._focus_label, style="Muted.TLabel").pack(side="left", padx=(12, 0))
        self._focus_button = ttk.Button(footer, text="Start focus", style="Quiet.TButton",
                                        command=self._toggle_focus_session)
        self._focus_button.pack(side="left", padx=(8, 0))
        ttk.Button(footer, text="Reset", style="Quiet.TButton",
                   command=self._reset_focus_session).pack(side="left", padx=(5, 0))
        actions = ttk.Frame(footer, style="Panel.TFrame")
        actions.pack(side="right", anchor="e")
        self._export_ocr_button = ttk.Button(
            actions, text=self._local_ui("export_ocr"), style="Quiet.TButton",
            command=self._export_ocr_text,
            state="normal" if self._last_ocr_text else "disabled",
        )
        self._export_ocr_button.pack(side="left", padx=(0, 6))
        self._save_ai_reply_button = ttk.Button(
            actions, text=self._local_ui("save_ai_reply"), style="Quiet.TButton",
            command=self._save_ai_reply,
            state="normal" if self._last_ai_reply else "disabled",
        )
        self._save_ai_reply_button.pack(side="left")
        self._refresh_mode_controls()

    def _layout_local_metric_cards(self, event: tk.Event) -> None:
        compact = event.width < 650
        if compact == self._local_metrics_compact:
            return
        self._local_metrics_compact = compact
        columns = 2 if compact else 3
        for column in range(3):
            event.widget.columnconfigure(column, weight=1 if column < columns else 0)
        for index, card in enumerate(self._local_metric_cards):
            row, column = divmod(index, columns)
            card.grid(
                row=row, column=column, sticky="ew",
                padx=(0 if column == 0 else 5, 0), pady=(0 if row == 0 else 6, 0),
            )

    def _layout_launch_buttons(self, event: tk.Event) -> None:
        compact = event.width < 650
        if compact == self._launch_compact:
            return
        self._launch_compact = compact
        columns = 2 if compact else 4
        for column in range(4):
            event.widget.columnconfigure(
                column, weight=1 if column < columns else 0,
                uniform="launch-actions",
            )
        for index, button in enumerate(self._launch_buttons):
            row, column = divmod(index, columns)
            button.grid(
                row=row + 1, column=column, sticky="ew",
                padx=(0 if column == 0 else 6, 0), pady=(0 if row == 0 else 6, 0),
            )

    def _scrollable_settings_tab(
        self, tabs: ttk.Notebook, title: str,
    ) -> tuple[ttk.Frame, tk.Canvas]:
        """Add a settings page whose content scrolls vertically in a small window."""
        page = ttk.Frame(tabs, style="Panel.TFrame")
        page.rowconfigure(0, weight=1)
        page.columnconfigure(0, weight=1)
        canvas = tk.Canvas(
            page, background=COLORS["panel"], highlightthickness=0, borderwidth=0,
        )
        scrollbar = ttk.Scrollbar(page, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        content = ttk.Frame(canvas, style="Panel.TFrame", padding=16)
        content_window = canvas.create_window((0, 0), window=content, anchor="nw")

        def update_scroll_region(_event: tk.Event | None = None) -> None:
            canvas.configure(scrollregion=canvas.bbox("all"))

        def fit_content_width(event: tk.Event) -> None:
            canvas.itemconfigure(content_window, width=event.width)

        content.bind("<Configure>", update_scroll_region)
        canvas.bind("<Configure>", fit_content_width)
        tabs.add(page, text=title)
        return content, canvas

    def _open_settings(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("B.U.T.L.E.R. — " + self._local_ui("settings"))
        window.transient(self.root)
        scale = max(1.0, self._text_scale())
        width = min(round(620 * scale), max(1, window.winfo_screenwidth() - 40))
        height = min(round(660 * scale), max(1, window.winfo_screenheight() - 80))
        window.geometry(f"{width}x{height}")
        window.minsize(min(560, width), min(500, height))
        window.configure(bg=COLORS["background"])
        panel = ttk.Frame(window, style="Panel.TFrame", padding=12)
        panel.pack(fill="both", expand=True, padx=12, pady=12)
        panel.rowconfigure(0, weight=1)
        panel.columnconfigure(0, weight=1)
        settings_canvas = tk.Canvas(
            panel, background=COLORS["panel"], highlightthickness=0, borderwidth=0,
        )
        settings_scrollbar = ttk.Scrollbar(
            panel, orient="vertical", command=settings_canvas.yview,
        )
        settings_canvas.configure(yscrollcommand=settings_scrollbar.set)
        settings_canvas.grid(row=0, column=0, sticky="nsew")
        settings_scrollbar.grid(row=0, column=1, sticky="ns")
        settings_content = ttk.Frame(settings_canvas, style="Panel.TFrame", padding=8)
        settings_content_window = settings_canvas.create_window(
            (0, 0), window=settings_content, anchor="nw",
        )

        def update_settings_scroll_region(_event: tk.Event | None = None) -> None:
            settings_canvas.configure(scrollregion=settings_canvas.bbox("all"))

        def fit_settings_content_width(event: tk.Event) -> None:
            settings_canvas.itemconfigure(settings_content_window, width=event.width)

        settings_content.bind("<Configure>", update_settings_scroll_region)
        settings_canvas.bind("<Configure>", fit_settings_content_width)
        content_panel = settings_content
        ttk.Label(content_panel, text=self._local_ui("settings"), style="Title.TLabel").pack(anchor="w", pady=(0, 12))

        profile_name = tk.StringVar(value=str(self.preferences["profile_name"]))
        profile_nickname = tk.StringVar(value=str(self.preferences["profile_nickname"]))
        profile_about = tk.StringVar(value=str(self.preferences["profile_about"]))
        profile_image = tk.StringVar(value=str(self.preferences["profile_image"]))
        profile_language = tk.StringVar(
            value=LANGUAGE_NAMES.get(str(self.preferences["language"]), "English"),
        )
        profile_created_at = tk.StringVar(value=str(self.preferences["profile_created_at"]))
        profile_frame = ttk.Frame(content_panel, style="Panel.TFrame")
        profile_frame.pack(fill="x", pady=(0, 8))
        ttk.Label(
            profile_frame, text=self._local_ui("profile"), style="Panel.TLabel",
            font=("TkDefaultFont", 10, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
        profile_photo_preview = ttk.Label(
            profile_frame, text=self._local_ui("profile_photo_empty"),
            style="Muted.TLabel", anchor="center", width=12,
        )
        profile_photo_preview.grid(row=1, column=0, rowspan=3, sticky="nw", padx=(0, 10))
        profile_fields = ttk.Frame(profile_frame, style="Panel.TFrame")
        profile_fields.grid(row=1, column=1, sticky="nsew")
        profile_frame.columnconfigure(1, weight=1)
        ttk.Label(
            profile_fields, text=self._local_ui("profile_name"), style="Muted.TLabel",
        ).pack(anchor="w")
        ttk.Entry(profile_fields, textvariable=profile_name).pack(fill="x", pady=(2, 5))
        ttk.Label(
            profile_fields, text=self._local_ui("profile_nickname"), style="Muted.TLabel",
        ).pack(anchor="w")
        ttk.Entry(profile_fields, textvariable=profile_nickname).pack(fill="x", pady=(2, 5))
        ttk.Label(
            profile_fields, text=self._local_ui("profile_language"), style="Muted.TLabel",
        ).pack(anchor="w")
        ttk.Combobox(
            profile_fields, textvariable=profile_language,
            values=tuple(LANGUAGE_NAMES.values()), state="readonly",
        ).pack(fill="x", pady=(2, 5))
        ttk.Label(
            profile_fields, text=self._local_ui("profile_about"), style="Muted.TLabel",
        ).pack(anchor="w")
        ttk.Entry(profile_fields, textvariable=profile_about).pack(fill="x", pady=(2, 5))
        profile_photo_buttons = ttk.Frame(profile_fields, style="Panel.TFrame")
        profile_photo_buttons.pack(fill="x")

        def set_profile_photo(path: str) -> None:
            if not path:
                self._profile_settings_photo = None
                profile_photo_preview.configure(
                    image="", text=self._local_ui("profile_photo_empty"),
                )
                profile_image.set("")
                return
            try:
                photo = self._load_profile_avatar(path, 64)
            except (OSError, tk.TclError):
                messagebox.showerror(
                    self._local_ui("profile"), self._local_ui("profile_photo_invalid"),
                    parent=window,
                )
                return
            self._profile_settings_photo = photo
            profile_photo_preview.configure(image=photo, text="")
            profile_image.set(path)

        def choose_profile_photo() -> None:
            selected = filedialog.askopenfilename(
                parent=window,
                title=self._local_ui("profile_photo"),
                filetypes=(("PNG and GIF images", ("*.png", "*.gif")),),
            )
            if selected:
                set_profile_photo(str(Path(selected).expanduser().resolve()))

        ttk.Button(
            profile_photo_buttons, text=self._local_ui("profile_photo"),
            style="Quiet.TButton", command=choose_profile_photo,
        ).pack(side="left")
        ttk.Button(
            profile_photo_buttons, text=self._local_ui("profile_photo_remove"),
            style="Quiet.TButton", command=lambda: set_profile_photo(""),
        ).pack(side="left", padx=(6, 0))
        ttk.Label(
            profile_frame, text=self._local_ui("profile_local_note"),
            style="Muted.TLabel",
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Label(
            profile_frame,
            text=f"{self._local_ui('profile_created')}: {profile_created_at.get()}",
            style="Muted.TLabel",
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(2, 0))
        saved_profile_image = str(self.preferences["profile_image"])
        if saved_profile_image:
            try:
                self._profile_settings_photo = self._load_profile_avatar(saved_profile_image, 64)
                profile_photo_preview.configure(image=self._profile_settings_photo, text="")
            except (OSError, tk.TclError) as exc:
                log.warning("Could not load saved profile image (%s)", type(exc).__name__)
                self._profile_settings_photo = None

        ai_key_status = tk.StringVar(value=self._local_ui(
            "ai_key_status_saved" if self._ai_key_is_configured() else "ai_key_status_missing",
        ))
        ttk.Label(content_panel, textvariable=ai_key_status, style="Muted.TLabel").pack(anchor="w", pady=(0, 8))
        ttk.Button(
            content_panel, text=self._local_ui("ai_key_setup"), style="Quiet.TButton",
            command=lambda: self._open_ai_key_setup(
                status_changed=lambda: ai_key_status.set(self._local_ui(
                    "ai_key_status_saved" if self._ai_key_is_configured() else "ai_key_status_missing",
                )),
            ),
        ).pack(anchor="w", pady=(0, 10))
        tabs = ttk.Notebook(content_panel)
        tabs.pack(fill="both", expand=True)

        general, general_scroll = self._scrollable_settings_tab(
            tabs, self._local_ui("general_tab"),
        )
        voice_settings, voice_scroll = self._scrollable_settings_tab(
            tabs, self._local_ui("voice_tab"),
        )
        network, network_scroll = self._scrollable_settings_tab(
            tabs, self._local_ui("network_tab"),
        )
        permissions, permissions_scroll = self._scrollable_settings_tab(
            tabs, self._local_ui("permissions_tab"),
        )
        security, security_scroll = self._scrollable_settings_tab(
            tabs, self._local_ui("security_tab"),
        )
        feedback, feedback_scroll = self._scrollable_settings_tab(
            tabs, self._local_ui("feedback_tab"),
        )
        licensing, license_scroll = self._scrollable_settings_tab(
            tabs, self._local_ui("license_tab"),
        )
        settings_scrolls = (
            general_scroll, voice_scroll, network_scroll, permissions_scroll, security_scroll,
            feedback_scroll, license_scroll, settings_canvas,
        )

        def scroll_settings(event: tk.Event) -> str | None:
            pointer_widget = window.winfo_containing(event.x_root, event.y_root)
            canvas = None
            while pointer_widget is not None:
                if pointer_widget in settings_scrolls:
                    canvas = pointer_widget
                    break
                pointer_widget = getattr(pointer_widget, "master", None)
            if canvas is None:
                return None
            if getattr(event, "num", None) == 4:
                amount = -1
            elif getattr(event, "num", None) == 5:
                amount = 1
            else:
                delta = getattr(event, "delta", 0)
                if not delta:
                    return None
                amount = -1 if delta > 0 else 1
            canvas.yview_scroll(amount, "units")
            return "break"

        scroll_bind_tag = f"ButlerSettingsWheel{id(window)}"

        def tag_scroll_widgets(widget: tk.Misc) -> None:
            widget.bindtags((scroll_bind_tag, *widget.bindtags()))
            for child in widget.winfo_children():
                tag_scroll_widgets(child)

        color_choices = ("background", "panel", "panel_light", "border", "text", "muted", "accent")
        self._setting_vars: dict[str, tk.Variable] = {
            "profile_name": profile_name,
            "profile_nickname": profile_nickname,
            "profile_about": profile_about,
            "profile_image": profile_image,
            "theme": tk.StringVar(value=self.theme_name),
            "color_target": tk.StringVar(value=self._local_ui("color_accent")),
            "text_size": tk.StringVar(value=self._local_ui(
                "size_" + str(self.preferences.get("text_size", "comfortable")),
            )),
            "work_mode": tk.StringVar(
                value=display_work_mode(str(self.preferences["work_mode"]), get_lang()),
            ),
            "personality": tk.StringVar(value=self._local_ui(
                "personality_" + {
                    "Gentleman": "gentleman",
                    "Analyst": "analyst",
                    "Witty Butler": "witty",
                    "Executive": "executive",
                }.get(str(self.preferences.get("personality", "Gentleman")), "gentleman"),
            )),
            "language": profile_language,
            "browser": tk.StringVar(value=str(self.preferences["browser"])),
            "tor_search": tk.BooleanVar(value=bool(self.preferences["tor_search"])),
            "system_monitor": tk.BooleanVar(value=self._monitor_allowed),
            "proxy_url": tk.StringVar(value=str(self.preferences["proxy_url"])),
            "speech_enabled": tk.BooleanVar(value=bool(self.preferences["speech_enabled"])),
            "speech_provider": tk.StringVar(),
            "speech_rate": tk.IntVar(value=int(self.preferences["speech_rate"])),
            "speech_volume": tk.DoubleVar(value=float(self.preferences["speech_volume"])),
            "elevenlabs_voice_id": tk.StringVar(
                value=str(self.preferences["elevenlabs_voice_id"]),
            ),
            "elevenlabs_api_key": tk.StringVar(),
        }
        voice_provider_choices = {
            self._local_ui("voice_provider_system"): "system",
            self._local_ui("voice_provider_elevenlabs"): "elevenlabs",
        }
        self._voice_provider_choices = voice_provider_choices
        current_provider = str(self.preferences["speech_provider"])
        self._setting_vars["speech_provider"].set(next(
            (label for label, provider in voice_provider_choices.items()
             if provider == current_provider),
            self._local_ui("voice_provider_system"),
        ))
        self._elevenlabs_key_status = tk.StringVar(value=self._local_ui(
            "elevenlabs_key_saved" if secrets.load_elevenlabs_key()
            else "elevenlabs_key_missing",
        ))
        try:
            installed_voices = available_speech_voices()
        except VoiceUnavailable:
            installed_voices = []
        voice_choices = {self._local_ui("voice_auto"): "auto"}
        for voice_id, voice_name in installed_voices:
            display_name = f"{voice_name} ({voice_id})"
            voice_choices[display_name] = voice_id
        selected_voice = str(self.preferences["speech_voice"])
        selected_voice_display = next(
            (label for label, voice_id in voice_choices.items() if voice_id == selected_voice),
            self._local_ui("voice_auto"),
        )
        self._setting_vars["speech_voice"] = tk.StringVar(value=selected_voice_display)
        self._speech_voice_choices = voice_choices
        theme_color_edits = copy.deepcopy(self.preferences.get("theme_colors", {}))
        if not isinstance(theme_color_edits, dict):
            theme_color_edits = {}
        for theme_name, colors in theme_color_edits.items():
            if not isinstance(colors, dict):
                theme_color_edits[theme_name] = {}
        self._pending_theme_color_edits = theme_color_edits
        theme_color_edits.setdefault(self.theme_name, {})
        if self.preferences.get("accent_color") and "accent" not in theme_color_edits[self.theme_name]:
            theme_color_edits[self.theme_name]["accent"] = str(self.preferences["accent_color"])

        def theme_color(theme_name: str, key: str) -> str:
            base = THEMES.get(theme_name, THEMES["Dark"])
            return str(theme_color_edits.get(theme_name, {}).get(key, base[key]))

        def selected_color_target() -> str:
            display = str(self._setting_vars["color_target"].get())
            return next((key for key in color_choices if self._local_ui("color_" + key) == display), "accent")

        theme_picker = self._setting_picker(
            general, self._local_ui("theme_label"), self._setting_vars["theme"], tuple(THEMES),
        )
        theme_preview = tk.Canvas(
            general, height=26, background=COLORS["panel"], highlightthickness=0,
        )
        theme_preview.pack(fill="x", pady=(0, 3))
        theme_preview.configure(cursor="hand2")

        def draw_theme_preview(_event: tk.Event | None = None, *_trace_info: str) -> None:
            selected = str(self._setting_vars["theme"].get())
            palette = THEMES.get(selected, THEMES["Dark"])
            theme_preview.delete("all")
            theme_preview.update_idletasks()
            width = max(theme_preview.winfo_width(), 180)
            color_keys = ("background", "panel", "panel_light", "border", "text", "muted", "accent")
            swatch_width = width / len(color_keys)
            target = selected_color_target()
            for index, key in enumerate(color_keys):
                color = theme_color(selected, key)
                theme_preview.create_rectangle(
                    index * swatch_width + 1, 2, (index + 1) * swatch_width - 2, 24,
                    fill=color, outline=COLORS["text"] if target == key else palette["border"],
                    width=3 if target == key else 1, tags=(f"theme-color-{key}",),
                )

        def theme_selected(event: tk.Event | None = None) -> None:
            selected_theme = str(self._setting_vars["theme"].get())
            target = selected_color_target()
            self._setting_vars["selected_color"].set(theme_color(selected_theme, target))
            draw_theme_preview(event)

        theme_picker.bind("<<ComboboxSelected>>", theme_selected)
        theme_preview.bind("<Button-1>", lambda event: choose_theme_color_bar(event))
        theme_preview.bind("<Configure>", draw_theme_preview)
        draw_theme_preview()
        ttk.Label(general, text=self._local_ui("choose_color_part"), style="Muted.TLabel").pack(
            anchor="w", pady=(0, 4),
        )
        color_picker = ttk.Combobox(
            general, textvariable=self._setting_vars["color_target"], state="readonly",
            values=tuple(self._local_ui("color_" + key) for key in color_choices),
        )
        color_picker.pack(fill="x", pady=(0, 5))
        color_picker.current(color_choices.index("accent"))
        color_picker.bind("<<ComboboxSelected>>", lambda _event: color_target_selected())
        self._setting_vars["selected_color"] = tk.StringVar(value=theme_color(self.theme_name, "accent"))

        def choose_theme_color_bar(event: tk.Event) -> None:
            width = max(theme_preview.winfo_width(), 180)
            color_keys = ("background", "panel", "panel_light", "border", "text", "muted", "accent")
            index = min(len(color_keys) - 1, max(0, int(event.x / (width / len(color_keys)))))
            self._setting_vars["color_target"].set(self._local_ui("color_" + color_keys[index]))
            self._setting_vars["selected_color"].set(
                theme_color(str(self._setting_vars["theme"].get()), color_keys[index]),
            )
            draw_theme_preview()

        def color_target_selected() -> None:
            target = selected_color_target()
            self._setting_vars["selected_color"].set(
                theme_color(str(self._setting_vars["theme"].get()), target),
            )
            draw_theme_preview()

        color_wheel = tk.Canvas(
            general, width=170, height=116, background=COLORS["panel"], highlightthickness=0,
        )
        color_wheel.pack(anchor="w", pady=(0, 4))
        palette_colors = (
            "#ef4444", "#f97316", "#f59e0b", "#eab308", "#84cc16", "#22c55e",
            "#10b981", "#14b8a6", "#06b6d4", "#0ea5e9", "#3b82f6", "#6366f1",
            "#8b5cf6", "#a855f7", "#d946ef", "#ec4899", "#f43f5e",
        )
        color_wheel_ids: list[tuple[int, str]] = []

        def draw_color_wheel(_event: tk.Event | None = None, *_trace_info: str) -> None:
            color_wheel.delete("all")
            color_wheel_ids.clear()
            width = max(170, color_wheel.winfo_width())
            center_x, center_y = width / 2, 58
            radius = 42
            selected = str(self._setting_vars["selected_color"].get()).lower()
            for index, color in enumerate(palette_colors):
                angle = (index / len(palette_colors)) * 2 * math.pi - math.pi / 2
                center = center_x + math.cos(angle) * radius
                center_y_at = center_y + math.sin(angle) * radius
                outline = COLORS["text"] if selected == color else COLORS["border"]
                circle_id = color_wheel.create_oval(
                    center - 9, center_y_at - 9, center + 9, center_y_at + 9, fill=color,
                    outline=outline, width=3 if selected == color else 1,
                )
                color_wheel_ids.append((circle_id, color))

        def choose_palette_color(event: tk.Event) -> None:
            closest = color_wheel.find_closest(event.x, event.y)
            if not closest:
                return
            selected_color = next((color for item, color in color_wheel_ids if item == closest[0]), None)
            if selected_color:
                self._setting_vars["selected_color"].set(selected_color)
                draw_color_wheel()

        color_wheel.bind("<Configure>", draw_color_wheel)
        color_wheel.bind("<Button-1>", choose_palette_color)
        draw_color_wheel()

        def choose_custom_color() -> None:
            _rgb, selected_color = colorchooser.askcolor(
                color=str(self._setting_vars["selected_color"].get()),
                title=self._local_ui("choose_color_part"), parent=window,
            )
            if selected_color:
                self._setting_vars["selected_color"].set(selected_color.lower())
                draw_color_wheel()

        custom_color_row = ttk.Frame(general, style="Panel.TFrame")
        custom_color_row.pack(fill="x", pady=(0, 12))
        self._accent_preview = tk.Canvas(
            custom_color_row, width=26, height=22, background=COLORS["panel"], highlightthickness=0,
        )
        self._accent_preview.pack(side="left", padx=(0, 8))

        def draw_accent_preview(*_args: object) -> None:
            selected = str(self._setting_vars["selected_color"].get())
            self._accent_preview.delete("all")
            self._accent_preview.create_oval(2, 2, 22, 22, fill=selected, outline=COLORS["border"])

        def update_selected_theme_color(*_args: str) -> None:
            selected_theme = str(self._setting_vars["theme"].get())
            target = selected_color_target()
            theme_color_edits.setdefault(selected_theme, {})[target] = str(
                self._setting_vars["selected_color"].get(),
            )
            draw_theme_preview()

        self._setting_vars["selected_color"].trace_add("write", draw_accent_preview)
        self._setting_vars["selected_color"].trace_add("write", draw_color_wheel)
        self._setting_vars["selected_color"].trace_add("write", update_selected_theme_color)
        draw_accent_preview()
        ttk.Button(
            custom_color_row, text=self._local_ui("custom_color"), style="Quiet.TButton",
            command=choose_custom_color,
        ).pack(side="left")
        self._setting_picker(general, self._local_ui("browser_label"), self._setting_vars["browser"],
                             ("System default", "Firefox", "Chrome", "Tor Browser"))
        profile_picker = self._setting_picker(
            general, self._local_ui("work_profile_label"), self._setting_vars["work_mode"],
            tuple(display_work_mode(mode, get_lang()) for mode in WORK_MODES),
        )
        profile_preview = tk.StringVar(
            value=PROFILE_DESCRIPTIONS.get(
                parse_work_mode(str(self._setting_vars["work_mode"].get()), get_lang()),
                PROFILE_DESCRIPTIONS["General"],
            ),
        )
        ttk.Label(
            general, textvariable=profile_preview, style="Muted.TLabel",
            wraplength=500, justify="left",
        ).pack(anchor="w", pady=(0, 12))

        def update_profile_preview(_event: tk.Event | None = None) -> None:
            mode = parse_work_mode(str(self._setting_vars["work_mode"].get()), get_lang())
            profile_preview.set(PROFILE_DESCRIPTIONS.get(mode, PROFILE_DESCRIPTIONS["General"]))

        profile_picker.bind("<<ComboboxSelected>>", update_profile_preview)
        personality_keys = ("gentleman", "analyst", "witty", "executive")
        self._setting_picker(
            general, self._local_ui("personality_label"), self._setting_vars["personality"],
            tuple(self._local_ui("personality_" + key) for key in personality_keys),
        )
        ttk.Label(
            general, text=self._local_ui("personality_hint"), style="Muted.TLabel",
            wraplength=500, justify="left",
        ).pack(anchor="w", pady=(0, 12))
        self._setting_picker(
            general, self._local_ui("display_size"), self._setting_vars["text_size"],
            tuple(self._local_ui("size_" + size) for size in ("compact", "comfortable", "large")),
        )
        ttk.Label(general, text="Profiles tune AI answers for the kind of work you’re doing.",
                  style="Muted.TLabel", wraplength=500).pack(anchor="w", pady=(0, 8))
        ttk.Label(general, text="Browser choice applies to B.U.T.L.E.R. search and open-site commands.",
                  style="Muted.TLabel", wraplength=500).pack(anchor="w", pady=(8, 0))

        ttk.Checkbutton(
            voice_settings, text=self._local_ui("voice_output_enabled"),
            variable=self._setting_vars["speech_enabled"],
        ).pack(anchor="w", pady=(0, 12))
        voice_provider_picker = self._setting_picker(
            voice_settings, self._local_ui("voice_provider_label"),
            self._setting_vars["speech_provider"], tuple(voice_provider_choices),
        )
        ttk.Label(
            voice_settings, text=self._local_ui("voice_name_label"), style="Muted.TLabel",
        ).pack(anchor="w")
        voice_picker = ttk.Combobox(
            voice_settings, textvariable=self._setting_vars["speech_voice"],
            values=tuple(voice_choices), state="readonly",
        )
        voice_picker.pack(fill="x", pady=(4, 12))
        ttk.Label(
            voice_settings, text=self._local_ui("voice_settings_hint"),
            style="Muted.TLabel", wraplength=500, justify="left",
        ).pack(anchor="w", pady=(0, 12))
        ttk.Label(
            voice_settings, text=self._local_ui("edge_tts_privacy"),
            style="Muted.TLabel", wraplength=500, justify="left",
        ).pack(anchor="w", pady=(0, 12))
        ttk.Label(
            voice_settings, text=self._local_ui("elevenlabs_voice_id"),
            style="Muted.TLabel",
        ).pack(anchor="w")
        elevenlabs_voice_entry = ttk.Entry(
            voice_settings, textvariable=self._setting_vars["elevenlabs_voice_id"],
        )
        elevenlabs_voice_entry.pack(fill="x", pady=(4, 12))

        def update_voice_provider(_event: tk.Event | None = None) -> None:
            provider = self._voice_provider_choices.get(
                str(self._setting_vars["speech_provider"].get()), "system",
            )
            voice_picker.configure(state="readonly" if provider == "system" else "disabled")
            elevenlabs_voice_entry.configure(
                state="normal" if provider == "elevenlabs" else "disabled",
            )

        voice_provider_picker.bind("<<ComboboxSelected>>", update_voice_provider)
        update_voice_provider()
        ttk.Label(
            voice_settings, text=self._local_ui("elevenlabs_key_label"),
            style="Muted.TLabel",
        ).pack(anchor="w")
        elevenlabs_key_entry = ttk.Entry(
            voice_settings, textvariable=self._setting_vars["elevenlabs_api_key"],
            show="•",
        )
        elevenlabs_key_entry.pack(fill="x", pady=(4, 6))
        ttk.Label(
            voice_settings, textvariable=self._elevenlabs_key_status,
            style="Muted.TLabel", wraplength=500, justify="left",
        ).pack(anchor="w", pady=(0, 8))

        def save_elevenlabs_key() -> None:
            key = str(self._setting_vars["elevenlabs_api_key"].get()).strip()
            if not key:
                messagebox.showwarning(
                    self._local_ui("elevenlabs_key_label"),
                    self._local_ui("elevenlabs_key_required"), parent=window,
                )
                elevenlabs_key_entry.focus_set()
                return
            try:
                secrets.save_elevenlabs_key(key)
            except OSError as exc:
                messagebox.showerror(
                    self._local_ui("elevenlabs_key_label"), str(exc), parent=window,
                )
                return
            self._setting_vars["elevenlabs_api_key"].set("")
            self._elevenlabs_key_status.set(self._local_ui("elevenlabs_key_saved"))

        def remove_elevenlabs_key() -> None:
            try:
                secrets.delete_elevenlabs_key()
            except OSError as exc:
                messagebox.showerror(
                    self._local_ui("elevenlabs_key_label"), str(exc), parent=window,
                )
                return
            self._setting_vars["elevenlabs_api_key"].set("")
            self._elevenlabs_key_status.set(self._local_ui("elevenlabs_key_missing"))

        elevenlabs_key_actions = ttk.Frame(voice_settings, style="Panel.TFrame")
        elevenlabs_key_actions.pack(fill="x", pady=(0, 12))
        ttk.Button(
            elevenlabs_key_actions, text=self._local_ui("elevenlabs_key_save"),
            style="Quiet.TButton", command=save_elevenlabs_key,
        ).pack(side="left")
        ttk.Button(
            elevenlabs_key_actions, text=self._local_ui("elevenlabs_key_remove"),
            style="Quiet.TButton", command=remove_elevenlabs_key,
        ).pack(side="left", padx=(8, 0))
        ttk.Label(
            voice_settings, text=self._local_ui("elevenlabs_privacy"),
            style="Muted.TLabel", wraplength=500, justify="left",
        ).pack(anchor="w", pady=(0, 14))

        rate_label = tk.StringVar(value=f'{self._local_ui("voice_rate_label")}: {self._setting_vars["speech_rate"].get()}')
        ttk.Label(voice_settings, textvariable=rate_label, style="Muted.TLabel").pack(anchor="w")
        ttk.Scale(
            voice_settings, from_=80, to=300, variable=self._setting_vars["speech_rate"],
            command=lambda value: rate_label.set(
                f'{self._local_ui("voice_rate_label")}: {round(float(value))}',
            ),
        ).pack(fill="x", pady=(3, 12))

        volume_label = tk.StringVar(value=f'{self._local_ui("voice_volume_label")}: {round(self._setting_vars["speech_volume"].get() * 100)}%')
        ttk.Label(voice_settings, textvariable=volume_label, style="Muted.TLabel").pack(anchor="w")
        ttk.Scale(
            voice_settings, from_=0.0, to=1.0, variable=self._setting_vars["speech_volume"],
            command=lambda value: volume_label.set(
                f'{self._local_ui("voice_volume_label")}: {round(float(value) * 100)}%',
            ),
        ).pack(fill="x", pady=(3, 14))

        def preview_voice() -> None:
            provider = self._voice_provider_choices.get(
                str(self._setting_vars["speech_provider"].get()), "system",
            )
            if not speech_output_available(provider):
                messagebox.showinfo(
                    self._local_ui("voice_tab"),
                    self._ui("voice_output_install") if provider == "system"
                    else self._local_ui("elevenlabs_playback_install"),
                    parent=window,
                )
                return
            if provider == "elevenlabs" and not secrets.load_elevenlabs_key():
                messagebox.showinfo(
                    self._local_ui("voice_tab"),
                    self._local_ui("elevenlabs_key_required"), parent=window,
                )
                return
            language = str(self._setting_vars["language"].get())
            preview_text = self._local_ui("voice_test_ukrainian") if language == LANGUAGE_NAMES["uk"] else self._local_ui("voice_test_english")
            speaker = Speaker(
                enabled=True,
                lang=next((code for code, name in LANGUAGE_NAMES.items() if name == language), "en"),
                voice_id=self._speech_voice_choices.get(str(self._setting_vars["speech_voice"].get()), "auto"),
                rate=int(self._setting_vars["speech_rate"].get()),
                volume=float(self._setting_vars["speech_volume"].get()),
                provider=provider,
                elevenlabs_voice_id=str(
                    self._setting_vars["elevenlabs_voice_id"].get(),
                ).strip(),
                on_error=lambda: self.root.after(
                    0, lambda: messagebox.showwarning(
                        self._local_ui("voice_tab"),
                        self._local_ui("elevenlabs_preview_failed")
                        if provider == "elevenlabs"
                        else self._ui("voice_output_failed"),
                        parent=window,
                    ),
                ),
            )
            speaker.speak(preview_text)
            speaker.close()

        ttk.Button(
            voice_settings, text=self._local_ui("voice_preview"),
            style="Quiet.TButton", command=preview_voice,
        ).pack(anchor="w")

        ttk.Label(network, text="Online access", style="Muted.TLabel").pack(anchor="w")
        ttk.Label(network, text=("Enabled" if self.online else "Disabled") +
                  " · Use the main-screen switch to change modes.", style="Panel.TLabel").pack(anchor="w", pady=(3, 12))
        ttk.Label(network, text="HTTP / HTTPS proxy (optional)", style="Muted.TLabel").pack(anchor="w")
        ttk.Entry(network, textvariable=self._setting_vars["proxy_url"]).pack(fill="x", pady=(4, 8))
        ttk.Label(network, text="Example: http://127.0.0.1:8080. Used for direct B.U.T.L.E.R. API and weather connections, not your browser or Anthropic's server-side web search.",
                  style="Panel.TLabel", wraplength=510).pack(anchor="w")
        ttk.Checkbutton(network, text="Open searches with Tor Browser", variable=self._setting_vars["tor_search"]).pack(anchor="w", pady=(16, 4))
        ttk.Label(network, text="This routes browser pages only. AI and weather traffic use the proxy above or your normal connection; Tor SOCKS proxies are not supported here.",
                  style="Muted.TLabel", wraplength=510).pack(anchor="w")

        ttk.Checkbutton(
            permissions, text="Allow local read-only monitoring (CPU/GPU temperatures, load, memory, disk, network)",
            variable=self._setting_vars["system_monitor"],
        ).pack(anchor="w", pady=(4, 8))
        ttk.Label(permissions, text="Metrics are read from this computer and are not sent to the AI service. Disabling this stops periodic sampling.",
                  style="Panel.TLabel", wraplength=500).pack(anchor="w")
        ttk.Label(permissions, text="Online AI and web access are controlled separately by the main-screen online/offline switch.",
                  style="Muted.TLabel", wraplength=500).pack(anchor="w", pady=(14, 0))
        self._setting_vars["include_memory_online"] = tk.BooleanVar(
            value=bool(self.preferences["include_memory_online"]),
        )
        ttk.Checkbutton(
            permissions, text="Include my saved memories in online AI chats",
            variable=self._setting_vars["include_memory_online"],
        ).pack(anchor="w", pady=(14, 4))
        ttk.Label(permissions, text="Memories are stored locally. When enabled, they are sent with online AI prompts for personalization.",
                  style="Muted.TLabel", wraplength=500).pack(anchor="w")
        self._setting_vars["include_knowledge_online"] = tk.BooleanVar(
            value=bool(self.preferences["include_knowledge_online"]),
        )
        ttk.Checkbutton(
            permissions, text="Allow relevant local knowledge in online AI chats",
            variable=self._setting_vars["include_knowledge_online"],
        ).pack(anchor="w", pady=(14, 4))
        ttk.Label(
            permissions,
            text="The knowledge base stays on this device unless this option is enabled. "
                 "When enabled, matching excerpts may be sent with online prompts.",
            style="Muted.TLabel", wraplength=500,
        ).pack(anchor="w")

        ttk.Label(security, text="Read-only defensive tools", style="Muted.TLabel").pack(anchor="w", pady=(0, 8))
        ttk.Button(
            security, text="Open IOC & network traffic monitor", style="Quiet.TButton",
            command=self._open_network_monitor,
        ).pack(fill="x", pady=4)
        for label, command in (
            ("Run local security check", "security check"),
            ("Show hardening checklist", "security checklist"),
            ("Show safe Kali lab guide", "Kali lab"),
        ):
            ttk.Button(security, text=label, style="Quiet.TButton",
                       command=lambda prompt=command: self._settings_security_action(window, prompt)).pack(fill="x", pady=4)
        ttk.Label(security, text="Checks inspect local settings only; they do not scan networks or change system configuration.",
                  style="Muted.TLabel", wraplength=500).pack(anchor="w", pady=(8, 0))

        ttk.Label(
            feedback, text=self._local_ui("feedback_local_note"),
            style="Panel.TLabel", wraplength=500,
        ).pack(anchor="w", pady=(0, 10))
        category_row = ttk.Frame(feedback, style="Panel.TFrame")
        category_row.pack(fill="x", pady=(0, 8))
        ttk.Label(
            category_row, text=self._local_ui("feedback_category"), style="Muted.TLabel",
        ).pack(side="left", padx=(0, 8))
        feedback_categories = (
            self._local_ui("feedback_general"),
            self._local_ui("feedback_bug"),
            self._local_ui("feedback_idea"),
        )
        feedback_bug_label = feedback_categories[1]
        feedback_category = tk.StringVar(value=feedback_categories[0])
        ttk.Combobox(
            category_row, textvariable=feedback_category, values=feedback_categories,
            state="readonly", width=24,
        ).pack(side="left")
        bug_fields = ttk.Frame(feedback, style="Panel.TFrame")
        priority_row = ttk.Frame(bug_fields, style="Panel.TFrame")
        priority_row.pack(fill="x", pady=(0, 6))
        ttk.Label(
            priority_row, text=self._local_ui("feedback_priority"), style="Muted.TLabel",
        ).pack(side="left", padx=(0, 8))
        priority_choices = (
            self._local_ui("feedback_low"),
            self._local_ui("feedback_normal"),
            self._local_ui("feedback_high"),
        )
        feedback_priority = tk.StringVar(value=priority_choices[1])
        ttk.Combobox(
            priority_row, textvariable=feedback_priority, values=priority_choices,
            state="readonly", width=16,
        ).pack(side="left")
        ttk.Label(
            bug_fields, text=self._local_ui("feedback_steps"), style="Muted.TLabel",
        ).pack(anchor="w", pady=(0, 4))
        feedback_steps = tk.Text(
            bug_fields, height=3, wrap="word", relief="flat", undo=True,
            background=COLORS["panel_light"], foreground=COLORS["text"],
            insertbackground=COLORS["text"], padx=8, pady=8,
        )
        feedback_steps.pack(fill="x", pady=(0, 6))
        screenshot_row = ttk.Frame(bug_fields, style="Panel.TFrame")
        screenshot_row.pack(fill="x", pady=(0, 6))
        screenshot_path = tk.StringVar()
        screenshot_preview = ttk.Label(
            screenshot_row, text="", style="Muted.TLabel", anchor="center",
        )
        screenshot_preview.pack(side="right", padx=(8, 0))
        screenshot_label = ttk.Label(
            screenshot_row, text="", style="Muted.TLabel",
        )
        screenshot_label.pack(side="left", padx=(8, 0))

        def choose_feedback_screenshot() -> None:
            selected = filedialog.askopenfilename(
                parent=window,
                filetypes=[(
                    self._local_ui("feedback_screenshot_types"), "*.png *.gif",
                )],
            )
            if not selected:
                return
            try:
                photo = self._load_profile_avatar(selected, 72)
            except (OSError, tk.TclError):
                messagebox.showerror(
                    self._local_ui("feedback_tab"),
                    self._local_ui("profile_photo_invalid"), parent=window,
                )
                return
            screenshot_path.set(selected)
            screenshot_preview.configure(image=photo, text="")
            screenshot_preview.image = photo
            screenshot_label.configure(text=Path(selected).name)

        def remove_feedback_screenshot() -> None:
            screenshot_path.set("")
            screenshot_preview.configure(image="", text="")
            screenshot_preview.image = None
            screenshot_label.configure(text="")

        ttk.Button(
            screenshot_row, text=self._local_ui("feedback_attach_screenshot"),
            style="Quiet.TButton", command=choose_feedback_screenshot,
        ).pack(side="left")
        ttk.Button(
            screenshot_row, text=self._local_ui("feedback_remove_screenshot"),
            style="Quiet.TButton", command=remove_feedback_screenshot,
        ).pack(side="left", padx=(6, 0))
        include_system_info = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            feedback, text=self._local_ui("feedback_include_system"),
            variable=include_system_info,
        ).pack(anchor="w", pady=(6, 0))
        ttk.Label(
            feedback, text=self._local_ui("feedback_system_privacy"),
            style="Muted.TLabel", wraplength=500,
        ).pack(anchor="w", pady=(0, 8))

        def update_feedback_category(*_args: object) -> None:
            if feedback_category.get() == feedback_bug_label:
                bug_fields.pack(fill="x", after=category_row, pady=(0, 8))
            else:
                bug_fields.pack_forget()

        feedback_category.trace_add("write", update_feedback_category)
        ttk.Label(
            feedback, text=self._local_ui("feedback_prompt"), style="Muted.TLabel",
        ).pack(anchor="w", pady=(0, 4))
        feedback_box = tk.Text(
            feedback, height=12, wrap="word", relief="flat", undo=True,
            background=COLORS["panel_light"], foreground=COLORS["text"],
            insertbackground=COLORS["text"], padx=10, pady=10,
        )
        feedback_box.pack(fill="both", expand=True)
        feedback_footer = ttk.Frame(feedback, style="Panel.TFrame")
        feedback_footer.pack(fill="x", pady=(6, 0))
        feedback_count = tk.StringVar()
        feedback_status = tk.StringVar()
        ttk.Label(
            feedback_footer, textvariable=feedback_count, style="Muted.TLabel",
        ).pack(side="left")
        ttk.Label(
            feedback_footer, textvariable=feedback_status, style="Muted.TLabel",
        ).pack(side="left", padx=(12, 0))

        def update_feedback_count(_event: tk.Event | None = None) -> None:
            feedback_count.set(self._local_ui(
                "feedback_character_count",
                count=len(feedback_box.get("1.0", "end-1c")),
            ))
            feedback_box.edit_modified(False)

        feedback_box.bind("<<Modified>>", update_feedback_count)
        feedback_box.edit_modified(False)
        update_feedback_count()
        ttk.Button(
            feedback, text=self._local_ui("save_feedback"), style="Accent.TButton",
            command=lambda: self._save_feedback(
                feedback_box, feedback_category.get(), feedback_status,
                priority=feedback_priority.get(),
                steps=feedback_steps.get("1.0", "end-1c"),
                attachment=screenshot_path.get(),
                include_system_info=include_system_info.get(),
            ),
        ).pack(anchor="e", pady=(8, 0))
        ttk.Button(
            feedback, text=self._local_ui("feedback_history"), style="Quiet.TButton",
            command=lambda: self._open_feedback_history(window),
        ).pack(anchor="e", pady=(4, 0))

        ttk.Label(licensing, text="B.U.T.L.E.R. Vanilla Edition 1.00",
                  style="Panel.TLabel", font=("TkDefaultFont", 12, "bold")).pack(anchor="w")
        ttk.Label(licensing, text="SPDX-License-Identifier: MIT · Copyright © 2026 B.U.T.L.E.R. contributors",
                  style="Muted.TLabel", wraplength=500).pack(anchor="w", pady=(4, 10))
        ttk.Label(licensing, text=self._local_ui("license_summary") + " Third-party trademarks remain with their owners.",
                  style="Panel.TLabel", wraplength=500, justify="left").pack(anchor="w", pady=(0, 10))
        license_view = tk.Text(licensing, height=15, wrap="word", state="normal",
                               background=COLORS["panel_light"], foreground=COLORS["text"],
                               insertbackground=COLORS["text"], relief="flat", padx=8, pady=8)
        license_scrollbar = ttk.Scrollbar(licensing, orient="vertical", command=license_view.yview)
        license_view.configure(yscrollcommand=license_scrollbar.set)
        license_view.pack(side="left", fill="both", expand=True)
        license_scrollbar.pack(side="right", fill="y")
        try:
            license_text = (Path(__file__).resolve().parents[2] / "LICENSE").read_text(encoding="utf-8")
        except OSError:
            license_text = "See the LICENSE file in the B.U.T.L.E.R. source distribution."
        license_view.insert("1.0", license_text)
        license_view.configure(state="disabled")

        tag_scroll_widgets(content_panel)
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            window.bind_class(scroll_bind_tag, sequence, scroll_settings, add="+")

        def clear_scroll_bindings(event: tk.Event) -> None:
            if event.widget is window:
                for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                    window.unbind_class(scroll_bind_tag, sequence)

        window.bind("<Destroy>", clear_scroll_bindings, add="+")

        buttons = ttk.Frame(panel, style="Panel.TFrame")
        buttons.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        ttk.Button(buttons, text=self._local_ui("close"), style="Quiet.TButton", command=window.destroy).pack(side="right")
        ttk.Button(buttons, text=self._local_ui("apply_settings"), style="Accent.TButton",
                   command=lambda: self._apply_settings(window)).pack(side="right", padx=(0, 8))

    @staticmethod
    def _setting_picker(parent: ttk.Frame, label: str, variable: tk.Variable,
                        choices: tuple[str, ...]) -> ttk.Combobox:
        ttk.Label(parent, text=label, style="Muted.TLabel").pack(anchor="w", pady=(0, 4))
        picker = ttk.Combobox(parent, textvariable=variable, values=choices, state="readonly")
        picker.pack(fill="x", pady=(0, 12))
        return picker

    def _apply_settings(self, window: tk.Toplevel) -> None:
        values = self._setting_vars
        profile_name = str(values["profile_name"].get()).strip()
        profile_nickname = str(values["profile_nickname"].get()).strip().lstrip("@")
        profile_about = str(values["profile_about"].get()).strip()
        profile_image = str(values["profile_image"].get()).strip()
        if not profile_name or len(profile_name) > 60:
            messagebox.showerror(
                self._local_ui("profile"), self._local_ui("profile_name_required"),
                parent=window,
            )
            return
        if len(profile_nickname) > 30:
            messagebox.showerror(
                self._local_ui("profile"), self._local_ui("profile_nickname_invalid"),
                parent=window,
            )
            return
        if len(profile_about) > 160:
            messagebox.showerror(
                self._local_ui("profile"), self._local_ui("profile_about_invalid"),
                parent=window,
            )
            return
        if profile_image:
            try:
                self._load_profile_avatar(profile_image, 64)
            except (OSError, tk.TclError):
                messagebox.showerror(
                    self._local_ui("profile"), self._local_ui("profile_photo_invalid"),
                    parent=window,
                )
                return
        speech_enabled = bool(values["speech_enabled"].get())
        speech_provider = self._voice_provider_choices.get(
            str(values["speech_provider"].get()), "system",
        )
        elevenlabs_voice_id = str(values["elevenlabs_voice_id"].get()).strip()
        if speech_enabled and not speech_output_available(speech_provider):
            messagebox.showinfo(
                self._local_ui("voice_tab"),
                self._ui("voice_output_install") if speech_provider == "system"
                else self._local_ui("elevenlabs_playback_install"),
                parent=window,
            )
            return
        if speech_provider == "elevenlabs":
            if speech_enabled and not secrets.load_elevenlabs_key():
                messagebox.showinfo(
                    self._local_ui("voice_tab"),
                    self._local_ui("elevenlabs_key_required"), parent=window,
                )
                return
            if (not elevenlabs_voice_id or len(elevenlabs_voice_id) > 128
                    or not all(char.isalnum() or char in "-_" for char in elevenlabs_voice_id)):
                messagebox.showerror(
                    self._local_ui("elevenlabs_voice_id"),
                    self._local_ui("elevenlabs_invalid_voice_id"), parent=window,
                )
                return
        proxy = str(values["proxy_url"].get()).strip()
        if proxy:
            parsed = urlsplit(proxy)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
                messagebox.showerror("Invalid proxy", "Enter an HTTP or HTTPS proxy URL without a username or password.", parent=window)
                return
        language_name = str(values["language"].get())
        language_code = next((code for code, name in LANGUAGE_NAMES.items() if name == language_name), "en")
        display_size = str(values["text_size"].get())
        text_size = next((size for size in ("compact", "comfortable", "large")
                          if self._local_ui("size_" + size) == display_size), "comfortable")
        personality_keys = {
            self._local_ui("personality_gentleman"): "Gentleman",
            self._local_ui("personality_analyst"): "Analyst",
            self._local_ui("personality_witty"): "Witty Butler",
            self._local_ui("personality_executive"): "Executive",
        }
        personality = personality_keys.get(str(values["personality"].get()), "Gentleman")
        theme_name = str(values["theme"].get())
        theme_colors = copy.deepcopy(getattr(self, "_pending_theme_color_edits", self.preferences.get("theme_colors", {})))
        if not isinstance(theme_colors, dict):
            theme_colors = {}
        selected_theme_colors = theme_colors.setdefault(theme_name, {})
        selected_theme_colors.setdefault("accent", THEMES.get(theme_name, THEMES["Dark"])["accent"])
        accent_color = selected_theme_colors["accent"]
        self.preferences.update({
            "profile_name": profile_name,
            "profile_nickname": profile_nickname,
            "profile_about": profile_about,
            "profile_image": profile_image,
            "theme": theme_name,
            "theme_colors": theme_colors,
            "accent_color": str(accent_color),
            "text_size": text_size,
            "work_mode": parse_work_mode(str(values["work_mode"].get()), get_lang()),
            "personality": personality,
            "include_memory_online": bool(values["include_memory_online"].get()),
            "include_knowledge_online": bool(values["include_knowledge_online"].get()),
            "language": language_code,
            "browser": str(values["browser"].get()),
            "tor_search": bool(values["tor_search"].get()),
            "system_monitor": bool(values["system_monitor"].get()),
            "proxy_url": proxy,
            "speech_enabled": speech_enabled,
            "speech_provider": speech_provider,
            "elevenlabs_voice_id": elevenlabs_voice_id,
            "speech_voice": self._speech_voice_choices.get(
                str(values["speech_voice"].get()), "auto",
            ),
            "speech_rate": round(float(values["speech_rate"].get())),
            "speech_volume": round(float(values["speech_volume"].get()), 2),
        })
        try:
            preferences.save(self.preferences)
        except OSError as exc:
            messagebox.showerror("Could not save settings", str(exc), parent=window)
            return
        set_lang(language_code)
        self.session.user.name = profile_name
        self.session.user.lang = language_code
        previous_speaker = self.session.speaker
        self.session.speaker = Speaker(
            enabled=speech_enabled,
            lang=language_code,
            voice_id=str(self.preferences["speech_voice"]),
            rate=int(self.preferences["speech_rate"]),
            volume=float(self.preferences["speech_volume"]),
            provider=speech_provider,
            elevenlabs_voice_id=elevenlabs_voice_id,
        )
        previous_speaker.close()
        self._speech_enabled = speech_enabled
        self.session.work_mode = str(self.preferences["work_mode"])
        if hasattr(self, "_header_work_mode"):
            self._header_work_mode.set(
                display_work_mode(str(self.preferences["work_mode"]), get_lang()),
            )
        if hasattr(self, "_profile_description"):
            self._profile_description.set(PROFILE_DESCRIPTIONS.get(
                str(self.preferences["work_mode"]), PROFILE_DESCRIPTIONS["General"],
            ))
        self._monitor_allowed = bool(self.preferences["system_monitor"])
        self._set_theme(str(self.preferences["theme"]))
        if len(self._visible_messages) >= 2:
            self._visible_messages[0] = ("assistant", self._local_ui("online_intro" if self.online else "offline_intro"))
            self._visible_messages[1] = ("assistant", self._local_ui("online_help" if self.online else "offline_help"))
        window.destroy()
        if self._monitor_timer is not None:
            self.root.after_cancel(self._monitor_timer)
            self._monitor_timer = None
        self._local_shell.destroy()
        self.root.title(PRODUCT_TITLE + " — " + self._local_ui("assistant_title"))
        self._build_local_interface()
        self._append_local_message("assistant", self._local_ui("settings_saved", language=language_name))
        self._refresh_local_monitor()

    def _settings_security_action(self, window: tk.Toplevel, command: str) -> None:
        window.destroy()
        self._send_text(command)

    def _open_network_monitor(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("IOC & Network Traffic Monitor")
        window.transient(self.root)
        window.geometry("760x650")
        window.minsize(620, 520)
        frame = ttk.Frame(window, style="Panel.TFrame", padding=16)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(4, weight=1)

        ttk.Label(frame, text="Local network visibility", style="Title.TLabel").grid(
            row=0, column=0, sticky="w",
        )
        ttk.Label(
            frame,
            text=(
                "Manage local IP/domain indicators and inspect a Suricata EVE log. "
                "Open an existing capture in Wireshark for packet-level review. "
                "This tool is read-only: it does not capture, block, or modify traffic."
            ),
            style="Muted.TLabel", wraplength=700, justify="left",
        ).grid(row=1, column=0, sticky="ew", pady=(6, 12))

        ioc_panel = ttk.Frame(frame, style="Panel.TFrame")
        ioc_panel.grid(row=2, column=0, sticky="ew")
        ioc_panel.columnconfigure(0, weight=1)
        ttk.Label(ioc_panel, text="IOC list (IPv4, IPv6, or DNS hostname)",
                  style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        ioc_row = ttk.Frame(ioc_panel, style="Panel.TFrame")
        ioc_row.grid(row=1, column=0, sticky="ew", pady=(4, 8))
        ioc_row.columnconfigure(0, weight=1)
        ioc_value = tk.StringVar()
        ioc_entry = ttk.Entry(ioc_row, textvariable=ioc_value)
        ioc_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ioc_list = tk.Listbox(
            ioc_panel, height=5, activestyle="dotbox", relief="flat",
            background=COLORS["panel_light"], foreground=COLORS["text"],
            selectbackground=COLORS["accent"], selectforeground="#06141c",
            highlightthickness=1, highlightbackground=COLORS["border"],
        )
        ioc_list.grid(row=2, column=0, sticky="ew")
        for indicator in self.preferences.get("network_iocs", []):
            ioc_list.insert("end", indicator)

        def save_iocs(updated: list[str]) -> bool:
            previous = self.preferences.get("network_iocs", [])
            self.preferences["network_iocs"] = updated
            try:
                preferences.save(self.preferences)
            except OSError as exc:
                self.preferences["network_iocs"] = previous
                messagebox.showerror("Could not save indicators", str(exc), parent=window)
                return False
            ioc_list.delete(0, "end")
            for indicator in updated:
                ioc_list.insert("end", indicator)
            return True

        def add_ioc(_event: tk.Event | None = None) -> str:
            try:
                indicator = normalize_ioc(ioc_value.get())
            except ValueError as exc:
                messagebox.showwarning("Invalid IOC", str(exc), parent=window)
                ioc_entry.focus_set()
                return "break"
            current = list(self.preferences.get("network_iocs", []))
            if indicator in current:
                ioc_value.set("")
                return "break"
            if len(current) >= MAX_IOCS:
                messagebox.showwarning(
                    "IOC limit", f"Keep no more than {MAX_IOCS} indicators.", parent=window,
                )
                return "break"
            if save_iocs([*current, indicator]):
                ioc_value.set("")
            return "break"

        def remove_ioc() -> None:
            selected = ioc_list.curselection()
            if selected:
                current = list(self.preferences.get("network_iocs", []))
                del current[selected[0]]
                save_iocs(current)

        ttk.Button(ioc_row, text="Add", style="Quiet.TButton",
                   command=add_ioc).grid(row=0, column=1, padx=(0, 6))
        ttk.Button(ioc_row, text="Remove selected", style="Quiet.TButton",
                   command=remove_ioc).grid(row=0, column=2)
        ioc_entry.bind("<Return>", add_ioc)

        actions = ttk.Frame(frame, style="Panel.TFrame")
        actions.grid(row=3, column=0, sticky="ew", pady=(12, 8))
        result_panel = ttk.Frame(frame, style="Panel.TFrame")
        result_panel.grid(row=4, column=0, sticky="nsew")
        result_panel.rowconfigure(0, weight=1)
        result_panel.columnconfigure(0, weight=1)
        result = tk.Text(
            result_panel, wrap="word", state="disabled", relief="flat",
            background=COLORS["panel_light"], foreground=COLORS["text"],
            insertbackground=COLORS["text"], padx=10, pady=10,
        )
        result.grid(row=0, column=0, sticky="nsew")
        result_scroll = ttk.Scrollbar(result_panel, orient="vertical", command=result.yview)
        result.configure(yscrollcommand=result_scroll.set)
        result_scroll.grid(row=0, column=1, sticky="ns")
        status = tk.StringVar(value="Ready · EVE analysis stays on this device")
        ttk.Label(frame, textvariable=status, style="Muted.TLabel").grid(
            row=5, column=0, sticky="w", pady=(8, 0),
        )

        def show_result(text: str) -> None:
            result.configure(state="normal")
            result.delete("1.0", "end")
            result.insert("1.0", text)
            result.configure(state="disabled")

        def load_eve() -> None:
            selected_file = filedialog.askopenfilename(
                parent=window,
                title="Select Suricata EVE JSONL log",
                filetypes=(("JSON Lines / EVE logs", ("*.json", "*.jsonl")), ("All files", "*")),
            )
            if not selected_file:
                return
            eve_path = Path(selected_file)
            indicators = list(self.preferences.get("network_iocs", []))
            status.set(f"Analyzing {eve_path.name} locally…")
            show_result("Reading Suricata events and checking configured indicators…")
            analyze_button.configure(state="disabled")
            future = self._executor.submit(analyze_suricata_eve, eve_path, indicators)

            def finish_analysis() -> None:
                if not window.winfo_exists():
                    return
                if not future.done():
                    window.after(100, finish_analysis)
                    return
                analyze_button.configure(state="normal")
                try:
                    summary = future.result()
                except (OSError, ValueError) as exc:
                    status.set("Analysis failed")
                    show_result(str(exc))
                    return
                lines = [
                    f"Source: {eve_path}",
                    f"Events read: {summary.events_seen}",
                    f"Flow events: {summary.flow_events}",
                    "Flow protocols: " + (
                        ", ".join(f"{name} {count}" for name, count in sorted(summary.protocols.items()))
                        or "none"
                    ),
                    f"IOC matches: {len(summary.matches)}",
                ]
                for match in summary.matches[:200]:
                    lines.append(
                        f"[{match.event_type}] {match.indicator} · "
                        f"{match.source}:{match.protocol} → {match.destination} · {match.timestamp}"
                    )
                if len(summary.matches) > 200:
                    lines.append(f"Showing 200 of {len(summary.matches)} matches.")
                if not summary.matches and not indicators:
                    lines.append("Add indicators above to check event IPs and DNS/TLS/HTTP hostnames.")
                status.set("Analysis complete · no traffic was changed")
                show_result("\n".join(lines))

            window.after(100, finish_analysis)

        analyze_button = ttk.Button(
            actions, text="Analyze Suricata EVE log…", style="Quiet.TButton",
            command=load_eve,
        )
        analyze_button.pack(side="left", padx=(0, 8))

        def open_capture() -> None:
            capture_file = filedialog.askopenfilename(
                parent=window,
                title="Select an existing packet capture",
                filetypes=(
                    ("Packet captures", ("*.pcap", "*.pcapng", "*.cap")),
                    ("All files", "*"),
                ),
            )
            if not capture_file:
                return
            wireshark = shutil.which("wireshark") or shutil.which("wireshark-qt")
            if wireshark is None:
                messagebox.showerror(
                    "Wireshark not found",
                    "Install Wireshark and ensure its executable is available on PATH.",
                    parent=window,
                )
                return
            try:
                subprocess.Popen(
                    [wireshark, str(Path(capture_file))],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    close_fds=True,
                )
            except OSError as exc:
                messagebox.showerror("Could not start Wireshark", str(exc), parent=window)
                return
            status.set(f"Opened {Path(capture_file).name} in Wireshark")

        ttk.Button(
            actions, text="Open capture in Wireshark…", style="Quiet.TButton",
            command=open_capture,
        ).pack(side="left")
        ttk.Button(
            actions, text="Close", style="Quiet.TButton", command=window.destroy,
        ).pack(side="right")

    def _save_feedback(
        self,
        feedback_box: tk.Text,
        category: str = "General",
        status: tk.StringVar | None = None,
        *,
        priority: str = "",
        steps: str = "",
        attachment: str = "",
        include_system_info: bool = False,
    ) -> None:
        body = feedback_box.get("1.0", "end").strip()
        if not body:
            messagebox.showinfo("Feedback", "Enter feedback first.", parent=self.root)
            return
        if len(body) > 5000:
            messagebox.showwarning("Feedback", "Feedback is limited to 5,000 characters.", parent=self.root)
            return
        is_bug = category in {self._local_ui("feedback_bug"), "Bug report"}
        steps = " · ".join(line.strip() for line in steps.splitlines() if line.strip()) if is_bug else ""
        if len(steps) > 2000:
            messagebox.showwarning(
                self._local_ui("feedback_tab"),
                self._local_ui("feedback_steps_limit"), parent=self.root,
            )
            return
        feedback_attachment = ""
        copied_attachment: Path | None = None
        try:
            if is_bug and attachment:
                source = Path(attachment)
                if source.suffix.lower() not in {".png", ".gif"} or not source.is_file():
                    raise OSError("The selected screenshot is no longer available.")
                attachment_dir = config.DATA_DIR / "feedback_attachments"
                attachment_dir.mkdir(parents=True, exist_ok=True)
                resolved_data_dir = config.DATA_DIR.resolve()
                resolved_attachment_dir = attachment_dir.resolve()
                try:
                    resolved_attachment_dir.relative_to(resolved_data_dir)
                except ValueError as exc:
                    raise OSError(
                        "Feedback attachment folder must stay inside the app data folder.",
                    ) from exc
                copied_attachment = resolved_attachment_dir / f"{uuid.uuid4().hex}{source.suffix.lower()}"
                shutil.copyfile(source, copied_attachment)
                os.chmod(copied_attachment, 0o600)
                feedback_attachment = copied_attachment.relative_to(config.DATA_DIR).as_posix()
            system_info = ""
            if include_system_info:
                system_info = (
                    f"B.U.T.L.E.R. {DISPLAY_VERSION}; {platform.system()} "
                    f"{platform.release()}; Python {platform.python_version()}"
                )
            feedback_file = config.DATA_DIR / "feedback.txt"
            entries = self._read_feedback_entries()
            entries.append({
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "category": category,
                "priority": priority if is_bug else "",
                "steps": steps,
                "system_info": system_info,
                "attachment": feedback_attachment,
                "body": body,
            })
            self._write_feedback_entries(entries)
        except OSError as exc:
            if copied_attachment is not None:
                try:
                    copied_attachment.unlink(missing_ok=True)
                except OSError:
                    log.warning("Could not remove incomplete feedback attachment")
            messagebox.showerror("Could not save feedback", str(exc), parent=self.root)
            return
        feedback_box.delete("1.0", "end")
        if status is not None:
            status.set(self._local_ui("feedback_saved_inline"))
        else:
            messagebox.showinfo("Feedback saved", f"Saved locally to {feedback_file}.", parent=self.root)

    @staticmethod
    def _read_feedback_entries() -> list[dict[str, str]]:
        feedback_file = config.DATA_DIR / "feedback.txt"
        try:
            content = feedback_file.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        lines = content.splitlines()
        starts: list[tuple[int, str, str]] = []
        for index, line in enumerate(lines):
            if not line.startswith("[") or "]" not in line:
                continue
            close = line.find("]")
            timestamp = line[1:close]
            try:
                datetime.fromisoformat(timestamp)
            except ValueError:
                continue
            starts.append((index, timestamp, line[close + 1:].strip()))
        if not starts:
            return [{
                "timestamp": "",
                "category": "General",
                "priority": "",
                "steps": "",
                "system_info": "",
                "attachment": "",
                "body": content.strip(),
            }] if content.strip() else []

        entries: list[dict[str, str]] = []
        for number, (start, timestamp, legacy_category) in enumerate(starts):
            end = starts[number + 1][0] if number + 1 < len(starts) else len(lines)
            record_lines = lines[start + 1:end]
            entry = {
                "timestamp": timestamp,
                "category": legacy_category or "General",
                "priority": "",
                "steps": "",
                "system_info": "",
                "attachment": "",
                "body": "",
            }
            message_index = next(
                (index for index, line in enumerate(record_lines) if line == "Message:"),
                None,
            )
            metadata_lines = record_lines if message_index is None else record_lines[:message_index]
            for line in metadata_lines:
                key, separator, value = line.partition(":")
                if not separator:
                    continue
                normalized_key = key.strip().lower()
                if normalized_key == "category":
                    entry["category"] = value.strip()
                elif normalized_key == "priority":
                    entry["priority"] = value.strip()
                elif normalized_key == "steps to reproduce":
                    entry["steps"] = value.strip()
                elif normalized_key == "system info":
                    entry["system_info"] = value.strip()
                elif normalized_key == "screenshot":
                    entry["attachment"] = value.strip()
            if message_index is None:
                entry["body"] = "\n".join(record_lines).strip()
            else:
                entry["body"] = "\n".join(record_lines[message_index + 1:]).strip()
                entry["body"] = "\n".join(
                    line[1:] if line.startswith("\\[") else line
                    for line in entry["body"].splitlines()
                )
            entries.append(entry)
        return entries

    @staticmethod
    def _serialize_feedback_entry(entry: dict[str, str]) -> str:
        body = "\n".join(
            "\\" + line if line.startswith("[") else line
            for line in entry.get("body", "").splitlines()
        )
        return (
            f"[{entry.get('timestamp', '')}]\n"
            f"Category: {entry.get('category', 'General')}\n"
            f"Priority: {entry.get('priority', '')}\n"
            f"System info: {entry.get('system_info', '')}\n"
            f"Steps to reproduce: {entry.get('steps', '')}\n"
            f"Screenshot: {entry.get('attachment', '')}\n"
            f"Message:\n{body}"
        )

    @classmethod
    def _write_feedback_entries(cls, entries: list[dict[str, str]]) -> None:
        feedback_file = config.DATA_DIR / "feedback.txt"
        feedback_file.parent.mkdir(parents=True, exist_ok=True)
        content = "\n\n".join(cls._serialize_feedback_entry(entry) for entry in entries)
        feedback_file.write_text(content + ("\n\n" if content else ""), encoding="utf-8")
        os.chmod(feedback_file, 0o600)

    @staticmethod
    def _feedback_attachment_path(relative_path: str) -> Path | None:
        if not relative_path:
            return None
        data_dir = config.DATA_DIR.resolve()
        attachment_root = (data_dir / "feedback_attachments").resolve()
        candidate = (data_dir / relative_path).resolve()
        try:
            attachment_root.relative_to(data_dir)
            candidate.relative_to(attachment_root)
        except ValueError:
            return None
        return candidate

    def _open_feedback_history(self, parent: tk.Misc) -> None:
        history = tk.Toplevel(parent)
        history.title(self._local_ui("feedback_view_title"))
        history.transient(parent)
        history.geometry("700x500")
        history.minsize(540, 360)
        history.configure(bg=COLORS["background"])
        frame = ttk.Frame(history, style="Panel.TFrame", padding=12)
        frame.pack(fill="both", expand=True, padx=10, pady=10)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(3, weight=1)
        filter_row = ttk.Frame(frame, style="Panel.TFrame")
        filter_row.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(filter_row, text=self._local_ui("feedback_search"), style="Muted.TLabel").pack(
            side="left", padx=(0, 5),
        )
        search_value = tk.StringVar()
        search_entry = ttk.Entry(filter_row, textvariable=search_value)
        search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Label(
            filter_row, text=self._local_ui("feedback_category"), style="Muted.TLabel",
        ).pack(side="left", padx=(0, 5))
        category_values = (
            self._local_ui("feedback_all_categories"),
            self._local_ui("feedback_general"),
            self._local_ui("feedback_bug"),
            self._local_ui("feedback_idea"),
        )
        category_value = tk.StringVar(value=category_values[0])
        ttk.Combobox(
            filter_row, textvariable=category_value, values=category_values,
            state="readonly", width=16,
        ).pack(side="left", padx=(0, 8))
        ttk.Label(
            filter_row, text=self._local_ui("feedback_date_filter"), style="Muted.TLabel",
        ).pack(side="left", padx=(0, 5))
        date_value = tk.StringVar()
        ttk.Entry(filter_row, textvariable=date_value, width=12).pack(side="left")

        table = ttk.Treeview(
            frame, columns=("date", "category", "priority", "summary"),
            show="headings", selectmode="extended",
        )
        for column, title, width in (
            ("date", self._local_ui("feedback_date_column"), 105),
            ("category", self._local_ui("feedback_category_column"), 110),
            ("priority", self._local_ui("feedback_priority_column"), 90),
            ("summary", self._local_ui("feedback_summary_column"), 300),
        ):
            table.heading(column, text=title)
            table.column(column, width=width, stretch=column == "summary")
        table.grid(row=1, column=0, columnspan=2, sticky="nsew")
        table_scroll = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=table_scroll.set)
        table_scroll.grid(row=1, column=2, sticky="ns")
        empty_status = tk.StringVar()
        ttk.Label(
            frame, textvariable=empty_status, style="Muted.TLabel",
        ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        details = tk.Text(
            frame, height=7, wrap="word", state="disabled", relief="flat",
            background=COLORS["panel_light"], foreground=COLORS["text"],
            padx=8, pady=8,
        )
        details.grid(row=3, column=0, columnspan=3, sticky="nsew", pady=(8, 0))
        button_row = ttk.Frame(frame, style="Panel.TFrame")
        button_row.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        visible_indices: dict[str, int] = {}

        def display_entry(_event: tk.Event | None = None) -> None:
            selection = table.selection()
            entries = self._read_feedback_entries()
            details.configure(state="normal")
            details.delete("1.0", "end")
            if selection:
                index = visible_indices.get(selection[0])
                if index is not None and index < len(entries):
                    details.insert("1.0", self._serialize_feedback_entry(entries[index]))
            details.configure(state="disabled")

        def refresh_entries(*_args: object) -> None:
            try:
                entries = self._read_feedback_entries()
            except OSError as exc:
                messagebox.showerror("Could not read feedback", str(exc), parent=history)
                return
            table.delete(*table.get_children())
            visible_indices.clear()
            empty_status.set("")
            query = search_value.get().strip().casefold()
            selected_category = category_value.get()
            selected_date = date_value.get().strip()
            category_aliases = {
                self._local_ui("feedback_general"): {
                    self._local_ui("feedback_general"), "General", "Загальне",
                },
                self._local_ui("feedback_bug"): {
                    self._local_ui("feedback_bug"), "Bug report", "Повідомлення про помилку",
                },
                self._local_ui("feedback_idea"): {
                    self._local_ui("feedback_idea"), "Idea", "Ідея",
                },
            }
            for index, entry in enumerate(entries):
                if (selected_category != category_values[0]
                        and entry["category"] not in category_aliases.get(selected_category, {selected_category})):
                    continue
                if selected_date and selected_date not in entry["timestamp"]:
                    continue
                searchable = " ".join(entry.values()).casefold()
                if query and query not in searchable:
                    continue
                item_id = str(index)
                visible_indices[item_id] = index
                table.insert(
                    "", "end", iid=item_id,
                    values=(
                        entry["timestamp"][:10], entry["category"],
                        entry["priority"] or "—", entry["body"].replace("\n", " ")[:100],
                    ),
                )
            if not visible_indices:
                empty_status.set(self._local_ui("feedback_no_entries"))
            display_entry()

        def export_feedback() -> None:
            try:
                entries = self._read_feedback_entries()
            except OSError as exc:
                messagebox.showerror("Could not read feedback", str(exc), parent=history)
                return
            selected = sorted(
                (visible_indices[item] for item in table.selection() if item in visible_indices),
            )
            chosen = [entries[index] for index in selected] if selected else entries
            if not chosen:
                messagebox.showinfo(
                    self._local_ui("feedback_tab"),
                    self._local_ui("feedback_no_entries"), parent=history,
                )
                return
            target = filedialog.asksaveasfilename(
                parent=history, title=self._local_ui("feedback_export"),
                defaultextension=".zip",
                filetypes=[(self._local_ui("feedback_export_types"), "*.zip")],
            )
            if not target:
                return
            try:
                with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                    archive.writestr(
                        "feedback.txt",
                        "\n\n".join(self._serialize_feedback_entry(entry) for entry in chosen) + "\n",
                    )
                    for entry in chosen:
                        image = self._feedback_attachment_path(entry["attachment"])
                        if image is not None and image.is_file():
                            archive.write(image, f"attachments/{image.name}")
            except OSError as exc:
                messagebox.showerror("Could not export feedback", str(exc), parent=history)

        def remove_feedback(remove_all: bool = False) -> None:
            try:
                entries = self._read_feedback_entries()
            except OSError as exc:
                messagebox.showerror("Could not read feedback", str(exc), parent=history)
                return
            selected = sorted(
                (visible_indices[item] for item in table.selection() if item in visible_indices),
            )
            if remove_all:
                if not entries:
                    return
                if not messagebox.askyesno(
                    self._local_ui("feedback_view_title"),
                    self._local_ui("feedback_confirm_delete_all"), parent=history,
                ):
                    return
                deleted = entries
                remaining: list[dict[str, str]] = []
            else:
                if not selected:
                    return
                if not messagebox.askyesno(
                    self._local_ui("feedback_view_title"),
                    self._local_ui("feedback_confirm_delete"), parent=history,
                ):
                    return
                selected_set = set(selected)
                deleted = [entry for index, entry in enumerate(entries) if index in selected_set]
                remaining = [entry for index, entry in enumerate(entries) if index not in selected_set]
            try:
                self._write_feedback_entries(remaining)
                for entry in deleted:
                    image = self._feedback_attachment_path(entry["attachment"])
                    if image is not None:
                        image.unlink(missing_ok=True)
            except OSError as exc:
                messagebox.showerror("Could not delete feedback", str(exc), parent=history)
                return
            refresh_entries()

        ttk.Button(
            button_row, text=self._local_ui("feedback_export"),
            style="Quiet.TButton", command=export_feedback,
        ).pack(side="left")
        ttk.Button(
            button_row, text=self._local_ui("feedback_delete"),
            style="Quiet.TButton", command=remove_feedback,
        ).pack(side="left", padx=(6, 0))
        ttk.Button(
            button_row, text=self._local_ui("feedback_delete_all"),
            style="Quiet.TButton", command=lambda: remove_feedback(True),
        ).pack(side="left", padx=(6, 0))
        ttk.Button(
            button_row, text=self._local_ui("close"),
            style="Quiet.TButton", command=history.destroy,
        ).pack(side="right")
        for variable in (search_value, category_value, date_value):
            variable.trace_add("write", refresh_entries)
        table.bind("<<TreeviewSelect>>", display_entry)
        refresh_entries()

    def _set_theme(self, name: str) -> None:
        if name not in THEMES:
            return
        self.theme_name = name
        self.preferences["theme"] = name
        theme_colors = self.preferences.get("theme_colors", {})
        selected_colors = theme_colors.get(name, {}) if isinstance(theme_colors, dict) else {}
        self._apply_theme_palette(
            name, str(self.preferences.get("accent_color", "")),
            selected_colors if isinstance(selected_colors, dict) else {},
        )
        self._brand_mark, _, _ = _load_brand_images(root=self.root, foreground=COLORS["text"], accent=COLORS["accent"])
        self.root.configure(bg=COLORS["background"])
        self._configure_local_styles()
        self._local_chat.configure(
            background=COLORS["panel"], foreground=COLORS["text"],
            insertbackground=COLORS["text"],
            font=("TkDefaultFont", max(9, round(11 * self._text_scale()))),
            spacing1=max(2, round(3 * self._text_scale())),
            spacing3=max(4, round(8 * self._text_scale())),
        )
        self._local_chat.tag_configure(
            "assistant", foreground=COLORS["accent"],
            font=("TkDefaultFont", max(9, round(10 * self._text_scale())), "bold"),
        )
        self._local_chat.tag_configure(
            "user", foreground=COLORS["accent_hover"],
            font=("TkDefaultFont", max(9, round(10 * self._text_scale())), "bold"),
        )
        self._local_chat.tag_configure(
            "timestamp", foreground=COLORS["muted"],
            font=("TkDefaultFont", max(8, round(8 * self._text_scale()))),
        )
        self._local_chat.tag_configure(
            "assistant_body", foreground=COLORS["text"],
            lmargin1=12, lmargin2=12, rmargin=24,
            spacing1=4, spacing3=14,
        )
        self._local_chat.tag_configure(
            "user_body", foreground=COLORS["text"],
            lmargin1=24, lmargin2=24, rmargin=12,
            spacing1=4, spacing3=14,
        )
        self._local_message_entry.configure(
            background=COLORS["panel_light"], foreground=COLORS["text"],
            insertbackground=COLORS["text"],
            font=("TkDefaultFont", max(9, round(10 * self._text_scale()))),
        )
        self._workbench_rail.configure(background=COLORS["accent"])
        self._refresh_mode_controls()
        try:
            preferences.save(self.preferences)
        except OSError as exc:
            log.warning("Could not save interface theme (%s)", type(exc).__name__)

    def _refresh_mode_controls(self) -> None:
        for widget in getattr(self, "_online_tool_widgets", ()):
            widget.configure(state="normal" if self.online else "disabled")
        if hasattr(self, "_online_tools_hint"):
            self._online_tools_hint.set(self._local_ui("online_tools_hint" if self.online else "online_tools_locked"))
        if hasattr(self, "_online_review_launch"):
            self._online_review_launch.configure(state="normal" if self.online else "disabled")
        if self.online:
            self._mode_badge.configure(text=self._local_ui("online_badge"), foreground="#fbbf24")
            self._mode_button.configure(text=self._local_ui("switch_offline"))
            self._privacy_text.configure(text=self._local_ui("online_privacy"))
        else:
            self._mode_badge.configure(text=self._local_ui("offline_badge"), foreground=COLORS["accent"])
            self._mode_button.configure(text=self._local_ui("switch_online"))
            self._privacy_text.configure(text=self._local_ui("offline_privacy"))

    def _toggle_online_tools(self) -> None:
        self._online_tools_expanded = not self._online_tools_expanded
        if self._online_tools_expanded:
            self._online_tools_body.grid()
        else:
            self._online_tools_body.grid_remove()
        self._online_tools_button_text.set(
            self._collapsible_title("online_tools", self._online_tools_expanded),
        )

    def _ask_online_ai(self) -> None:
        if self.online and self._online_ai_question.get().strip():
            self._send_text(self._online_ai_question.get().strip())
            self._online_ai_question.set("")

    def _run_online_search(self) -> None:
        query = self._online_search_query.get().strip()
        if self.online and query:
            self._send_text("search " + query)
            self._online_search_query.set("")

    def _run_online_weather(self) -> None:
        city = self._online_weather_city.get().strip()
        if self.online and city:
            self._send_text("weather in " + city)
            self._online_weather_city.set("")

    def _toggle_profile_menu(self) -> None:
        window = getattr(self, "_profile_popover", None)
        if window is not None:
            try:
                if window.winfo_exists():
                    window.destroy()
                    self._profile_popover = None
                    return
            except tk.TclError:
                pass
        self._profile_popover = None
        self._open_profile_menu(self._profile_button)

    def _open_profile_menu(self, anchor: ttk.Button) -> None:
        window = tk.Toplevel(self.root)
        self._profile_popover = window
        window.title(self._local_ui("profile"))
        window.transient(self.root)
        window.configure(bg=COLORS["background"])
        width = min(390, max(1, window.winfo_screenwidth() - 24))
        height = min(580, max(1, window.winfo_screenheight() - 48))
        x = anchor.winfo_rootx() + anchor.winfo_width() - width
        y = anchor.winfo_rooty() + anchor.winfo_height() + 6
        x = max(0, min(x, window.winfo_screenwidth() - width))
        y = max(0, min(y, window.winfo_screenheight() - height))
        window.geometry(f"{width}x{height}+{x}+{y}")
        window.bind("<Escape>", lambda _event: window.destroy())

        def clear_profile_popover(event: tk.Event) -> None:
            if event.widget is window:
                self._profile_popover = None

        window.bind("<Destroy>", clear_profile_popover, add="+")
        window.focus_set()

        panel = ttk.Frame(window, style="Panel.TFrame", padding=16)
        panel.pack(fill="both", expand=True, padx=1, pady=1)
        identity = ttk.Frame(panel, style="Panel.TFrame")
        identity.pack(fill="x", pady=(0, 12))
        avatar_path = str(self.preferences["profile_image"])
        avatar = None
        if avatar_path:
            try:
                avatar = self._load_profile_avatar(avatar_path, 56)
            except (OSError, tk.TclError) as exc:
                log.warning("Could not load profile image in popover (%s)", type(exc).__name__)
        if avatar is not None:
            self._profile_popover_avatar = avatar
            ttk.Label(identity, image=avatar, style="Panel.TLabel").pack(
                side="left", padx=(0, 12),
            )
        identity_text = ttk.Frame(identity, style="Panel.TFrame")
        identity_text.pack(side="left", fill="x", expand=True)
        ttk.Label(
            identity_text, text=str(self.preferences["profile_name"]),
            style="Title.TLabel",
        ).pack(anchor="w")
        nickname = str(self.preferences["profile_nickname"])
        if nickname:
            ttk.Label(
                identity_text, text="@" + nickname, style="Muted.TLabel",
            ).pack(anchor="w")
        ttk.Label(
            identity_text,
            text=f"{self._local_ui('profile_language')}: "
            f"{LANGUAGE_NAMES.get(str(self.preferences['language']), 'English')}",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(3, 0))
        ttk.Label(
            identity_text,
            text=f"{self._local_ui('profile_created')}: "
            f"{self.preferences['profile_created_at']}",
            style="Muted.TLabel",
        ).pack(anchor="w")
        about = str(self.preferences["profile_about"])
        if about:
            ttk.Label(
                identity_text, text=about, style="Muted.TLabel",
                wraplength=275, justify="left",
            ).pack(anchor="w", pady=(3, 0))

        ttk.Label(
            panel, text=self._local_ui("profile_catalog"), style="Panel.TLabel",
            font=("TkDefaultFont", 10, "bold"),
        ).pack(anchor="w", pady=(0, 4))
        ttk.Label(
            panel, text=self._local_ui("profile_current"), style="Muted.TLabel",
            font=("TkDefaultFont", 8, "bold"),
        ).pack(anchor="w")

        catalog_area = ttk.Frame(panel, style="Panel.TFrame")
        catalog_area.pack(fill="both", expand=True, pady=(4, 10))
        catalog = tk.Canvas(
            catalog_area, background=COLORS["panel"], highlightthickness=0,
            borderwidth=0,
        )
        scrollbar = ttk.Scrollbar(
            catalog_area, orient="vertical", command=catalog.yview,
        )
        catalog.configure(yscrollcommand=scrollbar.set)
        catalog.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        catalog_rows = ttk.Frame(catalog, style="Panel.TFrame")
        catalog_window = catalog.create_window((0, 0), window=catalog_rows, anchor="nw")
        catalog_rows.bind(
            "<Configure>",
            lambda _event: catalog.configure(scrollregion=catalog.bbox("all")),
        )
        catalog.bind(
            "<Configure>",
            lambda event: catalog.itemconfigure(catalog_window, width=event.width),
        )
        for mode in WORK_MODES:
            selected = mode == self.session.work_mode
            button = ttk.Button(
                catalog_rows,
                text=f"{'✓ ' if selected else ''}{display_work_mode(mode, get_lang())}\n"
                f"{PROFILE_DESCRIPTIONS.get(mode, PROFILE_DESCRIPTIONS['General'])}",
                style="Accent.TButton" if selected else "Quiet.TButton",
                anchor="w",
                command=lambda selected_mode=mode: self._select_catalog_work_mode(
                    self._profile_catalog_mode, selected_mode, window,
                ),
            )
            button.pack(fill="x", pady=3)

        def edit_profile() -> None:
            window.destroy()
            self._open_settings()

        ttk.Button(
            panel, text=self._local_ui("edit_profile"), style="Quiet.TButton",
            command=edit_profile,
        ).pack(fill="x")

    def _select_catalog_work_mode(
        self, selected_mode: tk.StringVar, mode: str, window: tk.Toplevel | None = None,
    ) -> None:
        if mode not in WORK_MODES:
            selected_mode.set(self.session.work_mode)
            return
        selected_mode.set(mode)
        self._header_work_mode.set(display_work_mode(mode, get_lang()))
        self._change_work_mode()
        if window is not None and self.session.work_mode == mode:
            window.destroy()

    def _change_work_mode(self, _event: tk.Event | None = None) -> None:
        mode = parse_work_mode(self._header_work_mode.get(), get_lang())
        if mode not in WORK_MODES:
            return
        previous = self.session.work_mode
        self.session.work_mode = mode
        self.preferences["work_mode"] = mode
        try:
            preferences.save(self.preferences)
        except OSError as exc:
            self.session.work_mode = previous
            self.preferences["work_mode"] = previous
            self._header_work_mode.set(display_work_mode(previous, get_lang()))
            if hasattr(self, "_profile_catalog_mode"):
                self._profile_catalog_mode.set(previous)
            messagebox.showerror("Profile not saved", str(exc), parent=self.root)
            return
        if hasattr(self, "_profile_catalog_mode"):
            self._profile_catalog_mode.set(mode)
        self._profile_description.set(PROFILE_DESCRIPTIONS.get(mode, PROFILE_DESCRIPTIONS["General"]))
        self._append_local_message(
            "assistant",
            self._local_ui("profile_changed", mode=display_work_mode(mode, get_lang())),
        )

    def _toggle_online(self) -> None:
        if self._busy:
            return
        if not self.online:
            if not messagebox.askyesno(
                self._local_ui("enable_online_title"),
                self._local_ui("enable_online_body"),
                parent=self.root,
            ):
                return
            self.online = True
            self._append_local_message("assistant", self._local_ui("online_enabled"))
        else:
            self.online = False
            self._append_local_message("assistant", self._local_ui("offline_enabled"))
        self.session.offline = not self.online
        self._refresh_mode_controls()
        self._local_status.set(self._local_ui("ready_online" if self.online else "ready_offline"))

    def _append_local_message(self, speaker: str, text: str) -> None:
        self._visible_messages.append((speaker, text))
        self._render_local_message(speaker, text)

    def _render_local_message(self, speaker: str, text: str) -> None:
        self._local_chat.configure(state="normal")
        label = "B.U.T.L.E.R." if speaker == "assistant" else self._local_ui("you_label")
        timestamp = datetime.now().astimezone().strftime("%H:%M")
        self._local_chat.insert("end", f"{label}  ", speaker)
        self._local_chat.insert("end", f"{timestamp}\n", "timestamp")
        self._local_chat.insert(
            "end", f"{text}\n\n", "assistant_body" if speaker == "assistant" else "user_body",
        )
        self._local_chat.configure(state="disabled")
        self._local_chat.see("end")

    def _send_local_entry(self, _event: tk.Event) -> str:
        self._send_local()
        return "break"

    def _focus_composer(self, _event: tk.Event | None = None) -> str:
        self._local_message_entry.focus_set()
        return "break"

    def _update_composer_placeholder(self, _event: tk.Event | None = None) -> None:
        has_text = bool(self._local_message_entry.get("1.0", "end-1c").strip())
        has_focus = self._local_message_entry.focus_get() is self._local_message_entry
        if has_text or has_focus:
            self._composer_placeholder.place_forget()
        else:
            self._composer_placeholder.place(x=11, y=9)

    def _navigate_local_history(self, event: tk.Event) -> str | None:
        composer = self._local_message_entry
        cursor = composer.index("insert")
        if event.keysym == "Up" and cursor != "1.0":
            return None
        if event.keysym == "Down" and cursor != composer.index("end-1c"):
            return None
        if not self._recent_commands:
            return None
        if event.keysym == "Up":
            if self._recent_command_cursor < 0:
                self._local_command_draft = composer.get("1.0", "end-1c")
            self._recent_command_cursor = min(
                len(self._recent_commands) - 1, self._recent_command_cursor + 1,
            )
        elif event.keysym == "Down":
            self._recent_command_cursor -= 1
            if self._recent_command_cursor < 0:
                composer.delete("1.0", "end")
                composer.insert("1.0", getattr(self, "_local_command_draft", ""))
                return "break"
        else:
            return None
        composer.delete("1.0", "end")
        composer.insert("1.0", self._recent_commands[self._recent_command_cursor])
        composer.mark_set("insert", "end-1c")
        return "break"

    def _analyze_composer(self) -> None:
        text = self._local_message_entry.get("1.0", "end-1c").strip()
        if not text:
            self._local_message_entry.focus_set()
            return
        self._send_text(f"analysis:\n{text}", display_text=text)

    def _send_local(self) -> None:
        self._send_text(self._local_message_entry.get("1.0", "end-1c"))

    def _listen_local(self) -> None:
        if self._busy:
            return
        if not voice_input_installed():
            messagebox.showinfo(
                self._local_ui("voice_unavailable"), self._local_ui("voice_install"),
                parent=self.root,
            )
            return
        self._busy = True
        self._local_send_button.configure(state="disabled")
        self._local_file_button.configure(state="disabled")
        self._local_voice_button.configure(state="disabled")
        self._mode_button.configure(state="disabled")
        self._local_status.set(self._local_ui("listening"))

        future = self._executor.submit(listen_voice, self.session.user.lang)

        def done(completed: Future[str | None]) -> None:
            try:
                result = completed.result()
            except Exception as exc:
                self._events.put(("voice_error", exc))
            else:
                self._events.put(("voice", result))

        future.add_done_callback(done)

    def _clear_local_conversation(self) -> None:
        if self._busy:
            return
        if not messagebox.askyesno(
            self._local_ui("clear_chat_title"), self._local_ui("clear_chat_body"),
            parent=self.root,
        ):
            return
        self.session.history.clear()
        self._visible_messages.clear()
        self._local_chat.configure(state="normal")
        self._local_chat.delete("1.0", "end")
        self._local_chat.configure(state="disabled")
        self._last_ai_reply = ""
        self._save_ai_reply_button.configure(state="disabled")
        self._append_local_message("assistant", self._local_ui("online_intro" if self.online else "offline_intro"))
        self._append_local_message("assistant", self._local_ui("online_help" if self.online else "offline_help"))
        self._local_status.set(self._local_ui("ready_online" if self.online else "ready_offline"))
        self._focus_composer()

    def _export_conversation(self) -> None:
        if not self._visible_messages:
            return
        destination = filedialog.asksaveasfilename(
            parent=self.root, title=self._local_ui("export_chat"),
            initialfile="butler-conversation.txt", defaultextension=".txt",
            filetypes=(("Text files", "*.txt"), ("All files", "*")),
        )
        if not destination:
            return
        mode = "Online" if self.online else "Offline"
        lines = [
            "B.U.T.L.E.R. conversation export",
            f"Exported: {datetime.now().astimezone().isoformat(timespec='seconds')}",
            f"Mode: {mode} · Profile: {self.session.work_mode} · Language: {get_lang()}",
            "",
        ]
        for speaker, message in self._visible_messages:
            label = "B.U.T.L.E.R." if speaker == "assistant" else self._local_ui("you_label")
            lines.extend((f"{label}:", message, ""))
        try:
            path = Path(destination)
            path.write_text("\n".join(lines), encoding="utf-8")
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
        except OSError as exc:
            messagebox.showerror("Conversation export failed", str(exc), parent=self.root)
            return
        messagebox.showinfo(self._local_ui("export_chat"), f"Saved locally to {destination}.", parent=self.root)

    @staticmethod
    def _format_focus_time(seconds: int) -> str:
        minutes, seconds = divmod(max(0, seconds), 60)
        return f"{minutes:02d}:{seconds:02d}"

    def _start_focus_session(self) -> None:
        if self._focus_after_id is not None:
            return
        is_new_session = self._focus_remaining <= 0
        if self._focus_remaining <= 0:
            self._focus_remaining = int(self._focus_minutes_var.get()) * 60
        self._focus_length_picker.configure(state="disabled")
        self._focus_running = True
        self._focus_button.configure(text="Pause focus")
        self._tick_focus_session()
        message = (
            f"Focus session started for {self._focus_minutes_var.get()} minutes. Your timer stays on this computer."
            if is_new_session else "Focus session resumed. Your timer stays on this computer."
        )
        self._append_local_message("assistant", message)

    def _focus_length_changed(self, _event: tk.Event | None = None) -> None:
        if self._focus_remaining <= 0:
            self._focus_label.set(f"Focus ready · {int(self._focus_minutes_var.get()):02d}:00")

    def _toggle_focus_session(self) -> None:
        if self._focus_after_id is not None:
            self.root.after_cancel(self._focus_after_id)
            self._focus_after_id = None
            self._focus_running = False
            self._focus_button.configure(text="Resume focus")
            self._focus_label.set(f"Focus paused · {self._format_focus_time(self._focus_remaining)}")
        else:
            self._start_focus_session()

    def _tick_focus_session(self) -> None:
        if not self._focus_running:
            return
        self._focus_label.set(f"Focus · {self._format_focus_time(self._focus_remaining)}")
        if self._focus_remaining <= 0:
            self._focus_running = False
            self._focus_after_id = None
            self._focus_button.configure(text="Start focus")
            self._focus_length_picker.configure(state="readonly")
            self._focus_label.set("Focus complete · take a break")
            self.root.bell()
            self._append_local_message("assistant", "Your focus session is complete. Take a short break when you’re ready.")
            return
        self._focus_remaining -= 1
        self._focus_after_id = self.root.after(1000, self._tick_focus_session)

    def _reset_focus_session(self) -> None:
        if self._focus_after_id is not None:
            self.root.after_cancel(self._focus_after_id)
        self._focus_after_id = None
        self._focus_running = False
        self._focus_remaining = 0
        self._focus_length_picker.configure(state="readonly")
        self._focus_button.configure(text="Start focus")
        self._focus_label.set(f"Focus ready · {int(self._focus_minutes_var.get()):02d}:00")

    def _open_file(self) -> None:
        if self._busy:
            return
        path = filedialog.askopenfilename(
            parent=self.root, title="Open a file for text analysis",
            filetypes=(("Readable documents", "*.txt *.md *.rst *.csv *.tsv *.json *.yaml *.yml *.xml *.html *.htm *.log *.ini *.cfg *.conf *.py *.js *.ts *.tsx *.jsx *.java *.c *.h *.cpp *.rs *.go *.sh *.sql *.toml *.pdf *.docx *.odt *.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp"), ("All files", "*")),
        )
        if not path:
            return
        source = Path(path)
        self._busy = True
        self._local_send_button.configure(state="disabled")
        self._local_file_button.configure(state="disabled")
        self._local_voice_button.configure(state="disabled")
        self._mode_button.configure(state="disabled")
        self._local_status.set("Reading file locally…")
        future = self._executor.submit(self._extract_file_text, source)

        def done(completed: Future[str]) -> None:
            try:
                extracted = completed.result()
            except Exception as exc:
                self._events.put(("error", exc))
            else:
                self._events.put(("file_result", (source.name, extracted)))

        future.add_done_callback(done)

    def _handle_opened_file(self, name: str, extracted: str) -> None:
        source_name = Path(name).name
        if not extracted.strip():
            messagebox.showinfo("No readable text", "This file contains no extractable text. Media and unknown binary formats are not executed or uploaded.", parent=self.root)
            return
        excerpt = extracted[:3500 if self.online else 12000]
        truncated = len(extracted) > len(excerpt)
        if self.online:
            detail = f"Text from {source_name} will be sent to Anthropic with your question. The file itself stays on this computer. Continue?"
            if not messagebox.askyesno("Send file text to online AI?", detail, parent=self.root):
                return
            self._send_text(f"Analyze this file text: {source_name}\n\n{excerpt}" + ("\n\n[Text truncated to 3,500 characters.]" if truncated else ""))
        else:
            self._show_local_file_preview(source_name, excerpt, truncated)

    @staticmethod
    def _extract_file_text(path: Path) -> str:
        """Extract readable text locally; never execute or upload the selected file."""
        maximum = 10 * 1024 * 1024
        if path.stat().st_size > maximum:
            raise ValueError("Files larger than 10 MB are not supported.")
        suffix = path.suffix.lower()
        if suffix in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}:
            if not shutil.which("tesseract"):
                raise ValueError("Install Tesseract OCR to read text from images. The image was not sent anywhere.")
            return LocalJarvisApp._extract_image_text(str(path))
        if suffix == ".pdf":
            tool = shutil.which("pdftotext")
            if not tool:
                raise ValueError("Install Poppler's pdftotext utility to extract PDF text.")
            result = subprocess.run([tool, "-layout", str(path), "-"], capture_output=True, text=True, timeout=30, check=True)
            return result.stdout
        if suffix in {".docx", ".odt"}:
            member = "word/document.xml" if suffix == ".docx" else "content.xml"
            with zipfile.ZipFile(path) as archive:
                try:
                    info = archive.getinfo(member)
                except KeyError as exc:
                    raise ValueError("This document does not contain its expected text content.") from exc
                if info.file_size > maximum or info.file_size > max(1, info.compress_size) * 100:
                    raise ValueError("The document expands beyond the 10 MB safe extraction limit.")
                xml_data = archive.read(info)
                if len(xml_data) > maximum:
                    raise ValueError("The document expands beyond the 10 MB safe extraction limit.")
            root = ET.fromstring(xml_data)
            return "\n".join(part.strip() for part in root.itertext() if part.strip())
        raw = path.read_bytes()
        if b"\x00" in raw[:8192]:
            raise ValueError("This appears to be a binary file. Supported files are readable text, images, PDFs, DOCX, and ODT.")
        try:
            return raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("This file is not UTF-8 text. It was not modified, executed, or uploaded.") from exc

    def _show_local_file_preview(self, name: str, text: str, truncated: bool) -> None:
        window = tk.Toplevel(self.root)
        window.title(f"Local file preview · {name}")
        window.transient(self.root)
        window.geometry("760x520")
        panel = ttk.Frame(window, style="Panel.TFrame", padding=14)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text=f"{name} · read locally · no network request", style="Panel.TLabel").pack(anchor="w", pady=(0, 8))
        body = ttk.Frame(panel, style="Panel.TFrame")
        body.pack(fill="both", expand=True)
        view = tk.Text(body, wrap="word", background=COLORS["panel_light"], foreground=COLORS["text"])
        bar = ttk.Scrollbar(body, orient="vertical", command=view.yview)
        view.configure(yscrollcommand=bar.set)
        view.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        view.insert("1.0", text + ("\n… (preview truncated)" if truncated else ""))
        view.configure(state="disabled")
        ttk.Button(panel, text="Close", command=window.destroy).pack(anchor="e", pady=(8, 0))

    def _choose_ocr_image(self) -> None:
        if self._busy:
            return
        image_path = filedialog.askopenfilename(
            parent=self.root,
            title="Choose an image for local OCR",
            filetypes=(("Images", "*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.webp"), ("All files", "*")),
        )
        if not image_path:
            return
        if not shutil.which("tesseract"):
            self._append_local_message("assistant", "OCR needs Tesseract installed. The selected image was not uploaded or sent anywhere.")
            return
        self._busy = True
        self._mode_button.configure(state="disabled")
        self._local_send_button.configure(state="disabled")
        self._local_status.set("Reading image locally…")
        future = self._executor.submit(self._extract_image_text, image_path)

        def done(completed: Future[str]) -> None:
            try:
                result = completed.result()
            except Exception as exc:
                self._events.put(("error", exc))
            else:
                self._events.put(("ocr_result", result))

        future.add_done_callback(done)

    def _open_code_review(self) -> None:
        if not self.online:
            return
        window = tk.Toplevel(self.root)
        window.title(self._local_ui("code_review"))
        window.transient(self.root)
        window.geometry("680x500")
        frame = ttk.Frame(window, style="Panel.TFrame", padding=14)
        frame.pack(fill="both", expand=True)
        ttk.Label(
            frame,
            text="Paste code for review. B.U.T.L.E.R. will inspect it as text and will not execute it. Online mode sends it to Anthropic.",
            style="Panel.TLabel", wraplength=630,
        ).pack(anchor="w", pady=(0, 10))
        code = tk.Text(frame, wrap="none", undo=True, background=COLORS["panel_light"],
                       foreground=COLORS["text"], insertbackground=COLORS["text"])
        code.pack(fill="both", expand=True)

        def submit() -> None:
            source = code.get("1.0", "end").strip()
            if not source:
                return
            if len(source) > 3800:
                messagebox.showwarning("Code review", "Keep the pasted code under 3,800 characters.", parent=window)
                return
            window.destroy()
            self._send_text("review code:\n" + source)

        ttk.Button(frame, text="Review code", style="Accent.TButton", command=submit).pack(anchor="e", pady=(10, 0))
        code.focus_set()

    @staticmethod
    def _extract_image_text(image_path: str) -> str:
        result = subprocess.run(
            [shutil.which("tesseract") or "tesseract", image_path, "stdout"],
            capture_output=True, text=True, timeout=45, check=True,
        )
        extracted = result.stdout.strip()
        if not extracted:
            return "No text was detected in that image."
        return extracted[:12000] + ("\n… (truncated)" if len(extracted) > 12000 else "")

    def _export_ocr_text(self) -> None:
        if not self._last_ocr_text:
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="Export OCR text", initialfile="jarvis-ocr.txt",
            defaultextension=".txt", filetypes=(("Text files", "*.txt"), ("All files", "*")),
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as output:
                output.write(self._last_ocr_text)
                output.write("\n")
        except OSError as exc:
            messagebox.showerror("OCR export failed", str(exc), parent=self.root)
            return
        messagebox.showinfo("OCR exported", f"Text saved to {path}.", parent=self.root)

    def _save_ai_reply(self) -> None:
        if not self._last_ai_reply:
            return
        window = tk.Toplevel(self.root)
        window.title(self._local_ui("save_ai_reply"))
        window.transient(self.root)
        window.geometry("540x360")
        panel = ttk.Frame(window, style="Panel.TFrame", padding=14)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text=self._local_ui("save_reply_hint"), style="Panel.TLabel",
                  wraplength=500).pack(anchor="w", pady=(0, 8))
        answer = self._last_ai_reply.split("\n\nSources (review before relying on them):", 1)[0].strip()
        text_box = tk.Text(panel, wrap="word", height=9, background=COLORS["panel_light"],
                           foreground=COLORS["text"], insertbackground=COLORS["text"])
        text_box.pack(fill="both", expand=True)
        text_box.insert("1.0", answer)
        count = tk.StringVar(value=f"{len(answer)} / {memory.MAX_MEMORY_CHARS}")
        ttk.Label(panel, textvariable=count, style="Muted.TLabel").pack(anchor="w", pady=(5, 0))

        def update_count(_event: tk.Event) -> None:
            count.set(f"{len(text_box.get('1.0', 'end-1c'))} / {memory.MAX_MEMORY_CHARS}")

        def save() -> None:
            detail = text_box.get("1.0", "end").strip()
            if not detail:
                return
            if len(detail) > memory.MAX_MEMORY_CHARS:
                messagebox.showwarning(
                    "Memory limit", f"Shorten this to {memory.MAX_MEMORY_CHARS} characters or fewer.",
                    parent=window,
                )
                return
            try:
                memory.remember(self.session.user.uid, detail)
            except OSError as exc:
                messagebox.showerror("Could not save memory", str(exc), parent=window)
                return
            window.destroy()
            self._append_local_message("assistant", t("memory_saved"))

        text_box.bind("<KeyRelease>", update_count)
        controls = ttk.Frame(panel, style="Panel.TFrame")
        controls.pack(fill="x", pady=(8, 0))
        ttk.Button(controls, text=self._local_ui("close"), style="Quiet.TButton",
                   command=window.destroy).pack(side="right")
        ttk.Button(controls, text=self._local_ui("save_ai_reply"), style="Accent.TButton",
                   command=save).pack(side="right", padx=(0, 8))
        text_box.focus_set()

    def _send_text(self, text: str, *, display_text: str | None = None) -> None:
        text = text.strip()
        shown_text = (display_text if display_text is not None else text).strip()
        if not text or self._busy:
            return
        if shown_text.lower() not in {"exit", "quit", "goodbye", "bye"}:
            self._remember_command(shown_text)
        if self._local_message_entry.get("1.0", "end-1c").strip() == shown_text:
            self._local_message_entry.delete("1.0", "end")
        self._append_local_message("user", shown_text)
        if text.lower() in {"exit", "quit", "goodbye", "bye"}:
            self._append_local_message("assistant", t("goodbye"))
            self.close()
            return
        self._busy = True
        self._local_send_button.configure(state="disabled")
        self._local_file_button.configure(state="disabled")
        self._local_voice_button.configure(state="disabled")
        self._mode_button.configure(state="disabled")
        self._local_status.set(self._local_ui("working_online" if self.online else "working_offline"))
        history_before = tuple(
            (item.get("role"), item.get("content")) for item in self.session.history
        )
        future = self._executor.submit(handle, text, self.session)

        def done(completed: Future[str]) -> None:
            try:
                reply = completed.result()
            except Exception as exc:
                self._events.put(("error", exc))
            else:
                ai_generated = bool(
                    self.session.history
                    and tuple((item.get("role"), item.get("content")) for item in self.session.history) != history_before
                    and self.session.history[-1].get("role") == "assistant"
                    and self.session.history[-1].get("content") == reply
                )
                self._events.put(("reply", {"text": reply, "ai_generated": ai_generated}))

        future.add_done_callback(done)

    def _poll_local_events(self) -> None:
        self._event_poll_timer = None
        try:
            while True:
                kind, value = self._events.get_nowait()
                self._busy = False
                self._local_send_button.configure(state="normal")
                self._local_file_button.configure(state="normal")
                self._local_voice_button.configure(state="normal")
                self._mode_button.configure(state="normal")
                if kind == "reply":
                    payload = value if isinstance(value, dict) else {"text": str(value)}
                    reply = str(payload.get("text", ""))
                    self._append_local_message("assistant", reply)
                    if payload.get("ai_generated"):
                        self._last_ai_reply = reply
                        self._save_ai_reply_button.configure(state="normal")
                    if self._speech_enabled:
                        self.session.speaker.speak(reply)
                    self._local_status.set(self._local_ui("ready_online" if self.online else "ready_offline"))
                elif kind == "voice":
                    if value:
                        heard = str(value)
                        wake_command = strip_wake_word(heard)
                        command = wake_command if wake_command is not None else heard.strip()
                        if is_voice_cancel(command):
                            self._local_status.set(self._local_ui("cancelled"))
                        elif command:
                            self._send_text(command)
                        else:
                            self._local_status.set(self._local_ui("no_speech"))
                    else:
                        self._local_status.set(self._local_ui("no_speech"))
                elif kind == "voice_error":
                    if isinstance(value, VoiceRecognitionError):
                        message = self._local_ui("voice_network_error")
                    elif isinstance(value, VoiceUnavailable):
                        message = self._local_ui("voice_device_error")
                    else:
                        message = self._local_ui("voice_device_error")
                        log.error(
                            "Local voice input failed",
                            exc_info=(type(value), value, value.__traceback__)
                            if isinstance(value, BaseException) else None,
                        )
                    self._local_status.set(message)
                elif kind == "ocr_result":
                    self._last_ocr_text = str(value)
                    self._export_ocr_button.configure(state="normal")
                    self._append_local_message("assistant", "Text recognized locally:\n" + str(value))
                    self._local_status.set(self._local_ui("ready_online" if self.online else "ready_offline"))
                elif kind == "file_result":
                    name, extracted = value
                    self._handle_opened_file(str(name), str(extracted))
                    if not self._busy:
                        self._local_status.set(self._local_ui("ready_online" if self.online else "ready_offline"))
                elif kind == "notification":
                    self._append_local_message("assistant", str(value))
                    self._local_status.set(self._local_ui("ready_online" if self.online else "ready_offline"))
                else:
                    if isinstance(value, BaseException):
                        log.error(
                            "Local B.U.T.L.E.R. command failed",
                            exc_info=(type(value), value, value.__traceback__),
                        )
                    else:
                        log.error("Local B.U.T.L.E.R. command failed: %s", value)
                    self._append_local_message(
                        "assistant", f"Command failed: {type(value).__name__}: {value}",
                    )
                    self._local_status.set("Command failed · See local log")
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self._event_poll_timer = self.root.after(
                EVENT_POLL_INTERVAL_MS, self._poll_local_events,
            )

    def _refresh_local_monitor(self) -> None:
        self._monitor_timer = None
        if not self._monitor_allowed:
            for key in (
                "cpu", "cpu_temperature", "memory", "storage", "gpu_temperature", "network",
            ):
                getattr(self, f"_local_metric_{key}").configure(text="Disabled")
            return
        try:
            snapshot = self._monitor.sample()
            self._local_metric_cpu.configure(
                text=f"{snapshot.cpu_percent:.0f}%" if snapshot.cpu_percent is not None else "…",
            )
            self._local_metric_cpu_temperature.configure(
                text=format_temperature(snapshot.cpu_temperature_c),
            )
            self._local_metric_memory.configure(
                text=f"{snapshot.memory_percent:.0f}%"
                if snapshot.memory_percent is not None else "N/A",
            )
            self._local_metric_storage.configure(text=f"{snapshot.disk_percent:.0f}%")
            self._local_metric_gpu_temperature.configure(
                text=format_temperature(snapshot.gpu_temperature_c),
            )
            receive = format_rate(snapshot.network_receive_bytes_per_second)
            send = format_rate(snapshot.network_send_bytes_per_second)
            self._local_metric_network.configure(text=f"↓ {receive}  ↑ {send}")
        except OSError as exc:
            log.warning("Could not refresh local monitor (%s)", type(exc).__name__)
            for key in (
                "cpu", "cpu_temperature", "memory", "storage", "gpu_temperature", "network",
            ):
                getattr(self, f"_local_metric_{key}").configure(text="N/A")
        self._monitor_timer = self.root.after(1000, self._refresh_local_monitor)

    def close(self) -> None:
        if self._focus_after_id is not None:
            self.root.after_cancel(self._focus_after_id)
            self._focus_after_id = None
        if self._event_poll_timer is not None:
            self.root.after_cancel(self._event_poll_timer)
            self._event_poll_timer = None
        if self._ai_setup_timer is not None:
            self.root.after_cancel(self._ai_setup_timer)
            self._ai_setup_timer = None
        if self._monitor_timer is not None:
            self.root.after_cancel(self._monitor_timer)
            self._monitor_timer = None
        self.session.close()
        self.session.speaker.close()
        self._executor.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


def main() -> None:
    config.setup_logging()
    root = tk.Tk()
    _enable_fullscreen(root)
    JarvisApp(root)
    root.mainloop()


def main_local(lang: str | None = None, *, online: bool = False) -> None:
    config.setup_logging()
    root = tk.Tk()
    _enable_fullscreen(root)
    LocalJarvisApp(root, lang, online=online)
    root.mainloop()
