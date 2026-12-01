from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jarvis.assistant import Session, handle
from jarvis.assistant.speech import Speaker
from jarvis.i18n import set_lang


def test_cybersecurity_course_lessons_and_quizzes(user):
    session = Session(user, Speaker(enabled=False))
    outline = handle("cybersecurity course", session)
    assert "8 lessons" in outline
    assert "Security fundamentals" in outline

    lesson = handle("cybersecurity lesson 1", session)
    assert "Least privilege" in lesson
    assert "cybersecurity quiz 1" in lesson
    assert "Correct." in handle("cybersecurity quiz 1 b", session)
    assert "Not quite." in handle("cybersecurity quiz 1 a", session)


def test_cybersecurity_course_is_available_in_ukrainian(user):
    set_lang("uk")
    try:
        session = Session(user, Speaker(enabled=False))
        assert "Курс із кібербезпеки" in handle("курс кібербезпеки", session)
        assert "Урок 1" in handle("урок кібербезпеки 1", session)
        assert "Правильно" in handle("тест кібербезпеки 1 b", session)
    finally:
        set_lang("en")
