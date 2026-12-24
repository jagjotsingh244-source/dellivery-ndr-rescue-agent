"""Voice call: a call inside the browser that uses the same chat. It never talks about an address, and never rings after a STOP."""
import json
from datetime import timedelta

import pytest

from app.channels import voice_call
from app.conversation import hand_over, one_reminder, stages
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


def test_an_address_question_moves_to_the_chat(customer, ai):
    riya = customer("ADDRESS_ISSUE")
    call = voice_call.talk(riya.id)
    assert not call["listen"] and "in the chat" in call["say"]


def test_a_read_back_address_is_never_spoken(customer, ai):
    riya = customer()
    ai("new_address")
    call = voice_call.talk(riya.id, HOME)
    assert not call["listen"] and "in the chat" in call["say"] and "Test Towers" not in json.dumps(call)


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
