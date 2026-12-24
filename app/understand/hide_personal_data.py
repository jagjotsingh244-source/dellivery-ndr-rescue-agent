"""Hide personal data: a black marker that covers phone numbers, names and addresses before the AI sees a message.

It covers what the TMS told us about this customer, and anything that looks like a number, a name or an address.
If it isn't sure, it hides. Hiding too much can be fixed by asking again, a leak can't be taken back.
Words like "tomorrow" and "evening" always stay, because the AI needs them. So does "bus": with only that covered,
"landmark Bus Stop" would look like STOP.
"""
import re

from app.understand.read_address import PINCODE, plain, read

STAYS = frozenset("""today tomorrow day after morning afternoon noon evening tonight night monday tuesday wednesday thursday friday
    saturday sunday aaj kal parso parson subah dopahar shaam sham raat not no nahi yes haan cancel return stop bus pay online
    आज कल परसों सुबह दोपहर शाम रात नहीं नही हाँ हां இன்று நாளை மறுநாள் காலை மதியம் மாலை இரவு இல்லை ஆம்""".split())
ADDRESS_WORDS = frozenset("""road rd street st apts nagar colony apartment apartments society sector gali marg chowk peth lane tower towers
    residency vihar enclave layout niwas bhavan bhawan रोड गली पेठ नगर कॉलोनी सेक्टर मार्ग चौक சாலை தெரு நகர் காலனி""".split())
# When we have just asked for a house or a landmark, or whether the address is right, any other word could be a part of the answer. These never are. So
# "City Bank" gets covered, but the AI can still read "please don't message me".
EVERYDAY = STAYS | set("""a an the i me my we us you your he she it they this that is are was am be do does did don dont didn didnt isn t s
    can could will won would should please pls want need have has give send sent come came call message messages msg sms yeah yep sure fine good great perfect done confirm confirmed exactly all it's its text contact
    yess yup haa han हा nhi illai இல்ல ஆமாங்க சரிங்க ruko रुको
    write tell ask say said leave alone enough disturb bother spam unsubscribe remove block quit end never any more anymore again
    why what when where who how which wrong right correct same change new old address landmark house pincode parcel order ordered
    delivery deliver package money cash refund discount offer sorry thanks thank ok okay hi hello sir madam and or but if so then to
    of in on at for from with already still just only now later time idiot idiots stupid useless service bad angry
    mujhe mera meri mere hum humein aap tum ye yeh wo woh hai hain ho hoon tha thi mat na karo kar karna karen kijiye bhejo bhejna
    bhej do dena lo lena chahiye nahin band bandh pareshan aana aao aa jao kya kyu kyun kaun kab kahan kaise ka ki ke ko se mein par
    bhi aur ya phir ab abhi bas bahut galat sahi theek thik ha haanji ji bilkul pata ghar paisa paise wapas mangwaya
    मुझे मेरा मेरी मेरे हम आप तुम यह ये वो वह है हैं हो हूँ था थी मत ना न करो कर करना करें कीजिए भेजो भेजना भेजें भेज दो देना दे
    चाहिए बंद परेशान मैसेज संदेश क्या क्यों कौन कब कहाँ कैसे का की के को से में पर भी और या अब अभी बस बहुत गलत सही ठीक जी बिल्कुल पता घर पार्सल
    ऑर्डर पैसा पैसे वापस स्टॉप रोको
    எனக்கு என் நான் நீங்கள் இது அது வேண்டாம் வேண்டும் அனுப்பாதீர்கள் அனுப்பாதே அனுப்புங்கள் மெசேஜ் செய்தி நிறுத்து நிறுத்துங்கள்
    ஏன் என்ன எப்போது எங்கே யார் எப்படி தவறு சரி சரிதான் ஆமாம் sari aama aam aamaam amaam முகவரி பார்சல் ஆர்டர் பணம் மீண்டும் இனி போதும் தொந்தரவு
    somvar somwar somvaar mangalvar mangalwar mangalvaar budhvar budhwar budhvaar guruvar guruwar guruvaar shukravar shukrawar shukravaar
    shanivar shaniwar shanivaar ravivar raviwar ravivaar itvar itwar itvaar yahi yehi pakka aaiye aaiyega bhejiye
    सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार इतवार यही भेजिए भेजिये आइए आइये आना आओ
    idhu ithu idhe idhuthaan idhudhaan dhaan thaan dhan thappu romba sariya iruku irukku kondu
    naalai naalaikku naalaiku nalaikku nalaiku innaikku innaiku kaalai kaalaila maalai maalaila madhiyam saayangalam vaanga
    anuppunga pannunga kandipa kandippa venum vendam illa aamaa thingatkizhamai sevvaikizhamai budhankizhamai viyazhakizhamai
    vellikizhamai sanikizhamai
    இதுதான் தான் சரியான ஆமா வாங்க வாருங்கள் அனுப்புங்க தப்பு தவறான சாயங்காலம் காலையில் மாலையில் திங்கட்கிழமை செவ்வாய்க்கிழமை புதன்கிழமை
    வியாழக்கிழமை வெள்ளிக்கிழமை சனிக்கிழமை ஞாயிற்றுக்கிழமை""".split())
BARE_ANSWERS = {"house", "landmark", "right_address", "confirm_address"}  # after these questions
WITH_A_PINCODE = {"address", "pincode", "pincode_or_return"}  # after these, only when there is also a pincode in it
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


def hide(text, failed, question=None):
    """The message with private parts covered. `failed` is the failed delivery from the TMS. If it's None, we can't
    check for the customer's own name and address, so only the words that always stay are left. `question` is the one
    that is open."""
    text = plain(text)
    if failed is None:
        return _one_cover(WORD.sub(lambda m: m[0] if m[0].lower() in STAYS else "[hidden]", text))
    names, address = _names(text, failed), _address(text, failed)
    if question in BARE_ANSWERS or (question in WITH_A_PINCODE and PINCODE.search(plain(text))):
        address.update(word for word in _words(text) if word not in EVERYDAY)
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
    words = set(_words(found.house) + _words(found.landmark) + _words(found.mixed))
    for piece in re.split(r"[,;\n।.!?]", text):
        if not ADDRESS_WORDS.isdisjoint(_words(piece)):
            words.update(_words(piece))
    words.update(w for part in (failed.get("address") or {}).values() for w in _words(part) if len(w) > 2 and w not in TOO_COMMON)
    return words


def _words(text):
    return [w.lower() for w in WORD.findall(plain(str(text or "")))]
