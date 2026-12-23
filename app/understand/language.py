"""Spot the language: which of our four languages did the customer just write in? We reply in that one.

Hindi and Tamil letters are easy to see. In English letters, we count everyday words of each language.
A short word that everyone uses, like "ok" or "yes", tells us nothing, so we stay in the language we had.
"""
import re

HINGLISH = frozenset("""aaj aana aao aap aapka aaya aayega ab abhi accha achha aur baar bahut baje batao bhai bhaiya bhej bhejo bhejna bhi
    chahiye dedo dena do dopahar galat gaya ghar haan haina hai hain hi ho hoon hu hun hua jao kab kaise kal kar karna karo karta
    karunga kaun ke ki kis ko koi kripya kya kyu kyun lao le lena lo liya lunga ka maine mat main mein mera mere meri mujhe nahi nahin nai
    nhi paas paise parso parson pe pehle phir phle raha rahe rahi sahi saath shaam sham subah tak tha thi theek thik toh tum tumhara wapas
    wala wapis yahan yeh ye woh wo""".split())
TAMIL = frozenset("""naalai naalaikku nalaiku nalaikku naalaiku innaiku innaikku indru kaalai kalai maalai malai madhiyam mathiyam vaanga
    vanga varanga vandhu enakku enaku ennaku venum vendum vendam venda vendaam illa illai irukku iruku iruken aama aamaa aam seri sari naan
    neenga ungal enga engal veedu veetla veetula thiruppi anuppunga anupunga kudunga podhum panna pannunga ippo appuram epdi eppadi eppo
    eppa yaaru yaru yen edhu idhu adhu romba konjam nandri anna akka thambi mudiyathu mudiyadhu sonnen sonna sollunga sonnenla
    thappu andha indha potu podunga kondu varanum vera adhukku aprm aprom dhaan thaan mattum marubadiyum thirumba enna yenna
    ungaluku engaluku theriyala vela venam panren pannanum kizhamai""".split())
ENGLISH = frozenset("""the is are was were am i my me you your it this that and but not no don't dont didn't didnt can't cant won't want need
    will would can could please come deliver delivery bring send give sorry tomorrow today evening morning afternoon day after before at on in
    for from of to with never ordered order cancel return wrong correct missing address when where what who why how have had get pay instead
    now later again back home there here""".split())
ENGLISH_TOO = {"do", "hi", "main"}  # "yes please do" is English, "bhej do" is not. So these need another Hindi word
SAYS_NOTHING = frozenset("i no to do at on in is am me order return cancel address delivery sorry".split())  # in every language


def spot(text, before):
    """`before` is the language of the chat so far."""
    text = re.sub(r"\[\w+\]", " ", text)  # our own covers, such as [address]
    hindi, tamil = len(re.findall(r"[\u0900-\u097F]", text)), len(re.findall(r"[\u0B80-\u0BFF]", text))
    if hindi or tamil:
        return "hi" if hindi >= tamil else "ta"
    words = re.findall(r"[a-z']+", text.lower().replace("’", "'"))
    found = {"hinglish": sum(w in HINGLISH for w in words), "ta": sum(w in TAMIL for w in words),
             "en": sum(w in ENGLISH for w in words)}
    if all(w in ENGLISH_TOO for w in words if w in HINGLISH):
        found["hinglish"] = 0
    best = max(found, key=lambda language: (found[language], language != "en"))  # Hinglish borrows many English words
    if not found[best] or (best == "en" and all(w in SAYS_NOTHING for w in words if w in ENGLISH)):
        return before
    return best
