"""What's allowed: the TMS says OK to almost anything, so our code decides what we may do for this brand.

The failure reason only decides what we ask first. The courier can be wrong, so a customer may ask for something
else too. Only what isn't on the brand's list is refused.
"""
from app.foundation.brand_settings import for_brand

# What the customer wants -> the action it needs. Anything else, such as "yes", needs none.
NEEDS = {"new_address": "new_address", "prepaid": "pay_online", "return": "return", "never_ordered": "return"}
# The questions we can start with -> the action a "yes" leads to.
LEADS_TO = {"address": "new_address", "pay_online": "pay_online", "return": "return", "pincode_or_return": "return"}


def may_ask(question, brand):
    """The question itself, or a simpler one if this one leads to something the brand doesn't allow."""
    if LEADS_TO.get(question) in (None, *for_brand(brand).actions):
        return question
    return "pincode" if question == "pincode_or_return" else "slot"


def split(wants, brand):
    """(what they want and may have, the actions we refuse). A new slot is always allowed: it is why we write."""
    refused = {NEEDS[want] for want in wants if want in NEEDS} - set(for_brand(brand).actions)
    return {want for want in wants if NEEDS.get(want) not in refused}, refused
