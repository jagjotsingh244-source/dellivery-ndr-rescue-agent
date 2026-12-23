"""Web chat page: each case has its own private link, and everything is kept on our server."""
import json

import pytest


@pytest.fixture
def chat(site):
    status, page, link = site("/test-chat", {})
    assert status == 200 and link.startswith("/c/")
    return link


def messages(site, link):
    return [(m["who"], m["text"]) for m in json.loads(site(link + "/messages")[1])]


def test_yes_in_the_chat_books_a_slot(site, chat, pretend_tms):
    assert "Shall we come" in messages(site, chat)[0][1]
    assert pretend_tms.bookings == []
    status, answer, _ = site(chat + "/messages", {"text": "yes"})
    assert status == 200 and "booked" in json.loads(answer)["messages"][0]["text"]
    assert len(pretend_tms.bookings) == 1


def test_after_losing_signal_the_whole_chat_is_still_there(site, chat):
    site(chat + "/messages", {"text": "yes"})
    assert [who for who, _ in messages(site, chat)] == ["agent", "customer", "agent"]


def test_tapping_send_twice_books_once(site, chat, pretend_tms):
    site(chat + "/messages", {"text": "yes"})
    site(chat + "/messages", {"text": "yes"})
    assert len(pretend_tms.bookings) == 1


def test_when_the_tms_is_down_it_never_says_booked_and_yes_still_works_later(site, chat, pretend_tms):
    pretend_tms.down = True
    status, answer, _ = site(chat + "/messages", {"text": "yes"})
    assert status == 200 and "couldn't confirm" in answer and "booked" not in answer and "key" not in answer
    assert "The TMS did not answer" in site("/desk/cases")[1]
    pretend_tms.down = False
    assert site(chat + "/messages", {"text": "yes"})[0] == 200
    assert len(pretend_tms.bookings) == 1
    assert "The TMS did not answer" not in site("/desk/cases")[1]


@pytest.mark.parametrize("path", ["/c/nobody", "/c/nobody/messages"])
def test_a_wrong_link_shows_nothing(site, path):
    assert site(path)[0] == 404


@pytest.mark.parametrize("text", ["", "   ", "x" * 1001])
def test_empty_and_huge_messages_are_refused(site, chat, text):
    assert site(chat + "/messages", {"text": text})[0] == 422


def test_the_private_links_are_not_on_the_public_page(site, chat):
    page = site("/")[1] + site("/desk/cases")[1]
    assert "DLVF" in page and chat.split("/")[2] not in page


def test_their_new_address_is_shown_on_their_own_page_until_it_is_saved(site, pretend_tms, monkeypatch):
    from app.conversation import stages
    from app.foundation.handover_shapes import Facts
    chat = site("/test-chat", {})[2]

    def say(text, want):
        monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=(want,)), "test"))
        site(chat + "/messages", {"text": text})
        return messages(site, chat)[-1][1]
    asked = say("Flat 12, Test Towers, near City Bank, 400013", "new_address")
    assert "Flat 12, Test Towers, City Bank, Mumbai 400013" in asked
    assert "address is saved" in say("yes", "yes")
    assert not any("Test Towers" in text for _, text in messages(site, chat))  # our records never had it
