"""Brand settings: each brand's tone, languages and allowed actions. A brand lists only what differs.

The default works for every brand, so a new one can start at once. The rules are not settings: dates, STOP and
"never promise money" are the same for everybody.
"""
from dataclasses import dataclass
from typing import get_args

from app.foundation.handover_shapes import Language

ACTIONS = ("new_slot", "new_address", "pay_online", "return")


@dataclass(frozen=True)
class Settings:
    tone: str = "polite"  # or "friendly"
    languages: tuple = get_args(Language)  # the first one is for customers who write in a language it doesn't have
    actions: tuple = ACTIONS

    def language_for(self, spotted):
        return spotted if spotted in self.languages else self.languages[0]


DEFAULT = Settings()
# The client gave us no brand rules. This one is our own example, and it changes only how friendly we sound.
BRANDS = {"Bewakoof": Settings(tone="friendly")}


def for_brand(name):
    return BRANDS.get(name, DEFAULT)
