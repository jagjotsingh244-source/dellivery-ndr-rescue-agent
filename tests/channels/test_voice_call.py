"""Voice call: a call inside the browser that uses the same chat. A new address is covered and read back, and it never rings after a STOP."""
import json
import re
from datetime import timedelta

import pytest

from app.channels import voice_call
from app.conversation import hand_over, one_reminder, stages
from app.decide import pincode_first
from app.foundation.handover_shapes import Facts
from tests.conversation.read_back import HOME


@pytest.fixture
def ai(monkeypatch):
    def says(*wants, **time):
        monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=wants, **time), "test"))
    return says


def test_it_starts_with_the_question_that_is_open(customer):
    riya = customer()
    call = voice_call.talk(riya.id)
    assert "Shall we come tomorrow, Thursday morning?" in call["say"] and call["listen"] and call["voice"] == "en-IN"


def test_a_wish_is_repeated_and_only_a_yes_books_it(customer, ai):
    riya = customer()
    ai("new_slot", slot="evening")
    call = voice_call.talk(riya.id, "evening please")
    assert "Shall we come tomorrow, Thursday evening?" in call["say"] and call["listen"] and riya.booked == []
    ai("yes")
    call = voice_call.talk(riya.id, "yes")
    assert "booked for tomorrow, Thursday evening" in call["say"] and not call["listen"]  # done, so it hangs up
    assert riya.booked == [(24, "evening")]


def test_what_was_said_on_the_call_is_in_the_chat(customer, ai):
    riya = customer()
    ai("yes")
    voice_call.talk(riya.id, "yes")
    assert riya.saved("customer") == ["yes"]


def test_a_new_address_by_voice_one_part_at_a_time(customer, ai):
    riya = customer("ADDRESS_ISSUE")
    call = voice_call.talk(riya.id)
    assert "please say the house number" in call["say"] and call["listen"]
    ai("yes")
    assert "Please say your house number and street." in voice_call.talk(riya.id, "yes it is wrong")["say"]
    ai("new_address")
    assert "landmark" in voice_call.talk(riya.id, "twelve b test towers model road")["say"]
    assert "Please say your 6-digit pincode." in voice_call.talk(riya.id, "it's near city bank")["say"]
    call = voice_call.talk(riya.id, "five six double zero three four")
    assert "Is this your new address: 12 b test towers model road, city bank, Bengaluru 560034? Say yes" in call["say"]
    assert "on_screen" in call and "city bank" not in call["on_screen"] and riya.did == []  # nothing is saved before the yes
    ai("yes")
    call = voice_call.talk(riya.id, "yes")
    assert riya.did == ["ADDRESS_UPDATED"] and "Shall we come" in call["say"] and call["listen"] and "on_screen" not in call


def test_what_they_say_of_an_address_is_covered_in_our_file_and_for_the_ai(customer, monkeypatch):
    riya, seen = customer("ADDRESS_ISSUE"), []
    monkeypatch.setattr(stages.understand, "read", lambda case, safe, asked: (seen.append(safe) or Facts(wants=("new_address",)), "test"))
    call = voice_call.talk(riya.id, "flat twelve test towers model road near city bank pincode five six zero zero three four")
    assert "flat 12 test towers model road, city bank, Bengaluru 560034" in call["say"]
    kept = " ".join(seen + riya.saved("customer") + riya.saved())
    assert not any(part in kept for part in ("towers", "city bank", "560034", "zero", "twelve"))


def test_after_a_restart_the_covered_address_is_not_read_out(customer, ai):
    riya = customer()
    ai("new_address")
    voice_call.talk(riya.id, HOME)
    pincode_first.forget(riya.id)
    call = voice_call.talk(riya.id)
    assert "in the chat" in call["say"] and not call["listen"]


