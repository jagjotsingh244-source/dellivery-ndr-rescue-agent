"""Hide personal data: the AI never gets a phone number, a name or an address. All details here are made up."""
import re

import pytest

from app.understand.ask_ai import SAYS_YES, YES
from app.understand.hide_personal_data import hide
from tests.understand.test_read_address import RUN_TOGETHER

RIYA = {"customer": {"name": "Riya Kapoor", "phone": "+91 99999 99999"},
        "address": {"line1": "12, Rose Apartments, Lake Road", "city": "Mumbai", "pincode": "400013"}}


def test_a_message_with_everything_in_it():
    text = "I'm Riya, call me on 99999 99999, Flat 12, Rose Apartments, near City Mall, 400013. Come tomorrow evening."
    assert hide(text, RIYA) == "I'm [name], call me on [number], [address], near [address], [number]. Come tomorrow evening."


@pytest.mark.parametrize("phone", [
    "9999999999", "+91 99999 99999", "+91-99999-99999", "99999.99999", "(099) 9999 9999", "9 9 9 9 9 9 9 9 9 9", "99999\n99999",
    "99999\u200b99999", "९९९९९ ९९९९९", "௯௯௯௯௯௯௯௯௯௯", "９９９９９９９９９９", "999_999_9999", "0091 99999 99999", "022-2999 9999",
])
def test_a_phone_number_is_hidden_however_it_is_written(phone):
    assert hide(f"call {phone} please", RIYA) == "call [number] please"


@pytest.mark.parametrize("phone", [
    "nine eight seven six five", "nine eight double seven six", "nau aath saat chhe paanch", "नौ आठ सात छह पाँच",
    "ஒன்பது எட்டு ஏழு ஆறு ஐந்து", "ninety eight seventy six", "98 seven six 5",
])
def test_a_number_typed_in_words_is_hidden_and_the_day_stays(phone):
    assert hide(f"{phone}, come tomorrow evening", RIYA) == "[number], come tomorrow evening"


def test_when_only_part_of_a_number_is_given_it_is_hidden():
    assert hide("my number ends in 4321", RIYA) == "my number ends in [number]"


@pytest.mark.parametrize("text", [
    "I'm Riya", "riya here", "This is Riya Kapoor's brother", "RIYA KAPOOR",
])
def test_the_customers_own_name_is_hidden(text):
    assert "riya" not in hide(text, RIYA).lower() and "kapoor" not in hide(text, RIYA).lower()


@pytest.mark.parametrize("text", ["My name is Asha", "mera naam Asha hai", "मेरा नाम Asha है", "This is Asha", "I am Asha",
                                  "give it to Mrs Asha next door", "my brother Asha will take it"])
def test_a_name_we_did_not_know_is_hidden_when_they_introduce_themselves(text):
    assert "Asha" not in hide(text, RIYA)


@pytest.mark.parametrize("text", [
    "Sharma Niwas, MG Road", "leave it at rose apartments", "गांधी नगर में", "I moved out of Lake Road", "send it to Mumbai", "the temple on Lake St",
])
def test_an_address_our_reader_cannot_read_is_hidden_too(text):
    hidden = hide(text, RIYA).lower()
    assert not any(word in hidden for word in ("sharma", "mg", "rose", "गांधी", "lake", "mumbai"))


def test_an_email_or_upi_id_is_hidden():
    assert hide("send the link to asha.t@example.com or asha@upi", RIYA) == "send the link to [number] or [number]"


def test_when_we_hide_too_much_the_day_still_stays():
    assert hide("near City Mall please come tomorrow evening", RIYA) == "near [address] tomorrow evening"
    assert hide("शिव मंदिर के पास कल शाम", RIYA) == "[address] के पास कल शाम"


@pytest.mark.parametrize("text", [
    "come tomorrow at 5 pm", "24/12/2026 ko aana", "24-12 morning", "between 10-12", "at 10:30 or 5:30 pm", "2 din baad",
    "Yes, correct", "kal shaam ko aana", "कल शाम को आइए।", "நாளை மாலை வாருங்கள்.", "I never ordered this. Cancel it.",
    "I am travelling", "stop messaging me", "give me 20% discount", "This is the worst company",
])
def test_a_message_without_private_details_is_not_changed(text):
    assert hide(text, RIYA) == text


def test_we_cannot_forget_the_customers_details():
    with pytest.raises(TypeError):
        hide("Riya here")  # without them we would miss her name


