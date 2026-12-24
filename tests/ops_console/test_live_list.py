"""Live list: who needs a person comes first, and of those the one who has waited longest."""
import json

import pytest

from app.conversation import hand_over
from app.ops_console import live_list
from app.timeline.one_file import open_file


def rows(**filters):
    with open_file() as db:
        return live_list.cases(db, **filters)["cases"]


def order(**filters):
    return [row["awb"] for row in rows(**filters)]


def test_ravi_comes_before_asha_although_she_has_been_here_for_two_days(customer, clock, tms):
    asha = customer(awb="ASHA")
    clock.later(days=2)
    ravi = customer(awb="RAVI")
    tms.down = True
    ravi.say("yes", "yes")
    tms.down = False
    clock.later(minutes=20)
    asha.say("when do you come?", "off_topic")  # the agent is helping her right now
    assert order() == ["RAVI", "ASHA"]
    assert (rows()[0]["status"], rows()[0]["needs_person"]) == ("The TMS did not answer", True)


def test_of_two_stuck_chats_the_longest_stuck_is_first_not_the_oldest_case(customer, clock, tms):
    old, new = customer(awb="OLD"), customer(awb="NEW")
    tms.down = True
    new.say("yes", "yes")
    clock.later(minutes=10)
    old.say("yes", "yes")
    assert order() == ["NEW", "OLD"]
    clock.later(minutes=10)
    new.say("yes", "yes")  # tried again and failed again: they still wait since the first time
    assert order() == ["NEW", "OLD"]


def test_customers_who_never_replied_do_not_bury_the_one_who_is_waiting_for_us(customer, clock, tms):
    from app.conversation import one_reminder
    for n in range(3):
        customer(awb=f"SILENT{n}")
    for _ in range(2):
        clock.later(hours=1)
        one_reminder.look()
    clock.later(minutes=10)  # so all of them have been stuck longer than Ravi
    ravi = customer(awb="RAVI")
    tms.down = True
    ravi.say("yes", "yes")
    assert order(needs_person=True)[0] == "RAVI" and len(order(needs_person=True)) == 4


def test_a_chat_that_somebody_has_taken_comes_after_the_ones_nobody_looks_at(customer, clock, tms):
    first, second = customer(awb="FIRST"), customer(awb="SECOND")
    tms.down = True
    first.say("yes", "yes")
    clock.later(minutes=5)
    second.say("yes", "yes")
    hand_over.take(first.id, "Ritu")
    assert order() == ["SECOND", "FIRST"] and rows()[1]["status"] == "With Ritu"


def test_the_rest_is_sorted_by_the_newest_message(customer, clock):
    a = customer(awb="A")
    clock.later(minutes=1)
    customer(awb="B")
    clock.later(minutes=1)
    a.say("hello", "off_topic")
    assert order() == ["A", "B"]


def test_filters(customer, tms):
    customer("ADDRESS_ISSUE", awb="A", brand="Plum")
    b = customer("COD_NOT_READY", awb="B", brand="Boat")
    b.say("...")  # the AI is down
    assert order(brand="Boat") == ["B"] and order(reason="ADDRESS_ISSUE") == ["A"] and order(needs_person=True) == ["B"]
    assert order(brand="Boat", reason="ADDRESS_ISSUE") == []


def test_search_and_the_language_filter(customer):
    customer(awb="DLV7A41", language="ta")
    customer(awb="DLV7B52", language="hi")
    assert order(find=" 7a4 ") == ["DLV7A41"] and order(find="dlv7") == ["DLV7B52", "DLV7A41"] and order(find="%") == []
    assert order(language="ta") == ["DLV7A41"] and order(language="ta", find="7B") == []


def test_the_status_filter_finds_what_the_status_column_says(customer, tms):
    booked, back, stop, stuck, taken, _ = (customer(awb=a) for a in ("BOOKED", "BACK", "STOP", "STUCK", "TAKEN", "OPEN"))
    booked.say("yes", "yes")
    back.say("send it back", "return")
    back.say("yes", "yes")
    stop.say("STOP")
    stuck.say("...")  # the AI is down
    hand_over.take(taken.id, "Ritu")
    found = {name: order(status=name) for name in ("booked", "returned", "stopped", "stuck", "taken", "waiting", "closed", "new")}
    assert found == {"booked": ["BOOKED"], "returned": ["BACK"], "stopped": ["STOP"], "stuck": ["STUCK"], "taken": ["TAKEN"],
                     "waiting": ["OPEN"], "closed": [], "new": []}


