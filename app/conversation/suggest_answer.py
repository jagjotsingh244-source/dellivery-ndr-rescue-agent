"""Suggest an answer: every question offers one allowed slot, so a plain "yes" is enough."""
from datetime import timedelta

from app.decide.dates_slots import STARTS, why_not
from app.decide.replies import DAYS, SLOTS


def suggest(now):
    """The first allowed slot from tomorrow on. On a Saturday that is Monday morning."""
    for ahead in (1, 2, 3):
        day = now.date() + timedelta(days=ahead)
        for slot in STARTS:
            if why_not(day, slot, now) is None:
                return day, slot


def in_words(day, slot, now, language):
    """The day and slot as the customer would say it: "tomorrow morning", "kal subah"."""
    name = {0: "today", 1: "tomorrow"}.get((day - now.date()).days, day.weekday())
    return f"{DAYS[language][name]} {SLOTS[language][slot]}"
