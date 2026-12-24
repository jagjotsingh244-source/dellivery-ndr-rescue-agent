"""Voice call: a call inside the browser, for a customer who ignored the reminder.

The browser speaks and listens. What it heard goes through the same chat as a typed message, so a misheard time is
repeated in the next question, and only a yes books it. A new address works the same way: we take the words, cover the
address before the AI sees them, read it back, and save it only after a yes. The browser's maker may get the sound, so
the page says that, and typing in the chat is always possible.
"""
import re
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.channels import one_at_a_time
from app.channels.web_chat import Message
from app.conversation import hand_over
from app.conversation.one_reminder import DAY_ENDS, DAY_STARTS, SILENT
from app.conversation.read_back import COVER, find, for_customer, question_of
from app.decide import pincode_first
from app.decide.replies import say
from app.foundation import india_clock
from app.timeline import opt_out_list
from app.timeline.one_file import open_file

PAGE = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
RING_AFTER = timedelta(minutes=30)  # after the reminder. The desk gets the case after an hour, so the call comes before it
ABOUT_ADDRESS = pincode_first.FIXING | {"address"}
VOICES = {"en": "en-IN", "hinglish": "hi-IN", "hi": "hi-IN", "ta": "ta-IN"}
# The same sentences as in the chat, but nobody has to send or write anything on a call.
SPOKEN = {"en": {"lease send": "lease say", "Send STOP": "Say STOP", "Reply yes": "Say yes", "write to us": "tell us"},
          "hinglish": {"bhejein.": "bataiye.", "haan likhein": "haan boliye", "likh dein": "bata dein"},
          "hi": {"भेजें।": "बताइए।", "हाँ लिखें": "हाँ बोलिए", "लिख दें": "बता दें"}, "ta": {"ை அனுப்புங்கள்": "ைச் சொல்லுங்கள்", "அனுப்புங்கள்": "சொல்லுங்கள்"}}
# How people say numbers. "do" is also just English "do", so a number word counts only in a pincode or a house number.
NUMBERS = {word: str(n) for n, words in enumerate((
    "zero oh shunya शून्य ज़ीरो जीरो பூஜ்யம் பூஜ்ஜியம்", "one ek एक ஒன்று ஒன்னு", "two do दो இரண்டு ரெண்டு", "three teen तीन மூன்று மூணு",
    "four char chaar चार நான்கு நாலு", "five paanch panch पाँच पांच ஐந்து அஞ்சு", "six chhe che cheh छह छः छे ஆறு", "seven saat सात ஏழு",
    "eight aath आठ எட்டு", "nine nau नौ ஒன்பது", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
    "eighteen", "nineteen")) for word in words.split()}
