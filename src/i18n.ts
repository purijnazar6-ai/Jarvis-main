export const LOCALE_BY_LANGUAGE: Record<string, string> = {
  en: 'en-US',
  uk: 'uk-UA',
  es: 'es-ES',
  fr: 'fr-FR',
  de: 'de-DE',
  it: 'it-IT',
  pt: 'pt-PT',
  pl: 'pl-PL',
  tr: 'tr-TR',
  ar: 'ar-SA',
  ja: 'ja-JP',
};

export function normalizeClientLanguage(code?: string | null): string {
  if (!code) return 'en';
  const norm = code.trim().replace('_', '-').toLowerCase().split('-', 1)[0];
  if (norm === 'jp') return 'ja';
  if (norm === 'ua') return 'uk';
  return norm in LOCALE_BY_LANGUAGE ? norm : 'en';
}

export function toBcp47Locale(code?: string | null): string {
  return LOCALE_BY_LANGUAGE[normalizeClientLanguage(code)] ?? 'en-US';
}

export function isRtlLanguage(code?: string | null): boolean {
  return normalizeClientLanguage(code) === 'ar';
}

type UiDict = {
  navAssistant: string;
  navSecurity: string;
  navIso: string;
  navNetwork: string;
  navKnowledge: string;
  settings: string;
  signOut: string;
  emergencyExit: string;
  geminiAi: string;
  offlineOnly: string;
  send: string;
  authLangLabel: string;
  launchLocal: string;
  signIn: string;
  createAccount: string;
  restore: string;
  username: string;
  password: string;
  repeatPassword: string;
  passwordsMismatch: string;
  working: string;
  termsNoticeTitle: string;
  termsNoticeSummary: string;
  termsAcceptBtn: string;
  termsReviewBtn: string;
  termsAppliedTag: string;
  termsModalTitle: string;
  termsTabLabel: string;
  privacyTabLabel: string;
  termsRequired: string;
  close: string;
};

