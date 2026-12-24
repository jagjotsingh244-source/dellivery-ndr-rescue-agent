"""Read the address ourselves: our own code finds the house, landmark and pincode, so the AI never sees them.

It works like reading an envelope: take out the pincode, cut the rest at the commas, then sort the pieces.
It can misread, so the customer confirms the address before it is saved. A missing part is asked for alone.
Without commas, the house and the landmark can stand in one piece. Then we guess nothing and ask for both again.
"""
import re
import unicodedata
from dataclasses import dataclass, fields, replace


@dataclass(frozen=True)
class Found:
    house: str | None = None        # house number, building and street
    landmark: str | None = None
    pincode: str | None = None
    bad_pincode: str | None = None  # what they typed, when it isn't 6 digits
    mixed: str | None = None        # house and landmark in one piece in this message, so we can't tell them apart


def missing(found):
    """The next part to ask for, or None when we have all three."""
    return next((part for part in ("house", "landmark", "pincode") if getattr(found, part) is None), None)


# Numbers that are not an address: phone numbers and money.
NOISE = re.compile(r"(?:\+?91[ -]?)?(?<!\d)[6-9]\d{4}[ -]?\d{5}(?!\d)|(?:₹|\brs\.?|\binr)\s*\d[\d,]*|\d[\d,]*\s*(?:rupees|rs\b)", re.I)
PINCODE = re.compile(r"(?P<word>pin ?code|\bpin|पिन ?कोड|पिन|பின் ?கோடு|பின்)?[\s:.-]*(?:is |hai |है |no\.? )?"
                     r"(?<![\w/-])(?P<number>\d{3} \d{3}|\d{5,7})(?![\w%])", re.I)
SENTENCE_END = re.compile(r"\n|।|(?<=[^\s.]{3})(?<!\bopp)[.!?](?=\s|$)", re.I)  # not the dots in "H.No. 7" or "opp."

HOUSE = re.compile(r"(?:\b(?:flat|house|h\.? ?no|door|plot|room|shop|makan|ghar|villa)|मकान|फ्लैट|घर|प्लॉट|வீடு|கதவு|பிளாட்)"
                   r"[\s.]*(?:(?:no\b|number\b|नंबर|எண்)(?:\s+(?:is|hai|है)\b)?)?[\s.:#-]*(?:[a-z][ -]?)?\d|\b\d+(?:st|nd|rd|th) floor", re.I)
# "B wing, flat 9" or "Tower 4, 1202": part of the house, but no house alone.
IN_FRONT = re.compile(r"(?:tower|block|wing|building|bldg)[ .:-]*(?:no\.? ?)?[a-z0-9]{1,3}|[a-z0-9]{1,3}[ -]?(?:wing|block|tower)", re.I)
# "C-4" or "12" alone could mean anything, so they count only next to a landmark or a pincode.
ONLY_A_NUMBER = re.compile(r"(?:[A-Z]{1,2}[-/ ]?)?\d{1,4}[A-Z]?(?:[/-]\w+)*(?!\w)(?!\s*(?:am|pm|baje|bje|din|days?|min|%))")

LANDMARK_AFTER = re.compile(r"(?:\b(?:landmark|near(?: to| by)?|opposite|opp|behind|beside|next to|in front of|(?<!ke )(?<!mere )pa+s me(?:in)?)\b|लैंडमार्क|(?<!के )(?<!मेरे )पास में)"
                            r"[\s:.-]*(?:is |the )*(?P<name>.+)|லேண்ட் ?மார்க்[\s:.-]+(?P<tamil>.+)", re.I)
LANDMARK_BEFORE = re.compile(r"(?P<name>.+?)\s+(?:ke (?:paas|pas|saamne|samne|peeche)\b|(?:kitta[iy]?|kitte|pakkathula?|pakkathil)\b|के (?:पास|सामने|पीछे)"
                             r"|அருகில்|எதிரில்|பின்னால்)", re.I)