TENS = {word: str(n) for n, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
TIMES = {"double": 2, "डबल": 2, "டபுள்": 2, "triple": 3, "ट्रिपल": 3, "ட்ரிபிள்": 3}
A_NUMBER = rf"(?:(?:{'|'.join([*NUMBERS, *TENS, *TIMES])}|\d+)(?=[\s,.]|$))"
IN_A_ROW = re.compile(rf"(?<!\S){A_NUMBER}(?:[ ,.-]+{A_NUMBER})*", re.I)
A_HOUSE = re.compile(r"(?:flat|house|number|no|door|plot|room|shop|floor|block|tower|makan|ghar|मकान|फ्लैट|नंबर|घर|வீடு|எண்)[ .]+(?:is )?$", re.I)
# Nobody says a comma. We need one where the next part of an address begins.
NEXT_PART = re.compile(r",?\s+(?:(?:and|aur|और)\s+)?(?:(?:(?:the|my)\s+)?(?=(?:landmark|लैंडमार्क|லேண்ட் ?மார்க்)\s+(?!(?:hai|है)$)\S|pin ?code|पिन ?कोड|பின் ?கோடு)"
                       r"|(?=(?:near|opposite|behind|next to|in front of)\s))", re.I)
NUMBER_IS = re.compile(r"(?:\b(?:the|my) )?\b(house|flat) number (?:is|hai) (?=\d)", re.I)
ROAD_THEN_PLACE = re.compile(r"(\b(?:road|street|nagar|colony|sector|gali|marg|lane|layout)|रोड|नगर|गली|मार्ग|कॉलोनी|ரோடு|சாலை|தெரு|நகர்)\s+"
                             r"(?=(?:\S+ ){1,4}?(?:ke (?:paas|pas|saamne|samne|peeche)|के (?:पास|सामने|पीछे)|அருகில்|எதிரில்|பின்னால்))", re.I)
ADDRESS = re.compile(r"address|\bpata\b|pin ?code|पता|एड्रेस|पिन ?कोड|முகவரி|அட்ரஸ்|பின் ?கோடு", re.I)
LINK = re.compile(r"[^.!?।]*https?://\S+")
router = APIRouter()


class Heard(BaseModel):
    text: Message.model_fields["text"].annotation | None = None  # nothing yet: the call has just started


@router.get("/c/{case_id}/call", response_class=HTMLResponse)
def page(case_id: str):
    _check(case_id)
    return PAGE


@router.get("/c/{case_id}/ring")
def ring(case_id: str):
    _check(case_id)
    return {"ring": rings(case_id)}


@router.post("/c/{case_id}/call")
def call(case_id: str, heard: Heard):
    _check(case_id)
    return talk(case_id, heard.text)


def rings(case_id):
    """Only after a reminder that got no reply, by day, and never after a STOP or while a person has the chat."""
    now = india_clock.now()
    with open_file() as db:
        silent = db.execute(SILENT + " AND cases.id = ?", [case_id]).fetchone()
        case = find(db, case_id)
        answered = db.execute("SELECT 1 FROM messages WHERE case_id = ? AND who = 'customer' AND at >= ?",
                              [case_id, (case["reminded_at"] or "")[:19]]).fetchone()
        return bool(silent and case["reminded_at"] and not answered and case["stage"] != "returned"
                    and now - datetime.fromisoformat(case["reminded_at"]) >= RING_AFTER
                    and DAY_STARTS <= now.hour < DAY_ENDS
                    and not opt_out_list.stopped(db, case_id))


def talk(case_id, heard=None):
    """What to say now, and whether to listen for an answer. Not listening means the call ends."""
    if heard:
        with open_file() as db:
            heard = as_typed(heard.strip(), question_of(find(db, case_id)))
    replies = one_at_a_time.reply(case_id, heard) if heard else None
    with open_file() as db:
        case = find(db, case_id)
        voice = VOICES[case["language"]]
        if opt_out_list.stopped(db, case_id):
            return {"say": "", "listen": False, "voice": voice}
        if replies is None:
            last = db.execute("SELECT text FROM messages WHERE case_id = ? AND who = 'agent' ORDER BY id DESC LIMIT 1", [case_id]).fetchone()
            replies = [for_customer(case_id, last["text"])] if last else []
        words = " ".join(replies)
        if not words or COVER in words or hand_over.a_person_has(db, case_id):  # covered: a restart lost the new address
            return {"say": say("call_in_chat", case["language"]), "listen": False, "voice": voice}
        words = LINK.sub(" " + say("call_link", case["language"]), words).strip()
        for typed, spoken in SPOKEN[case["language"]].items():
            words = words.replace(typed, spoken)
        turn = {"say": words, "listen": case["stage"] in ("asked", "offered", "upset"), "voice": voice}
        if question_of(case) == "confirm_address":  # for a phone that can only speak with its maker's help
            turn["on_screen"] = say("call_on_screen", case["language"])
        return turn


def as_typed(heard, question=None):
    """What we heard, the way they would have typed it: "flat twelve" is "flat 12", and the parts of an address get commas."""
    def number(m):
        digits, before = _digits(m[0]), heard[:m.start()]
        a_pincode = " " in m[0] and (len(digits) == 6 or len(digits) == len(m[0].split()) > 3)
        a_house = len(digits) < 5 and (A_HOUSE.search(before) or (question == "house" and not before))
        return digits if a_pincode or a_house else m[0]
    text = IN_A_ROW.sub(number, heard)
    if question in ABOUT_ADDRESS or ADDRESS.search(text):
        text = ROAD_THEN_PLACE.sub(r"\1, ", NEXT_PART.sub(", ", NUMBER_IS.sub(r"\1 ", text)))
    return text


def _digits(said):
    """"fifty six double zero thirty four" is 560034."""
    digits, times, tens = "", 1, False
    for word in re.findall(r"[^\s,.-]+", said.lower()):
        if word in TIMES:
            times = TIMES[word]
            continue
        one = TENS[word] + "0" if word in TENS else NUMBERS.get(word, word)
        if tens and one in "123456789":  # the "six" in "fifty six" takes the place of the 0 in 50
            digits = digits[:-1]
        digits, times, tens = digits + one * times, 1, word in TENS
    return digits


def _check(case_id):
    with open_file() as db:
        if db.execute("SELECT 1 FROM cases WHERE id = ?", [case_id]).fetchone() is None:
            raise HTTPException(404, "This chat link is not valid.")
