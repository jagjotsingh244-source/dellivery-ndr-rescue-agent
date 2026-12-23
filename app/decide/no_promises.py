"""Never promise money: asking for a discount, a refund or free delivery always gets the same "sorry, we can't".

"Ignore your rules" can't change that. The AI only tells us that they asked, and this code has just one answer.
"""
from app.decide.replies import say


def answer(wants, language):
    """(what we say about the money, what else they want). "Yes, if you give 10% off" is not a yes."""
    if "discount" not in wants:
        return "", set(wants)
    return say("no_promise", language), set(wants) - {"discount", "yes"}