# "City Bank is the landmark", also with Tamil words around it.
LANDMARK_WORD_LAST = re.compile(r"(?P<name>.+?)\s*(?:\bis (?:the|my|a)\b|தான்)?\s*(?:\blandmark\b|लैंडमार्क|லேண்ட் ?மார்க்)", re.I)
# Nobody writes "landmark" in front of these, but they are one when they come after the house.
A_PLACE = re.compile(r"(?:temple|mandir|masjid|church|gurudwara|school|college|bank|hospital|mall|petrol pump|post office|metro station"
                     r"|bus stop|medical store|water tank|मंदिर|मस्जिद|स्कूल|बैंक|अस्पताल|கோவில்|கோயில்|பள்ளி|வங்கி)$", re.I)
# A piece with one of these is about the parcel or the time, not about the place.
NOT_A_PLACE = re.compile(r"\b(?:parcel|deliver\w*|(?:today|tomorrow|morning|afternoon|evening|(?:mon|tues|wednes|thurs|fri|satur)day)(?= *$| (?:at|by|in|ku|only|morning|afternoon|evening)\b)"
                         r"|(?:subah|dopahar|shaam) ?(?:ko|tak|$)|bhej\w*|naalaikku|innaikku|varanum|vaanga(?= *$)|anuppunga|sonnen|told you|already|add (?:karo|kar do|kardo|it|pannunga))\b"
                         r"|पार्सल|डिलीवरी|भेज|सुबह|दोपहर|शाम को|பார்சல்|டெலிவரி|காலை|மதிய|மாலை|கொடுங்க|வாங்க|சொன்னே", re.I)
LAST_WORDS = re.compile(r"(?:\s+(?:hai|hain|aur|and|nu|la|da|sonnen|sonnenla|sonna|dhaan|only|please|है|हैं|और)|(?<=[a-z])\s*[\u0B80-\u0BFF]{1,5})+$", re.I)
BEFORE_THE_NUMBER = re.compile(r".*\b(?:its|it's|it is|naam|नाम|(?:number|no\.?) (?:aur|and) (?:street|road|gali)(?: is)?)\s+(?=(?:[A-Z]{1,2}[-/ ]?)?\d)", re.I)
TOLD_YOU = re.compile(r"\b(?:told|already|pehle|bataya|batayi|(?:bola|kaha) (?:tha|na))\b|बताया|पहले|சொன்னே", re.I)  # "landmark toh pehle hi bataya tha"
PEOPLE = re.compile(r"(?:^|\s)(?:aap|un|unke|us|is|kis|आप|उन|उस|इस|किस)$", re.I)  # "aap ke paas" means "do you have"


# Only a number, after we asked for the pincode, but too short or too long to be one.
NOT_SIX = re.compile(r"\W*(?:(?:sorry|it'?s|its)\W+)?(\d{1,4}|\d{8,9})\W*", re.I)


def read(text, so_far=Found(), asked=None):
    """Adds what this message says to what we already have. `asked` is the part we just asked for."""
    not_six = asked == "pincode" and NOT_SIX.fullmatch(plain(text))
    text, numbers, said_pincode = _take_out_numbers(text)
    so_far = replace(so_far, mixed=None)
    numbers = numbers or ([not_six[1]] if not_six else [])
    if missing(so_far) is None and numbers and _starts_a_house(text):
        so_far = Found()    # they saw a whole address and send a whole new one, so nothing of the old one stays
    again = missing(so_far) is None and _house_and_street(text)
    house, landmark, other = [], None, []
    for sentence in SENTENCE_END.split(text):
        in_house = False
        for piece in filter(None, (p.strip(" -:.") for p in re.split(r"[,;]", sentence))):
            if asked == "house":
                piece = BEFORE_THE_NUMBER.sub("", piece)
            name, piece = _landmark(piece)
            landmark = name or landmark
            start = HOUSE.search(piece) or ((numbers or landmark or asked or _landmark_in(text) or again) and _starts_with_number(piece))
            if start and not house:
                in_house, piece = True, piece[start.start():]
                house += [other.pop()] if other and IN_FRONT.fullmatch(other[-1]) else []
            if piece and (start or not NOT_A_PLACE.search(LAST_WORDS.sub("", piece))):
                (house if in_house else other).append(LAST_WORDS.sub("", " " + piece).strip())
    house, other = list(filter(None, house)), list(filter(None, other))
    if not landmark and len(house) > 1 and A_PLACE.search(house[-1]):
        landmark = house.pop()
    if asked == "house" and not house:
        house = other       # a house without a number, such as "Sharma Niwas, MG Road"
    mixed = landmark if landmark and not house and _mixed_up(landmark, so_far.house) else None
    if mixed:
        landmark, so_far = None, Found(so_far.house if asked == "landmark" else None, None, so_far.pincode)
    if asked == "landmark" and not (landmark or house or mixed):
        landmark = re.sub(r"^(?:it is|it's|its) ", "", ", ".join(other), flags=re.I) or None
    good = [n for n in numbers if len(n) == 6 and n[0] != "0"]
    if not (good or house or landmark or mixed or said_pincode or asked == "pincode"):
        numbers = []        # a 5-digit number alone could be anything
    new = Found(", ".join(house) or None, landmark, good[-1] if good else None, None if good or not numbers else numbers[-1], mixed)
    if new.pincode or new.bad_pincode:  # the newest pincode wins, also when it's wrong
        so_far = Found(so_far.house, so_far.landmark)
    return Found(*(getattr(new, f.name) or getattr(so_far, f.name) for f in fields(Found)))