def test_each_queue_has_a_count_and_never_replied_is_not_stuck(customer, clock):
    """2,000 customers who never replied must not hide the few who are waiting for us."""
    from app.conversation import one_reminder
    customer(awb="SILENT")
    for _ in range(2):
        clock.later(hours=1)
        one_reminder.look()
    customer(awb="STUCK").say("...")  # the AI is down
    customer(awb="OPEN")
    assert order(status="silent") == ["SILENT"] and order(status="stuck") == ["STUCK"]
    with open_file() as db:
        found = live_list.cases(db, find="nothing")
    assert found["total"] == 0 and found["queues"] == {"silent": 1, "stuck": 1, "waiting": 1}


def test_the_filters_also_work_from_the_page(site):
    site("/test-chat", {"language": "ta"})
    for query, total in (("language=ta&status=waiting&find=dlvf", 1), ("language=hi", 0), ("status=booked", 0), ("find=nothing", 0)):
        assert json.loads(site("/desk/cases?" + query)[1])["total"] == total


def test_every_way_a_chat_can_end_has_plain_words(customer):
    booked, back, stop = (customer(awb=awb) for awb in ("BOOKED", "BACK", "STOP"))
    booked.say("yes", "yes")
    back.say("send it back", "return")
    back.say("yes", "yes")
    stop.say("STOP")
    customer(awb="OPEN")
    assert {row["awb"]: row["status"] for row in rows()} == {
        "BOOKED": "Booked for 24 Dec, morning", "BACK": "Going back to the seller", "STOP": "Said STOP", "OPEN": "Waiting for the customer"}


def test_a_long_list_is_cut_but_the_total_is_true_and_nobody_stuck_is_hidden(customer, tms, monkeypatch):
    monkeypatch.setattr(live_list, "AT_MOST", 2)
    chats = [customer(awb=f"C{n}") for n in range(4)]
    chats[0].say("...")
    with open_file() as db:
        found = live_list.cases(db)
    assert found["total"] == 4 and [row["awb"] for row in found["cases"]][0] == "C0" and len(found["cases"]) == 2


def test_the_page_and_its_numbers_load_and_no_private_link_is_in_them(site):
    link = site("/test-chat", {})[2]
    status, page, _ = site("/desk")
    assert status == 200 and "<table" in page
    status, answer, _ = site("/desk/cases")
    found = json.loads(answer)
    assert status == 200 and found["numbers"]["test"]["contacted"] == 1 and found["numbers"]["real"]["contacted"] == 0 and found["cases"][0]["test"] and found["cases"][0]["awb"].startswith("DLVF")
    assert link.split("/")[2] not in answer + page


@pytest.mark.parametrize("query", ["?needs_person=maybe", "?reason=" + "x" * 200])
def test_a_strange_filter_is_refused(site, query):
    assert site("/desk/cases" + query)[0] == 422


def test_the_cards_show_who_needs_a_person_and_when_we_come_whatever_the_filter(customer, tms):
    customer(awb="STUCK").say("...")  # the AI is down
    customer(awb="BOOKED").say("yes", "yes")
    changed = customer(awb="CHANGED")
    changed.say("yes", "yes")
    changed.say("send it back", "return")
    changed.say("yes", "yes")  # booked first, but now it goes back, so no driver comes
    with open_file() as db:
        found = live_list.cases(db, find="nothing")
    assert [row["awb"] for row in found["urgent"]] == ["STUCK"] and found["booked"] == {"2026-12-24": {"morning": 1}}


def test_the_results_page_and_the_shared_look_load(site):
    for path, words in (("/results", "Rescued"), ("/look.css", ".card"), ("/look.js", "function")):
        status, text, _ = site(path)
        assert status == 200 and words in text


def test_the_results_page_shows_every_number_the_brief_asks_for(site):
    """The redesign lost two of them, although we kept counting them."""
    page, numbers = site("/results")[1], json.loads(site("/desk/cases")[1])["numbers"]["test"]
    for title, place, number in (("Contacted", "contacted", "contacted"), ("Resolved", "resolved", "resolved"),
                                 ("Rescued", "rescued", "rescued"), ("Time to resolve", "minutes", "minutes_to_resolve")):
        assert f">{title}</h2>" in page and f'id="{place}"' in page and f"test.{number}" in page and number in numbers
