"""Read the address ourselves: our own code finds the house, landmark and pincode, so the AI never sees them.

It works like reading an envelope: take out the pincode, cut the rest at the commas, then sort the pieces.
It can misread, so the customer confirms the address before it is saved. A missing part is asked for alone.
"""
import re
import unicodedata
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Found:
    house: str | None = None        # house number, building and street
    landmark: str | None = None
    pincode: str | None = None
    bad_pincode: str | None = None  # what they typed, when it isn't 6 digits


def missing(found):
    """The next part to ask for, or None when we have all three."""
    return next((part for part in ("house", "landmark", "pincode") if getattr(found, part) is None), None)


# Numbers that are not an address: phone numbers and money.
NOISE = re.compile(r"(?:\+?91[ -]?)?(?<!\d)[6-9]\d{4}[ -]?\d{5}(?!\d)|(?:₹|\brs\.?|\binr)\s*\d[\d,]*|\d[\d,]*\s*(?:rupees|rs\b)", re.I)
PINCODE = re.compile(r"(?P<word>pin ?code|\bpin|पिन ?कोड|पिन|பின் ?கோடு|பின்)?[\s:.-]*(?:is |no\.? )?"
                     r"(?<![\w/-])(?P<number>\d{3} \d{3}|\d{5,7})(?![\w%])", re.I)
SENTENCE_END = re.compile(r"\n|।|(?<=[^\s.]{3})(?<!\bopp)[.!?](?=\s|$)", re.I)  # not the dots in "H.No. 7" or "opp."

HOUSE = re.compile(r"(?:\b(?:flat|house|h\.? ?no|door|plot|room|shop|makan|ghar|villa)|मकान|फ्लैट|घर|प्लॉट|வீடு|கதவு|பிளாட்)"
                   r"[\s.]*(?:no\b|number\b|नंबर|எண்)?[\s.:#-]*(?:[a-z][ -]?)?\d|\b\d+(?:st|nd|rd|th) floor", re.I)
# "C-4" or "12" alone could mean anything, so they count only next to a landmark or a pincode.
ONLY_A_NUMBER = re.compile(r"(?:[A-Z]{1,2}[-/ ]?)?\d{1,4}[A-Z]?(?:[/-]\w+)*(?!\w)(?!\s*(?:am|pm|baje|bje|din|days?|min|%))")

LANDMARK_AFTER = re.compile(r"(?:\b(?:landmark|near(?: to| by)?|opposite|opp|behind|beside|next to|in front of)\b|लैंडमार्क)"
                            r"[\s:.-]*(?:is |the )*(?P<name>.+)", re.I)
LANDMARK_BEFORE = re.compile(r"(?P<name>.+?)\s+(?:ke (?:paas|pas|saamne|samne|peeche)\b|के (?:पास|सामने|पीछे)"
                             r"|அருகில்|எதிரில்|பின்னால்)", re.I)
PEOPLE = re.compile(r"(?:^|\s)(?:aap|un|unke|us|is|kis|आप|उन|उस|इस|किस)$", re.I)  # "aap ke paas" means "do you have"


def read(text, so_far=Found(), asked=None):
    """Adds what this message says to what we already have. `asked` is the part we just asked for."""
    text, numbers, said_pincode = _take_out_numbers(text)
    house, landmark, other = [], None, []
    for sentence in SENTENCE_END.split(text):
        in_house = False
        for piece in filter(None, (p.strip(" -:.") for p in re.split(r"[,;]", sentence))):
            name, piece = _landmark(piece)
            landmark = name or landmark
            start = HOUSE.search(piece) or ((numbers or landmark or asked or _landmark_in(text)) and _starts_with_number(piece))
            if start and not house:
                in_house, piece = True, piece[start.start():]
            if piece:
                (house if in_house else other).append(piece)
    if asked == "house" and not house:
        house = other       # a house without a number, such as "Sharma Niwas, MG Road"
    if asked == "landmark" and not (landmark or house):
        landmark = ", ".join(other) or None
    good = [n for n in numbers if len(n) == 6 and n[0] != "0"]
    if not (good or house or landmark or said_pincode or asked == "pincode"):
        numbers = []        # a 5-digit number alone could be anything
    new = Found(", ".join(house) or None, landmark, good[-1] if good else None, None if good or not numbers else numbers[-1])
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
    after, before = LANDMARK_AFTER.search(piece), LANDMARK_BEFORE.search(piece)
    if after:
        return after["name"].strip(" -:."), piece[:after.start()].strip(" -:.")
    if before and not PEOPLE.search(before["name"]):
        return before["name"], ""
    return None, piece


def _landmark_in(text):
    return any(_landmark(piece)[0] for piece in re.split(r"[,;\n]", text))


def _starts_with_number(piece):
    intro = re.match(r"(?:.*:\s*|(?:.*\baddress is|it is|it's|its)\s+)?", piece, re.I).end()
    return ONLY_A_NUMBER.match(piece, intro)
