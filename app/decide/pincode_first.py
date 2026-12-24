"""Pincode check first: ask the TMS if the area is served, before anybody confirms an address, and work out the city.

Here we also collect the new address, one missing part at a time. It is not confirmed yet, so it lives only in memory,
never in our file. After a restart we ask for it again.
"""
import re
from dataclasses import dataclass, replace

from app.foundation.handover_shapes import Step
from app.foundation.keys_and_switches import read_settings
from app.timeline.one_file import open_file
from app.tms_client.clear_errors import reason
from app.tms_client.retry import call
from app.tms_client.right_key import TmsSaidNo, key_for
from app.understand import read_address
from app.understand.read_address import Found, missing

# The first three digits. These are the ten cities in the client's data. For any other one, a person has to look.
CITIES = {"110": "Delhi", "226": "Lucknow", "302": "Jaipur", "400": "Mumbai", "411": "Pune", "500": "Hyderabad",
          "560": "Bengaluru", "600": "Chennai", "641": "Coimbatore", "800": "Patna"}
# How people write these cities. Ours comes from the pincode, so theirs is left out of the street.
WRITTEN = {"Delhi": "new delhi|delhi|दिल्ली|நியூ டெல்லி|டெல்லி", "Lucknow": "lucknow|लखनऊ", "Jaipur": "jaipur|जयपुर", "Mumbai": "mumbai|bombay|मुंबई|மும்பை",
           "Pune": "pune|पुणे", "Hyderabad": "hyderabad|हैदराबाद", "Bengaluru": "bengaluru|bangalore|बेंगलुरु|बैंगलोर|பெங்களூர்|பெங்களூரு",
           "Chennai": "chennai|madras|चेन्नई|சென்னை", "Coimbatore": "coimbatore|கோயம்புத்தூர்|கோவை", "Patna": "patna|पटना"}
FIXING = {"house", "landmark", "pincode", "right_address", "confirm_address", "pincode_or_return"}  # our questions about it
WRONG = {"pincode_wrong", "pincode_not_served"}


@dataclass(frozen=True)
class Draft:
    """The new address so far. `new` and `problem` are only about the last message."""
    found: Found = Found()
    wrong: int = 0            # how many pincodes we could not use
    problem: str | None = None
    new: bool = False
    pay_online: bool = False  # they also asked for this, so we ask about it after the address


_drafts = {}   # for each case, its Draft
_answers = {}  # what the TMS said about a pincode. Every check uses one of our 30 calls a minute, so we ask once


def look(case, text, question, wants):
    """Reads the address in a message that is not covered yet, and checks the pincode. Our file must be closed."""
    draft = replace(_drafts.get(case["id"], Draft()), new=False, problem=None)
    if "new_address" not in wants and (question not in FIXING | {"address"} or wants & {"return", "never_ordered"}):
        return draft
    asked = None
    if question in ("pincode", "pincode_or_return"):
        asked = "pincode"
    elif question in ("house", "landmark") and "new_address" in wants:  # then a bare "City Bank" is an answer too
        asked = question
    found = read_address.read(text, draft.found, asked)
    new = read_address.read(text, asked=asked) != Found()
    problem = new and _problem(case, found)
    if problem:  # we never keep a pincode that we can't use
        found = Found(found.house, found.landmark)
    found = _once(found)
    draft = Draft(found, draft.wrong + (problem in WRONG), problem or None, new, draft.pay_online or "prepaid" in wants)
    _drafts[case["id"]] = draft
    return draft


def step(question, wants, draft):
    """The next step for the address. None when this message isn't about it. `question`: what they are answering."""
    if question == "return" and draft.wrong and wants <= {"no", "still_wants"}:  # back from "shall we send it back?"
        return Step(ask="pincode", lead="other_time")
    if "new_address" not in wants and question not in FIXING and not (question == "address" and (draft.new or "yes" in wants)):
        return None
    if draft.problem == "city_unknown":
        return Step(lead="not_done")
    if draft.problem:
        return Step(ask="pincode_or_return" if draft.problem in WRONG and draft.wrong > 1 else "pincode", lead=draft.problem)
    part = missing(draft.found)
    if draft.new:
        return Step(ask=part or "confirm_address", lead="address_mixed" if draft.found.mixed else "thanks")
    if question == "confirm_address" and "yes" in wants and not wants & {"no", "new_address"}:
        return Step(do="new_address") if part is None else Step(ask="confirm_address")  # a restart lost it, so ask again
    if "no" in wants and wants & {"new_slot", "still_wants"}:  # "no, the old address is fine, just come on Friday"
        return None
    if "new_address" in wants or question == "address" or (question == "confirm_address" and "no" in wants):
        return Step(ask=part or "right_address")
    return Step(ask=question, lead="thanks" if wants & {"new_slot", "prepaid"} else "not_understood")


def _once(found):
    """The city and the landmark have their own place in the address, so they don't stand in the street too."""
    city = found.pincode and city_of(found.pincode)
    if not (city and found.house):
        return found
    landmark, without = found.landmark, re.sub(rf"\s+(?:{WRITTEN[city]})$", "", found.landmark or "", flags=re.I)
    if re.search(r"\sin$", without, re.I) or read_address.A_PLACE.search(without):  # "Hotel Bangalore" is a name, so it stays
        landmark = re.sub(r"\s+in$", "", without, flags=re.I)
    parts = found.house.split(", ")
    rest = [part for part in parts if not re.fullmatch(rf"(?:city )?(?:{WRITTEN[city]})", part, re.I) and part.lower() != (landmark or "").lower()]
    return replace(found, house=", ".join(rest) or found.house, landmark=landmark)


def city_of(pincode):
    return CITIES.get(pincode[:3])


def served(key, pincode):
    """True or False, or None when the TMS doesn't answer. That is not the pincode's fault."""
    if (key, pincode) not in _answers:
        try:
            answer = call(key, "GET", "/v1/pincodes/" + pincode)
            _answers[key, pincode] = bool(answer["valid"] and answer["serviceable"])
        except (TmsSaidNo, OSError) as no:
            return False if reason(no) in WRONG else None
    return _answers[key, pincode]


def _problem(case, found):
    if found.bad_pincode:
        return "pincode_wrong"
    if found.pincode is None:
        return None
    with open_file() as db:
        key = key_for(db, case["id"], read_settings().tms_key)
    answer = served(key, found.pincode)
    if answer is None:
        return "pincode_unchecked"
    return "pincode_not_served" if not answer else None if city_of(found.pincode) else "city_unknown"


def address(case_id):
    """The whole new address, with the TMS's names for the parts. None when a part is still missing."""
    found = _drafts.get(case_id, Draft()).found
    if missing(found):
        return None
    return {"line1": found.house, "landmark": found.landmark, "city": city_of(found.pincode), "pincode": found.pincode}


def refused(case_id):
    """The TMS said no to the pincode after all. Forgets it, and gives back how many were wrong."""
    draft = _drafts.get(case_id, Draft())
    _drafts[case_id] = replace(draft, found=Found(draft.found.house, draft.found.landmark), wrong=draft.wrong + 1)
    return draft.wrong + 1


def forget(case_id):
    """The TMS has the address now, or nobody needs it any more. Gives back what else they had asked for."""
    return _drafts.pop(case_id, Draft())
