"""Hide personal data: a black marker that covers phone numbers, names and addresses before the AI sees a message.

It covers what the TMS told us about this customer, and anything that looks like a number, a name or an address.
If it isn't sure, it hides. Hiding too much can be fixed by asking again, a leak can't be taken back.
Words like "tomorrow" and "evening" always stay, because the AI needs them. So does "bus": with only that covered,
"landmark Bus Stop" would look like STOP.
"""
import re

from app.understand.read_address import plain, read

STAYS = frozenset("""today tomorrow day after morning afternoon noon evening tonight night monday tuesday wednesday thursday friday
    saturday sunday aaj kal parso parson subah dopahar shaam sham raat not no nahi yes haan cancel return stop bus pay online
    आज कल परसों सुबह दोपहर शाम रात नहीं हाँ இன்று நாளை மறுநாள் காலை மதியம் மாலை இரவு இல்லை ஆம்""".split())
ADDRESS_WORDS = frozenset("""road rd street st apts nagar colony apartment apartments society sector gali marg chowk lane tower towers
    residency vihar enclave layout niwas bhavan bhawan रोड गली नगर कॉलोनी सेक्टर मार्ग चौक சாலை தெரு நகர் காலனி""".split())
TOO_COMMON = ADDRESS_WORDS | set("main flat house door near the and old new first cross phase block floor plot shop room".split())
DIGIT_WORDS = """zero oh one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen
    eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety double triple
    shunya ek do teen char chaar paanch panch chhe che cheh saat aath nau शून्य एक दो तीन चार पाँच पांच छह छः छे सात आठ नौ
    பூஜ்யம் பூஜ்ஜியம் ஒன்று இரண்டு மூன்று நான்கு ஐந்து ஆறு ஏழு எட்டு ஒன்பது""".split()

LETTER = r"[\w\u0900-\u0963\u0966-\u097F\u0B80-\u0BFF]"  # \w alone cuts Hindi and Tamil words in the middle
WORD = re.compile(LETTER + "+")
EMAIL_OR_UPI = re.compile(r"[\w.+-]+@[\w.-]*\w")
DIGITS = re.compile(r"(?:\+ ?|\((?=\d))?\d(?:[\W_]{0,3}\d)*")
DATE_OR_TIME = re.compile(r"(?:[0-3]?\d([/.-])[01]?\d(?:\1(?:20)?\d\d)?|[0-2]?\d[:.][0-5]\d)")
A_DIGIT = f"(?:{'|'.join(sorted(DIGIT_WORDS, key=len, reverse=True))}|\\d+)"
NUMBER_IN_WORDS = re.compile(rf"(?<!{LETTER}){A_DIGIT}(?:[\W_]{{1,3}}{A_DIGIT}){{3,}}(?!{LETTER})", re.I)
SAYS_A_NAME = re.compile(rf"(?:\bname is|\bnaam|नाम|பெயர்)\s+({LETTER}+)|\b(?:I'm|I’m|I am|This is|this is"
                         r"|M(?:r|rs|s)\.?|brother|sister|husband|wife|neighbou?r)\s+([A-Z][a-z]+)")


def hide(text, failed):
    """The message with private parts covered. `failed` is the failed delivery from the TMS. If it's None, we can't
    check for the customer's own name and address, so only the words that always stay are left."""
    text = plain(text)
    if failed is None:
        return _one_cover(WORD.sub(lambda m: m[0] if m[0].lower() in STAYS else "[hidden]", text))
    names, address = _names(text, failed), _address(text, failed)
    text = EMAIL_OR_UPI.sub("[number]", text)
    text = NUMBER_IN_WORDS.sub(lambda m: "[number]" if re.search(r"[^\W\d]", m[0]) else m[0], text)
    text = DIGITS.sub(_cover_digits, text)

    def cover(m):
        word = m[0].lower()
        if word in STAYS or text[m.start() - 1:m.end() + 1] == "[number]":
            return m[0]
        return "[name]" if word in names else "[address]" if word in address else m[0]
    return _one_cover(WORD.sub(cover, text))


def _one_cover(text):
    """One cover for a whole address, not one for each word."""
    return re.sub(r"\[(name|address|hidden)\](?:[^\w\[]*\[\1\])+", r"[\1]", text)


def _cover_digits(m):
    digits = re.sub(r"\D", "", m[0])
    a_year = len(digits) == 4 and digits.startswith("20")
    long = len(digits) > 4 or re.search(r"\d{4}", m[0])
    return "[number]" if long and not a_year and not DATE_OR_TIME.fullmatch(m[0]) else m[0]


def _names(text, failed):
    ours = WORD.findall(plain((failed.get("customer") or {}).get("name") or ""))
    theirs = [m[1] or m[2] for m in SAYS_A_NAME.finditer(text)]
    return {name.lower() for name in ours + theirs if len(name) > 1}


def _address(text, failed):
    """Every word that belongs to an address, as far as we can tell."""
    found = read(text)
    words = set(_words(found.house) + _words(found.landmark))
    for piece in re.split(r"[,;\n।.!?]", text):
        if not ADDRESS_WORDS.isdisjoint(_words(piece)):
            words.update(_words(piece))
    words.update(w for part in (failed.get("address") or {}).values() for w in _words(part) if len(w) > 2 and w not in TOO_COMMON)
    return words


def _words(text):
    return [w.lower() for w in WORD.findall(plain(str(text or "")))]