@pytest.mark.parametrize("question, heard, typed", [
    ("pincode", "five six double zero three four", "560034"), ("pincode", "5 6 0 0 3 4", "560034"), ("pincode", "56 00 34", "560034"),
    ("pincode", "fifty six double zero thirty four", "560034"), ("pincode", "it is 560 034", "it is 560034"), ("pincode", "one two three four five", "12345"),
    ("pincode", "पांच छह शून्य शून्य तीन चार", "560034"), ("pincode", "paanch chhe zero zero teen char", "560034"),
    ("pincode", "ஐந்து ஆறு பூஜ்யம் பூஜ்யம் மூன்று நான்கு", "560034"),
    ("house", "twelve b test towers", "12 b test towers"), ("house", "flat number forty five rose villa", "flat number 45 rose villa"),
    ("house", "मकान नंबर 45 गांधी रोड सिटी बैंक के पास", "मकान नंबर 45 गांधी रोड, सिटी बैंक के पास"),
    ("address", "house 45 gandhi road city bank ke paas pincode 560034", "house 45 gandhi road, city bank ke paas, pincode 560034"),
    ("address", "house number is 45 rose villa and the landmark is city bank and pincode is 560 034",
     "house 45 rose villa, landmark is city bank, pincode is 560034"),
    ("address", "city bank is the landmark", "city bank is the landmark"),
    ("slot", "do din baad aana", "do din baad aana"), ("slot", "one more thing come at five", "one more thing come at five"),
    ("slot", "I told you two three times", "I told you two three times"), ("slot", "double check please", "double check please"), ("slot", "stop", "stop")])
def test_spoken_numbers_and_parts_as_somebody_would_type_them(question, heard, typed):
    assert voice_call.as_typed(heard, question) == typed


@pytest.mark.parametrize("language, words", [("hinglish", "bhejein|likhein"), ("hi", "भेजें|लिखें"), ("ta", "அனுப்புங்கள்"), ("en", "send the|Reply")])
def test_nobody_is_asked_to_write_on_a_call(customer, language, words):
    for number, reason in enumerate(("ADDRESS_ISSUE", "CUSTOMER_NOT_REACHABLE")):
        assert not re.search(words, voice_call.talk(customer(reason, awb=f"DLV{number}", language=language).id)["say"])


def test_a_payment_link_is_not_read_out(customer, ai):
    arjun = customer("COD_NOT_READY")
    ai("yes")
    call = voice_call.talk(arjun.id, "yes")
    assert "http" not in call["say"] and "Shall we come" in call["say"] and "http" in arjun.saved()[-1]


def test_a_spoken_stop_ends_the_call_without_another_word(customer):
    riya = customer()
    assert voice_call.talk(riya.id, "stop") == {"say": "", "listen": False, "voice": "en-IN"}
    assert riya.shipment["opted_out"]


def test_when_the_ai_is_down_or_a_person_has_the_chat_it_goes_on_in_the_chat(customer):
    riya = customer()
    riya._patch.setattr(stages.understand, "read", lambda *_: (None, "down"))
    assert not voice_call.talk(riya.id, "hmm")["listen"]
    ritu = customer(awb="DLV8")
    hand_over.take(ritu.id, "Ritu")
    call = voice_call.talk(ritu.id)
    assert "in the chat" in call["say"] and not call["listen"]


@pytest.mark.parametrize("language, voice", [("hi", "hi-IN"), ("ta", "ta-IN"), ("hinglish", "hi-IN")])
def test_it_speaks_the_customers_language(customer, language, voice):
    assert voice_call.talk(customer(language=language).id)["voice"] == voice


def test_the_pages(site):
    link = site("/test-chat", {})[2]
    status, page, _ = site(link + "/call")
    assert status == 200 and "SpeechRecognition" in page
    assert all('id="back"' in one and "/?chat=" in one for one in (page, site(link)[1]))  # a judge can get back to the website
    assert json.loads(site(link + "/call", {})[1])["listen"] is True
    assert json.loads(site(link + "/call", {"text": "yes"})[1])["listen"] is False
    assert json.loads(site(link + "/ring")[1]) == {"ring": False}
    assert [site("/c/nobody" + path)[0] for path in ("/call", "/ring")] == [404, 404] and site("/c/nobody/call", {})[0] == 404
