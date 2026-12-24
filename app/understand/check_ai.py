"""Check the AI's answer: the AI only suggests, and our code refuses anything it doesn't know.

"Deliver at midnight" stops here, because midnight is not one of our slots. A bad answer or no answer gets one
more try. When Google is only busy, we wait a little longer each time. After that we return nothing, and a person has
to read the message. We never guess.
"""
import logging
from time import sleep

from pydantic import ValidationError

from app.foundation.handover_shapes import Facts

TRIES = 2
SLOW_TRIES = 1  # more, only when no answer came in time. Then nothing was wrong with it, it was just slow
BUSY_WAITS = (1, 2, 4)  # seconds. Asking a busy Google again at once only gets another no


class NotUsable(Exception):
    """The AI is down, too slow, refused, or said something that can't be true."""


class Busy(NotUsable):
    """Google gets too many questions from us at the moment. It was not even read, so it costs nothing."""


class Slow(NotUsable):
    """No answer in time. A new question is usually answered at once."""


def checked(ask, today, once=False):
    """`ask` asks the AI and returns its words. Gives back the facts, or None when a person has to take over.
    `once`: only an extra question, so without an answer we go on at once."""
    left, slow, waits = (1, 0, []) if once else (TRIES, SLOW_TRIES, list(BUSY_WAITS))
    while left:
        try:
            facts = Facts.model_validate_json(ask())
            if facts.day and facts.day < today:
                raise NotUsable("it gave a day that is over")
            return facts
        except Busy:
            logging.warning("the AI is busy")
            if not waits:
                return None
            sleep(waits.pop(0))
        except (NotUsable, ValidationError) as problem:  # only the kind of problem, because its text holds the answer
            logging.warning("the AI's answer was not usable: %s", type(problem).__name__)
            if isinstance(problem, Slow) and slow:
                slow -= 1
            else:
                left -= 1
    return None
