"""Opening message: a different first message for each of the five failure reasons.

It says what the courier told us, and asks the customer, because the courier can be wrong. A plain "yes" is enough.
The last line always tells them how to stop our messages.
"""
from app.decide.replies import say
from app.foundation.brand_settings import for_brand

# The question each reason starts with. stages.py saves it, so we know what a "yes" means.
QUESTIONS = {"ADDRESS_ISSUE": "address", "COD_NOT_READY": "pay_online", "CUSTOMER_REFUSED": "want_it",
             "CUSTOMER_NOT_REACHABLE": "slot", "FUTURE_DELIVERY_REQUESTED": "slot"}


def first_question(reason):
    return QUESTIONS[reason]


def message(reason, language, brand, question):
    """`question` is the finished sentence, because a slot question already holds a day."""
    return " ".join([say("courier_" + reason, language, for_brand(brand).tone, brand=brand), question, say("send_stop", language)])