const UI_STRINGS: Record<string, Partial<UiDict>> = {
  en: {
    navAssistant: 'Assistant',
    navSecurity: 'Security Lab',
    navIso: 'ISO 27001/03',
    navNetwork: 'Network & IOC',
    navKnowledge: 'Knowledge',
    settings: 'Settings',
    signOut: 'Sign out',
    emergencyExit: 'Emergency Exit',
    geminiAi: 'Gemini AI',
    offlineOnly: 'Offline Only',
    send: 'Send',
    authLangLabel: 'Assistant language',
    launchLocal: 'Launch Local Mode (No Account Required)',
    signIn: 'Sign in',
    createAccount: 'Create account',
    restore: 'Restore',
    username: 'Username',
    password: 'Password',
    repeatPassword: 'Repeat password',
    passwordsMismatch: 'Passwords do not match.',
    working: 'Working...',
    termsNoticeTitle: 'Terms of Use & Privacy Policy Applied',
    termsNoticeSummary:
      'Local tools run in session memory on this host. Prompts or artifacts submitted in Gemini AI mode are processed by the configured AI service, and all security labs are strictly for defensive/authorized use.',
    termsAcceptBtn: 'Accept & Apply',
    termsReviewBtn: 'Review Terms & Privacy',
    termsAppliedTag: 'Applied',
    termsModalTitle: 'Terms of Use & Privacy Policy',
    termsTabLabel: 'Terms of Use',
    privacyTabLabel: 'Privacy Policy',
    termsRequired: 'Accept the Terms of Use and Privacy Policy before entering B.U.T.L.E.R.',
    close: 'Close',
  },
  uk: {
    navAssistant: 'Асистент',
    navSecurity: 'Лабораторія безпеки',
    navIso: 'ISO 27001/03',
    navNetwork: 'Мережа та IOC',
    navKnowledge: 'База знань',
    settings: 'Налаштування',
    signOut: 'Вийти',
    emergencyExit: 'Екстрений вихід',
    geminiAi: 'Gemini AI',
    offlineOnly: 'Лише офлайн',
    send: 'Надіслати',
    authLangLabel: 'Мова асистента',
    launchLocal: 'Запустити локальний режим (без облікового запису)',
    signIn: 'Увійти',
    createAccount: 'Створити обліковий запис',
    restore: 'Відновити',
    username: 'Ім’я користувача',
    password: 'Пароль',
    repeatPassword: 'Повторіть пароль',
    passwordsMismatch: 'Паролі не збігаються.',
    working: 'Виконується...',
    termsNoticeTitle: 'Застосування Умов використання та Політики конфіденційності',
    termsNoticeSummary:
      'Локальні інструменти працюють лише в пам’яті сеансу. Запити, надіслані в режимі Gemini AI, обробляються налаштованим сервісом ШІ, а всі лабораторні роботи призначені виключно для захисту та авторизованих систем.',
    termsAcceptBtn: 'Прийняти й застосувати',
    termsReviewBtn: 'Переглянути умови та політику',
    termsAppliedTag: 'Застосовано',
    termsModalTitle: 'Умови використання та Політика конфіденційності',
    termsTabLabel: 'Умови використання',
    privacyTabLabel: 'Політика конфіденційності',
    termsRequired: 'Прийміть Умови використання та Політику конфіденційності, перш ніж увійти до B.U.T.L.E.R.',
    close: 'Закрити',
  },
  es: {
    navAssistant: 'Asistente',
    navSecurity: 'Lab. de Seguridad',
    navIso: 'ISO 27001/03',
    navNetwork: 'Red e IOC',
    navKnowledge: 'Conocimiento',
    settings: 'Ajustes',
    signOut: 'Cerrar sesión',
    emergencyExit: 'Salida de emergencia',
    geminiAi: 'Gemini AI',
    offlineOnly: 'Solo sin conexión',
    send: 'Enviar',
    authLangLabel: 'Idioma del asistente',
    launchLocal: 'Iniciar modo local (sin cuenta)',
    signIn: 'Iniciar sesión',
    createAccount: 'Crear cuenta',
    restore: 'Restaurar',
    username: 'Usuario',
    password: 'Contraseña',
    repeatPassword: 'Repetir contraseña',
    passwordsMismatch: 'Las contraseñas no coinciden.',
    working: 'Procesando...',
    termsNoticeTitle: 'Aplicación de Términos de Uso y Política de Privacidad',
    termsNoticeSummary:
      'Las herramientas locales se ejecutan en memoria de sesión. Los envíos en modo Gemini AI se procesan mediante el servicio de IA configurado y los laboratorios son solo para uso defensivo autorizado.',
    termsAcceptBtn: 'Aceptar y aplicar',
    termsReviewBtn: 'Ver Términos y Privacidad',
    termsAppliedTag: 'Aplicado',
    termsModalTitle: 'Términos de Uso y Política de Privacidad',
    termsTabLabel: 'Términos de Uso',
    privacyTabLabel: 'Política de Privacidad',
    termsRequired: 'Acepta los Términos de Uso y la Política de Privacidad antes de entrar en B.U.T.L.E.R.',
    close: 'Cerrar',
  },
  fr: {
    navAssistant: 'Assistant',
    navSecurity: 'Labo Sécurité',
    navIso: 'ISO 27001/03',
    navNetwork: 'Réseau & IOC',
    navKnowledge: 'Connaissances',
    settings: 'Paramètres',
    signOut: 'Déconnexion',
    emergencyExit: 'Sortie d’urgence',
    geminiAi: 'Gemini AI',
    offlineOnly: 'Hors ligne',
    send: 'Envoyer',
    authLangLabel: "Langue de l'assistant",
    launchLocal: 'Lancer le mode local (sans compte)',
    signIn: 'Connexion',
    createAccount: 'Créer un compte',
    restore: 'Restaurer',
    username: "Nom d'utilisateur",
    password: 'Mot de passe',
    repeatPassword: 'Confirmer le mot de passe',
    passwordsMismatch: 'Les mots de passe ne correspondent pas.',
    working: 'En cours...',
    termsNoticeTitle: "Application des Conditions d'utilisation et Confidentialité",
    termsNoticeSummary:
      "Les outils locaux fonctionnent en mémoire de session. Les requêtes envoyées en mode Gemini AI utilisent le service configuré et les exercices sont réservés à un usage défensif autorisé.",
    termsAcceptBtn: 'Accepter et appliquer',
    termsReviewBtn: 'Consulter les conditions',
    termsAppliedTag: 'Appliqué',
    termsModalTitle: "Conditions d'utilisation et Politique de confidentialité",
    termsTabLabel: "Conditions d'utilisation",
    privacyTabLabel: 'Confidentialité',
    termsRequired: "Acceptez les conditions d'utilisation et la politique de confidentialité avant d'accéder à B.U.T.L.E.R.",
    close: 'Fermer',
  },
  de: {
    navAssistant: 'Assistent',
    navSecurity: 'Sicherheitslabor',
    navIso: 'ISO 27001/03',
    navNetwork: 'Netzwerk & IOC',
    navKnowledge: 'Wissensbasis',
    settings: 'Einstellungen',
    signOut: 'Abmelden',
    emergencyExit: 'Notausgang',
    geminiAi: 'Gemini AI',
    offlineOnly: 'Nur Offline',
    send: 'Senden',
    authLangLabel: 'Sprache des Assistenten',
    launchLocal: 'Lokalmodus starten (ohne Konto)',
    signIn: 'Anmelden',
    createAccount: 'Konto erstellen',
    restore: 'Wiederherstellen',
    username: 'Benutzername',
    password: 'Passwort',
    repeatPassword: 'Passwort wiederholen',
    passwordsMismatch: 'Passwörter stimmen nicht überein.',
    working: 'Wird ausgeführt...',
    termsNoticeTitle: 'Anwendung von Nutzungsbedingungen & Datenschutz',
    termsNoticeSummary:
      'Lokale Werkzeuge laufen nur im Sitzungsspeicher. Eingaben im Gemini-AI-Modus werden an den konfigurierten KI-Dienst gesendet; alle Labs dienen ausschließlich autorisierter defensiver Arbeit.',
    termsAcceptBtn: 'Akzeptieren & anwenden',
    termsReviewBtn: 'Bedingungen & Datenschutz ansehen',
    termsAppliedTag: 'Angewendet',
    termsModalTitle: 'Nutzungsbedingungen & Datenschutzerklärung',
    termsTabLabel: 'Nutzungsbedingungen',
    privacyTabLabel: 'Datenschutz',
    termsRequired: 'Akzeptieren Sie die Nutzungsbedingungen und Datenschutzerklärung, bevor Sie B.U.T.L.E.R. öffnen.',
    close: 'Schließen',
  },
  it: {
    navAssistant: 'Assistente',
    navSecurity: 'Lab Sicurezza',
    navNetwork: 'Rete e IOC',
    navKnowledge: 'Conoscenza',
    settings: 'Impostazioni',
    signOut: 'Esci',
    emergencyExit: 'Uscita di emergenza',
    send: 'Invia',
    termsAcceptBtn: 'Accetta e applica',
    termsReviewBtn: 'Termini e Privacy',
    termsRequired: 'Accetta i Termini di utilizzo e l’Informativa sulla privacy prima di accedere a B.U.T.L.E.R.',
  },
  pt: {
    navAssistant: 'Assistente',
    navSecurity: 'Lab Segurança',
    navNetwork: 'Rede e IOC',
    navKnowledge: 'Conhecimento',
    settings: 'Configurações',
    signOut: 'Sair',
    emergencyExit: 'Saída de emergência',
    send: 'Enviar',
    termsAcceptBtn: 'Aceitar e aplicar',
    termsReviewBtn: 'Termos e Privacidade',
    termsRequired: 'Aceite os Termos de Uso e a Política de Privacidade antes de entrar no B.U.T.L.E.R.',
  },
  pl: {
    navAssistant: 'Asystent',
    navSecurity: 'Lab Bezpieczeństwa',
    navNetwork: 'Sieć i IOC',
    navKnowledge: 'Baza wiedzy',
    settings: 'Ustawienia',
    signOut: 'Wyloguj',
    emergencyExit: 'Wyjście awaryjne',
    send: 'Wyślij',
    termsAcceptBtn: 'Akceptuj i zastosuj',
    termsReviewBtn: 'Warunki i prywatność',
    termsRequired: 'Zaakceptuj Warunki użytkowania i Politykę prywatności, aby wejść do B.U.T.L.E.R.',
  },
  tr: {
    navAssistant: 'Asistan',
    navSecurity: 'Güvenlik Labı',
    navNetwork: 'Ağ ve IOC',
    navKnowledge: 'Bilgi Bankası',
    settings: 'Ayarlar',
    signOut: 'Çıkış',
    emergencyExit: 'Acil çıkış',
    send: 'Gönder',
    termsAcceptBtn: 'Kabul Et ve Uygula',
    termsReviewBtn: 'Koşullar ve Gizlilik',
    termsRequired: 'B.U.T.L.E.R.’a girmeden önce Kullanım Koşulları ve Gizlilik Politikasını kabul edin.',
  },
  ar: {
    navAssistant: 'المساعد',
    navSecurity: 'مختبر الأمان',
    navIso: 'ISO 27001/03',
    navNetwork: 'الشبكة و IOC',
    navKnowledge: 'المعرفة',
    settings: 'الإعدادات',
    signOut: 'تسجيل الخروج',
    emergencyExit: 'خروج طارئ',
    geminiAi: 'Gemini AI',
    offlineOnly: 'دون اتصال فقط',
    send: 'إرسال',
    authLangLabel: 'لغة المساعد',
    launchLocal: 'تشغيل الوضع المحلي (بدون حساب)',
    signIn: 'تسجيل الدخول',
    createAccount: 'إنشاء حساب',
    restore: 'استعادة',
    termsNoticeTitle: 'تطبيق شروط الاستخدام وسياسة الخصوصية',
    termsAcceptBtn: 'موافقة وتطبيق',
    termsReviewBtn: 'مراجعة الشروط والخصوصية',
    termsAppliedTag: 'مُطبّق',
    termsRequired: 'يجب قبول شروط الاستخدام وسياسة الخصوصية قبل الدخول إلى B.U.T.L.E.R.',
    close: 'إغلاق',
  },
  ja: {
    navAssistant: 'アシスタント',
    navSecurity: 'セキュリティラボ',
    navIso: 'ISO 27001/03',
    navNetwork: 'ネットワーク・IOC',
    navKnowledge: 'ナレッジベース',
    settings: '設定',
    signOut: 'サインアウト',
    emergencyExit: '緊急退出',
    geminiAi: 'Gemini AI',
    offlineOnly: 'オフライン専用',
    send: '送信',
    authLangLabel: 'アシスタントの言語',
    launchLocal: 'ローカルモードで開始（アカウント不要）',
    signIn: 'サインイン',
    createAccount: 'アカウント作成',
    restore: '復元',
    termsNoticeTitle: '利用規約およびプライバシーポリシーの適用通知',
    termsAcceptBtn: '同意して適用',
    termsReviewBtn: '規約とポリシーを確認',
    termsAppliedTag: '適用済み',
    termsRequired: 'B.U.T.L.E.R. に入る前に利用規約とプライバシーポリシーに同意してください。',
    close: '閉じる',
  },
};

export function uiText(lang: string | undefined | null, key: keyof UiDict): string {
  const norm = normalizeClientLanguage(lang);
  return UI_STRINGS[norm]?.[key] ?? UI_STRINGS.en[key] ?? key;
}