def test_without_the_customers_details_only_safe_words_stay():
    assert hide("Riya here, 99999 99999, come tomorrow evening!", None) == "[hidden] tomorrow evening!"
    assert hide("yes", None) == "yes"


def test_an_empty_or_very_long_message_is_no_problem():
    assert hide("", RIYA) == ""
    for piece in ("near ", "1, ", "nine ", "- ", "a@", "9 "):
        hide(piece * 700, RIYA)


def test_bus_stop_stays_whole_so_the_ai_cannot_mistake_it_for_stop():
    """With only "Bus" covered, the AI saw "landmark [address] Stop" and read it as STOP."""
    assert hide("landmark Bus Stop", {"customer": {}, "address": {}}) == "landmark Bus Stop"
    assert hide("bus stop karo ye messages", {"customer": {}, "address": {}}) == "bus stop karo ye messages"


@pytest.mark.parametrize("question, text, safe", [
    ("landmark", "City Bank", "[address]"), ("landmark", "it is the Old Mill", "it is the old [address]"),
    ("house", "Green Villa, 2nd lane", "[address]"), ("right_address", "Lotus Hall, not City Bank", "[address], not [address]")])
def test_a_bare_answer_to_our_question_about_the_address_is_hidden(question, text, safe):
    assert hide(text, RIYA, question).lower() == safe
    assert "[address]" not in hide("Lotus Hall, not City Bank", RIYA, "slot")  # nobody asked, so it could be anything


def test_an_address_without_a_house_number_is_hidden_when_we_asked_for_an_address():
    assert hide("Lotus Villa, Baner, 411045", RIYA, "address") == "[address], [number]"
    assert hide("who won the match?", RIYA, "address") == "who won the match?"


@pytest.mark.parametrize("text", [
    "please don't message me again", "leave me alone", "mujhe message mat bhejo", "stop", "I don't want it, cancel the order",
    "मुझे मैसेज मत भेजो", "எனக்கு மெசேஜ் அனுப்பாதீர்கள்"])
def test_a_stop_in_other_words_stays_readable_even_then(text):
    """Covered words would look like an address, and we would write to somebody who told us not to."""
    assert hide(text, RIYA, "landmark") == text


@pytest.mark.parametrize("text", [
    "Aama, idhu dhaan correct address. Friday evening kandipa deliver pannunga.",
    "haan yahi sahi address hai, shukravar shaam ko bhejo",
    "हाँ, यही सही पता है। शुक्रवार शाम को भेजिए",
    "ஆமா, இதுதான் சரியான முகவரி. வெள்ளிக்கிழமை மாலை வாங்க",
    "nahi, address galat hai, shanivaar subah aana",
    "illa, address thappu. Friday evening vaanga",
    "aama romba sariya iruku, idhe address thaan, naalaiku morning kondu vaanga",
    "aama correct dhan, innaiku evening",
])
def test_a_yes_or_a_no_to_the_address_and_the_day_stay_readable(text):
    """The day got covered as if it were a street, so the AI had to guess it, and guessed a wrong one."""
    assert hide(text, RIYA, "confirm_address") == text


@pytest.mark.parametrize("text", ["Budhwar Peth", "12 Shukrawar Peth, Sharma Bhavan", "बुधवार पेठ"])
def test_an_area_named_after_a_day_is_still_an_address(text):
    assert not re.search("budh|shuk|peth|sharma|बुध|पेठ", hide(text, RIYA, "house").lower())


@pytest.mark.parametrize("text", ["aam", "aamaam", "amaam", "ஆமாம்"])
def test_every_tamil_yes_stays_readable_while_an_address_is_open(text):
    assert hide(text, RIYA, "confirm_address") == text


@pytest.mark.parametrize("text", sorted(YES | SAYS_YES) + ["yup", "हा", "ஆமாங்க", "சரிங்க", "nhi", "नही", "இல்ல", "illai", "ruko", "रुको"])
def test_every_yes_and_no_stays_readable_after_the_address(text):
    """A call in Hindi on 24 December: the browser wrote "हां", we hid it as a part of the address, and the yes was lost."""
    assert hide(text, RIYA, "confirm_address") == text


@pytest.mark.parametrize("text", RUN_TOGETHER)
def test_an_address_that_runs_together_is_hidden_too(text):
    covered = hide(text, {"customer": {}, "address": {}}, "address").lower()
    assert not any(word in covered for word in ("example", "gandhi", "city", "bank", "shiv", "560034", "गांधी", "शिव", "காந்தி", "சிட்டி"))
