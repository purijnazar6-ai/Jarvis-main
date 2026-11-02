"""Tkinter desktop interface for Jarvis."""
from __future__ import annotations

import logging
import queue
import tkinter as tk
from concurrent.futures import Future, ThreadPoolExecutor
from tkinter import messagebox, ttk
from typing import Callable

from . import auth, config
from .assistant import Session, handle
from .assistant.speech import Speaker, listen_voice, voice_libs_installed
from .i18n import LANGUAGE_NAMES, SUPPORTED, get_lang, set_lang, t

log = logging.getLogger(__name__)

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
        "en": "Jarvis is thinking…", "uk": "Jarvis обмірковує відповідь…",
        "es": "Jarvis está pensando…", "fr": "Jarvis réfléchit…",
        "de": "Jarvis denkt nach…", "it": "Jarvis sta pensando…",
        "pt": "O Jarvis está a pensar…", "pl": "Jarvis myśli…",
        "tr": "Jarvis düşünüyor…", "ar": "جارٍ التفكير…",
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
        "en": "Install pyttsx3, SpeechRecognition, and PyAudio to enable voice features.",
        "uk": "Щоб увімкнути голосові функції, встановіть pyttsx3, SpeechRecognition і PyAudio.",
        "es": "Instala pyttsx3, SpeechRecognition y PyAudio para activar las funciones de voz.",
        "fr": "Installez pyttsx3, SpeechRecognition et PyAudio pour activer les fonctions vocales.",
        "de": "Installiere pyttsx3, SpeechRecognition und PyAudio für Sprachfunktionen.",
        "it": "Installa pyttsx3, SpeechRecognition e PyAudio per abilitare le funzioni vocali.",
        "pt": "Instale pyttsx3, SpeechRecognition e PyAudio para ativar as funções de voz.",
        "pl": "Zainstaluj pyttsx3, SpeechRecognition i PyAudio, aby włączyć funkcje głosowe.",
        "tr": "Ses özelliklerini etkinleştirmek için pyttsx3, SpeechRecognition ve PyAudio'yu kurun.",
        "ar": "ثبّت pyttsx3 وSpeechRecognition وPyAudio لتفعيل ميزات الصوت.",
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
        "en": "You must be at least 18 years old to use Jarvis.",
        "uk": "Щоб користуватися Jarvis, вам має бути щонайменше 18 років.",
        "es": "Debes tener al menos 18 años para usar Jarvis.",
        "fr": "Vous devez avoir au moins 18 ans pour utiliser Jarvis.",
        "de": "Du musst mindestens 18 Jahre alt sein, um Jarvis zu nutzen.",
        "it": "Devi avere almeno 18 anni per usare Jarvis.",
        "pt": "Tem de ter pelo menos 18 anos para utilizar o Jarvis.",
        "pl": "Aby korzystać z Jarvisa, musisz mieć co najmniej 18 lat.",
        "tr": "Jarvis'i kullanmak için en az 18 yaşında olmalısınız.",
        "ar": "يجب ألا يقل عمرك عن 18 عامًا لاستخدام Jarvis.",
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
}

COLORS = {
    "background": "#0b1220",
    "panel": "#111c2f",
    "panel_light": "#18263c",
    "border": "#24344e",
    "text": "#edf4ff",
    "muted": "#9aabc3",
    "accent": "#36c8d8",
    "accent_hover": "#56d9e7",
}


class JarvisApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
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
        self._language_var = tk.StringVar(value=self._language_label("en"))

        config.setup_logging()
        self.root.title("Jarvis")
        self.root.geometry("1120x760")
        self.root.minsize(760, 580)
        self.root.configure(bg=COLORS["background"])
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._configure_styles()
        self.show_auth("login")
        self.root.after(100, self._poll_events)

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
            "TLabel", background=COLORS["background"], foreground=COLORS["text"],
            font=("TkDefaultFont", 10),
        )
        style.configure(
            "Panel.TLabel", background=COLORS["panel"], foreground=COLORS["text"],
        )
        style.configure(
            "Muted.TLabel", background=COLORS["panel"], foreground=COLORS["muted"],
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
        style.configure(
            "TCombobox", fieldbackground=COLORS["panel_light"],
            background=COLORS["panel_light"], foreground=COLORS["text"],
            arrowcolor=COLORS["text"], padding=7,
        )
        style.map(
            "TCombobox", fieldbackground=[("readonly", COLORS["panel_light"])],
            selectbackground=[("readonly", COLORS["panel_light"])],
            selectforeground=[("readonly", COLORS["text"])],
        )
        style.configure(
            "Accent.TButton", background=COLORS["accent"], foreground="#06141c",
            font=("TkDefaultFont", 10, "bold"), padding=(14, 10), borderwidth=0,
        )
        style.map(
            "Accent.TButton",
            background=[("active", COLORS["accent_hover"]), ("disabled", COLORS["border"])],
        )
        style.configure(
            "Quiet.TButton", background=COLORS["panel_light"], foreground=COLORS["text"],
            padding=(10, 8), borderwidth=0,
        )
        style.map("Quiet.TButton", background=[("active", COLORS["border"])])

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
            log.exception("Could not save the selected Jarvis language")
            messagebox.showerror(self._ui("error_title"), str(exc), parent=self.root)
            return
        set_lang(code)
        if self.session is not None and self.current_user is not None:
            user, session = self.current_user, self.session
            messages = list(self._chat_messages)
            self._open_chat(user, session=session, messages=messages)
        self._set_status(self._ui("language_saved"))

    def show_auth(self, mode: str) -> None:
        self.current_user = None
        self._auth_mode = mode
        self._fields = {}
        self._clear()

        page = ttk.Frame(self.root, padding=(36, 24))
        page.pack(fill="both", expand=True)
        page.columnconfigure(0, weight=1)
        page.rowconfigure(2, weight=1)

        brand = ttk.Frame(page)
        brand.grid(row=0, column=0, sticky="ew", pady=(8, 24))
        ttk.Label(brand, text="JARVIS", style="Title.TLabel").pack(anchor="center")
        ttk.Label(
            brand, text=self._ui("tagline"),
            style="Subtitle.TLabel",
        ).pack(anchor="center", pady=(5, 0))

        card = ttk.Frame(page, style="Panel.TFrame", padding=(30, 25))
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
            log.exception("Could not create the Jarvis account")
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
            log.exception("Could not restore the Jarvis account")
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
        self.current_user = user
        self.session = session or Session(user, Speaker(enabled=False, lang=user.lang))
        self._clear()

        shell = ttk.Frame(self.root, padding=16)
        shell.pack(fill="both", expand=True)
        shell.rowconfigure(1, weight=1)
        shell.columnconfigure(1, weight=1)

        header = ttk.Frame(shell, style="Panel.TFrame", padding=(18, 12))
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ttk.Label(header, text="JARVIS", font=("TkDefaultFont", 17, "bold"),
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

        sidebar = ttk.Frame(shell, style="Panel.TFrame", padding=15)
        sidebar.grid(row=1, column=0, sticky="nsw", padx=(0, 12))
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
        ttk.Separator(sidebar).pack(fill="x", pady=17)
        ttk.Label(sidebar, text=self._ui("privacy_title"), style="Muted.TLabel",
                  font=("TkDefaultFont", 9, "bold")).pack(anchor="w", pady=(0, 6))
        ttk.Label(
            sidebar,
            text=self._ui("privacy_detail"),
            style="Muted.TLabel", wraplength=175, justify="left",
        ).pack(anchor="w")

        conversation = ttk.Frame(shell, style="Panel.TFrame", padding=14)
        conversation.grid(row=1, column=1, sticky="nsew")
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
        self._voice_button = ttk.Button(
            composer, text=self._ui("voice"), style="Quiet.TButton", command=self._listen,
        )
        self._voice_button.grid(row=0, column=1, padx=(0, 8))
        ttk.Button(
            composer, text=self._ui("send"), style="Accent.TButton", command=self._send,
        ).grid(row=0, column=2)
        self._status_var = tk.StringVar(value=self._ui("ready"))
        ttk.Label(conversation, textvariable=self._status_var,
                  style="Muted.TLabel").grid(row=2, column=0, columnspan=2,
                                             sticky="w", pady=(8, 0))
        self._message_entry.focus_set()

    def _append_message(self, speaker: str, text: str, tag: str) -> None:
        if not hasattr(self, "_chat") or not self._chat.winfo_exists():
            return
        self._chat_messages.append((speaker, text, tag))
        self._chat.configure(state="normal")
        speaker_label = "Jarvis" if speaker == "assistant" else self._ui("you")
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
                self._events.put(("error", exc))
            else:
                self._events.put((event_name, result))

        future.add_done_callback(done)

    def _listen(self) -> None:
        if self._busy:
            return
        if not voice_libs_installed():
            messagebox.showinfo(
                self._ui("voice_unavailable"), self._ui("voice_install"),
                parent=self.root,
            )
            return
        lang = self.current_user.lang if self.current_user else "en"
        self._set_busy(True)
        self._set_status(self._ui("listening"))
        self._submit("voice", lambda: listen_voice(lang))

    def _poll_events(self) -> None:
        try:
            while True:
                kind, value = self._events.get_nowait()
                if kind == "reply":
                    self._append_message("assistant", str(value), "assistant")
                    self._set_busy(False)
                    self._message_entry.focus_set()
                elif kind == "voice":
                    self._set_busy(False)
                    if value:
                        self._send_text(str(value))
                    else:
                        self._set_status(self._ui("no_speech"))
                elif kind == "error":
                    if isinstance(value, BaseException):
                        log.error(
                            "Jarvis background operation failed",
                            exc_info=(type(value), value, value.__traceback__),
                        )
                    else:
                        log.error("Jarvis background operation failed: %s", value)
                    self._set_busy(False)
                    messagebox.showerror(
                        self._ui("error_title"),
                        self._ui("operation_failed", error=value),
                        parent=self.root,
                    )
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(100, self._poll_events)

    def _logout(self) -> None:
        if self._busy:
            return
        if self.session is not None:
            self.session.close()
            self.session.speaker.close()
        self.session = None
        self.current_user = None
        self.show_auth("login")

    def close(self) -> None:
        if self.session is not None:
            self.session.close()
            self.session.speaker.close()
        self._executor.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


def main() -> None:
    config.setup_logging()
    root = tk.Tk()
    JarvisApp(root)
    root.mainloop()