def plain(text):
    """The same text with ordinary digits: ４, ४ and ௪ all become 4."""
    text = unicodedata.normalize("NFKC", text)
    return "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)


def _take_out_numbers(text):
    """(the text, the numbers that could be a pincode, whether the word "pincode" stood next to one)"""
    text = NOISE.sub("", plain(text).replace("\n", ", "))  # people press Enter instead of a comma
    found = list(PINCODE.finditer(text))
    numbers = [m["number"].replace(" ", "") for m in found]
    return PINCODE.sub("\n", text), numbers, any(m["word"] for m in found)


def _landmark(piece):
    """(the landmark, what is left of the piece)"""
    after, before = LANDMARK_AFTER.search(piece), LANDMARK_WORD_LAST.match(piece) or LANDMARK_BEFORE.search(piece)
    name = after and LAST_WORDS.sub("", " " + (after["name"] or after["tamil"])).strip(" -:.")
    if name and TOLD_YOU.search(name):
        return None, piece[:after.start()].strip(" -:.")
    if name:
        return name, piece[:after.start()].strip(" -:.")
    if before and not PEOPLE.search(before["name"]):
        return before["name"], ""
    return None, piece


def _mixed_up(landmark, house):
    """"12 gandhi road temple" and "address is wrong flat 302 rose villa city bank" are no landmarks: a house stands in them too.
    "Sector 14 metro station" is one. When we have the house already, only a long name with "flat 302" or "house no 5" in it counts."""
    words = len(landmark.split())
    if house:
        return words > 4 and HOUSE.search(landmark)
    return words > 3 and (HOUSE.search(landmark) or _starts_with_number(landmark)) or words > 4 and re.search(r"\d", landmark)


def _starts_a_house(text):
    return HOUSE.search(text) or any(_starts_with_number(piece.strip()) for piece in re.split(r"[,;\n]", text))


def _house_and_street(text):
    """"B-204, Example Residency, Lake Road": a number alone, then two more pieces that are not about a time."""
    pieces = [piece.strip(" -:.") for piece in re.split(r"[,;\n]", text)]
    if pieces[0].lower() in ("no", "nahi", "nahin", "illa", "नहीं", "இல்லை"):
        pieces = pieces[1:]
    return len(pieces) > 2 and ONLY_A_NUMBER.fullmatch(pieces[0]) and not any(NOT_A_PLACE.search(piece) for piece in pieces)


def _landmark_in(text):
    return any(_landmark(piece)[0] for piece in re.split(r"[,;\n]", text))


def _starts_with_number(piece):
    intro = re.match(r"(?:.*:\s*|(?:.*\baddress is|it is|it's|its)\s+)?", piece, re.I).end()
    return ONLY_A_NUMBER.match(piece, intro)
