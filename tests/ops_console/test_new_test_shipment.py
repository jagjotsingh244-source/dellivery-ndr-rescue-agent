"""New test shipment: the judge picks a language and a reason, and gets a fresh chat. If the TMS is down, the page waits and tries again."""
import json
from typing import get_args

import pytest

from app.foundation.handover_shapes import Language, Reason


def first_message(site, link):
    return json.loads(site(link + "/messages")[1])[0]["text"]


@pytest.mark.parametrize("language, words", [("en", "Is something missing or wrong"), ("hinglish", "Kya aapke address mein"),
                                             ("hi", "क्या आपके पते में"), ("ta", "உங்கள் முகவரியில்")])
def test_the_chat_opens_in_the_chosen_language_about_the_chosen_problem(site, language, words):
    status, _, link = site("/test-chat", {"language": language, "reason": "ADDRESS_ISSUE"})
    assert status == 200 and link.startswith("/c/") and words in first_message(site, link)


@pytest.mark.parametrize("reason, words", [("COD_NOT_READY", "pay online"), ("CUSTOMER_REFUSED", "still want the parcel"),
                                           ("CUSTOMER_NOT_REACHABLE", "Shall we come")])
def test_each_reason_starts_its_own_conversation(site, reason, words):
    assert words in first_message(site, site("/test-chat", {"language": "en", "reason": reason})[2])


def test_the_page_offers_every_language_and_every_reason(site):
    page = site("/")[1]
    form = page[page.index('id="try"'):page.index("</form>")]
    assert all(f'value="{choice}"' in form for choice in get_args(Language) + get_args(Reason))


def test_when_the_tms_is_down_it_says_so_and_the_next_try_works(site, pretend_tms):
    pretend_tms.down = True
    status, answer, _ = site("/test-chat", {"language": "ta", "reason": "ADDRESS_ISSUE"})
    assert status == 503 and "TMS is down" in answer
    assert json.loads(site("/desk/cases")[1])["total"] == 0  # no half-made case
    pretend_tms.down = False
    assert site("/test-chat", {"language": "ta", "reason": "ADDRESS_ISSUE"})[0] == 200


def test_a_lost_answer_does_not_make_two_parcels(site, pretend_tms):
    before = len(pretend_tms.failures)
    pretend_tms.lost = 1
    assert site("/test-chat", {})[0] == 200
    assert json.loads(site("/desk/cases")[1])["total"] == 1 and len(pretend_tms.failures) <= before + 2


def test_a_real_no_is_not_called_down_because_waiting_would_not_help(site, monkeypatch):
    from app.ops_console import new_test_shipment
    from app.tms_client.right_key import TmsSaidNo

    def no(*_, **__):
        raise TmsSaidNo(401, {"error": {"code": "UNAUTHORIZED"}})
    monkeypatch.setattr(new_test_shipment, "call", no)
    status, answer, _ = site("/test-chat", {})
    assert status == 502 and "down" not in answer


@pytest.mark.parametrize("choice", [{"language": "fr"}, {"reason": "BORED"}])
def test_a_choice_that_is_not_on_the_list_is_refused(site, choice):
    assert site("/test-chat", choice)[0] == 422


def test_the_front_page_finds_the_steps_of_the_chat_it_started_and_of_no_real_chat(site, customer):
    link = site("/test-chat", {})[2]
    status, answer, _ = site("/test-chat/" + link.split("/")[2])
    assert status == 200 and site(f"/desk/{json.loads(answer)['number']}/chat")[0] == 200
    assert site("/test-chat/nothing")[0] == site(f"/test-chat/{customer(awb='REAL').id}")[0] == 404


def test_the_front_page_shows_the_addresses_for_a_test_script(site):
    page = site("/")[1]
    assert "/api/eval/conversations" in page and "tms_api_key" in page
