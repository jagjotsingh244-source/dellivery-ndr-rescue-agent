"""Check the AI's answer: the AI only suggests, and our code refuses anything it doesn't know.

"Deliver at midnight" stops here, because midnight is not one of our slots. A bad answer or no answer gets one
more try. After that we return nothing, and a person has to read the message. We never guess.
"""
import logging

from pydantic import ValidationError

from app.foundation.handover_shapes import Facts

TRIES = 2


class NotUsable(Exception):
    """The AI is down, too slow, refused, or said something that can't be true."""


def checked(ask, today):
    """`ask` asks the AI and returns its words. Gives back the facts, or None when a person has to take over."""
    for _ in range(TRIES):
        try:
            facts = Facts.model_validate_json(ask())
            if facts.day and facts.day < today:
                raise NotUsable("it gave a day that is over")
            return facts
        except (NotUsable, ValidationError) as problem:  # only the kind of problem, because its text holds the answer
            logging.warning("the AI's answer was not usable: %s", type(problem).__name__)
    return None
