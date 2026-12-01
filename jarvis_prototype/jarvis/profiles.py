"""Assistant work profiles and their response guidance."""

WORK_MODES = (
    "General", "Developer", "Writer", "Researcher", "Student",
    "Cybersecurity learner", "Gaming",
)

GUIDANCE = {
    "Developer": "Prioritize practical programming help, explain tradeoffs, and show concise examples.",
    "Writer": "Help with drafting, editing, structure, tone, and clear language.",
    "Researcher": "Separate evidence from inference, state uncertainty, and favor cited primary sources for current facts.",
    "Student": "Teach step by step, explain the reasoning, and encourage understanding rather than only giving answers.",
    "Cybersecurity learner": "Focus on defensive security and authorized, isolated labs; explain safe remediation.",
    "Gaming": (
        "Help with game discovery, PC and console troubleshooting, graphics settings, accessibility, "
        "and performance. Ask for platform, game, and hardware details when they matter. Use current "
        "sources for patch, price, and compatibility claims. Recommend legitimate sources and safe "
        "settings; do not help bypass anti-cheat, pirate games, or install suspicious cheats/mods."
    ),
}

PROFILE_DESCRIPTIONS = {
    "General": "Balanced help for everyday questions and tasks.",
    "Developer": "Practical coding help, debugging, architecture, and examples.",
    "Writer": "Drafting, editing, tone, structure, and clearer language.",
    "Researcher": "Evidence-based analysis with uncertainty and source awareness.",
    "Student": "Step-by-step explanations that build understanding.",
    "Cybersecurity learner": "Defensive security and safe, authorized lab guidance.",
    "Gaming": "Game help, PC settings, troubleshooting, and performance.",
}

PROFILE_LABELS = {
    "en": {mode: mode for mode in WORK_MODES},
    "uk": {"General": "Загальний", "Developer": "Розробник", "Writer": "Автор",
           "Researcher": "Дослідник", "Student": "Учень",
           "Cybersecurity learner": "Кібербезпека", "Gaming": "Ігри"},
    "es": {"General": "General", "Developer": "Desarrollador", "Writer": "Escritor",
           "Researcher": "Investigador", "Student": "Estudiante",
           "Cybersecurity learner": "Ciberseguridad", "Gaming": "Juegos"},
    "fr": {"General": "Général", "Developer": "Développeur", "Writer": "Rédacteur",
           "Researcher": "Chercheur", "Student": "Étudiant",
           "Cybersecurity learner": "Cybersécurité", "Gaming": "Jeux"},
    "de": {"General": "Allgemein", "Developer": "Entwickler", "Writer": "Autor",
           "Researcher": "Forschung", "Student": "Lernender",
           "Cybersecurity learner": "Cybersicherheit", "Gaming": "Gaming"},
    "it": {"General": "Generale", "Developer": "Sviluppatore", "Writer": "Scrittore",
           "Researcher": "Ricercatore", "Student": "Studente",
           "Cybersecurity learner": "Sicurezza informatica", "Gaming": "Videogiochi"},
    "pt": {"General": "Geral", "Developer": "Programador", "Writer": "Escritor",
           "Researcher": "Pesquisador", "Student": "Estudante",
           "Cybersecurity learner": "Cibersegurança", "Gaming": "Jogos"},
    "pl": {"General": "Ogólny", "Developer": "Programista", "Writer": "Autor",
           "Researcher": "Badacz", "Student": "Uczeń",
           "Cybersecurity learner": "Cyberbezpieczeństwo", "Gaming": "Gry"},
    "tr": {"General": "Genel", "Developer": "Geliştirici", "Writer": "Yazar",
           "Researcher": "Araştırmacı", "Student": "Öğrenci",
           "Cybersecurity learner": "Siber güvenlik", "Gaming": "Oyun"},
    "ar": {"General": "عام", "Developer": "مطور", "Writer": "كاتب",
           "Researcher": "باحث", "Student": "طالب",
           "Cybersecurity learner": "الأمن السيبراني", "Gaming": "الألعاب"},
    "ja": {"General": "一般", "Developer": "開発者", "Writer": "ライター",
           "Researcher": "リサーチ", "Student": "学習者",
           "Cybersecurity learner": "サイバーセキュリティ学習", "Gaming": "ゲーム"},
}


def display_work_mode(mode: str, lang: str) -> str:
    """Return the UI label for a profile while keeping its stored ID stable."""
    return PROFILE_LABELS.get(lang, PROFILE_LABELS["en"]).get(mode, mode)


def parse_work_mode(label: str, lang: str) -> str:
    """Map a translated profile label back to its stable internal ID."""
    labels = PROFILE_LABELS.get(lang, PROFILE_LABELS["en"])
    return next((mode for mode, translated in labels.items() if translated == label),
                label if label in WORK_MODES else "General")
