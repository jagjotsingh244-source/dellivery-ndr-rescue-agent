"""Chat and timeline: the desk reads the chat next to the agent's steps, takes it over, writes, and gives it back."""
import json

import pytest

from app.ops_console import chat_and_timeline
from app.timeline import mask_saved
from app.timeline.one_file import open_file


@pytest.fixture
def desk(site):
    """One test chat, seen from both sides: desk(path, body) is the console, desk.customer(text) the customer's page."""
    link = site("/test-chat", {})[2]
    number = json.loads(site("/desk/cases")[1])["cases"][0]["number"]

    def ask(path="/chat", body=None):
        status, answer, _ = site(f"/desk/{number}{path}", body)
        return status, json.loads(answer)
    ask.link, ask.number = link, number
    ask.customer = lambda text: site(link + "/messages", {"text": text})
    ask.sees = lambda: [m["text"] for m in json.loads(site(link + "/messages")[1])]
    return ask


def test_the_chat_is_next_to_the_steps_that_explain_it(desk):
    desk.customer("yes")
    status, case = desk()
    assert status == 200 and [m["who"] for m in case["messages"]] == ["agent", "customer", "agent"]
    steps = [step["what"] for step in case["steps"]]
    read, decided, saved = (next(i for i, what in enumerate(steps) if what.startswith(start)) for start in ("read as yes", "slot allowed", "done: "))
    assert read < decided < saved  # so a wrong slot can be traced: how we read it, what we decided, what the TMS saved


def test_ritu_takes_a_stuck_chat_fixes_it_and_gives_it_back(desk, pretend_tms):
    pretend_tms.down = True
    desk.customer("yes")
    pretend_tms.down = False
    assert desk()[1]["needs_person"] and desk()[1]["status"] == "The TMS did not answer"
    assert desk("/take", {"who": "Ritu"})[0] == 200 and desk()[1]["with_person"] == "Ritu"
    assert desk("/write", {"who": "Ritu", "text": "Sorry for the wait. We are booking it now."})[0] == 200
    assert desk.sees()[-1] == "Sorry for the wait. We are booking it now."
    assert json.loads(desk.customer("yes")[1]) == {"messages": []} and pretend_tms.bookings == []  # the agent is silent
    assert desk("/back", {"who": "Ritu"})[0] == 200
    assert "Shall we come" in desk.sees()[-1]
    desk.customer("yes")
    assert len(pretend_tms.bookings) == 1 and not desk()[1]["needs_person"] and desk()[1]["with_person"] is None


def test_two_people_cannot_have_the_same_chat(desk):
    desk("/take", {"who": "Ritu"})
    status, answer = desk("/take", {"who": "Asha"})
    assert status == 409 and "Ritu" in answer["detail"]
    assert desk("/write", {"who": "Asha", "text": "hello"})[0] == desk("/back", {"who": "Asha"})[0] == 409
    assert desk()[1]["with_person"] == "Ritu" and len(desk.sees()) == 1


def test_nobody_can_write_before_taking_the_chat(desk):
    assert desk("/write", {"who": "Ritu", "text": "hello"})[0] == 409 and len(desk.sees()) == 1


def test_after_a_stop_the_desk_cannot_write_either(desk):
    desk("/take", {"who": "Ritu"})
    desk.customer("STOP")
    assert desk()[1]["stopped"] and desk("/write", {"who": "Ritu", "text": "sorry"})[0] == 409


def test_the_customers_private_link_is_not_shown(desk):
    assert desk.link.split("/")[2] not in json.dumps(desk()[1])


@pytest.mark.parametrize("who", ["", "   ", "x" * 31, "0123456789", "<b>Ritu</b>"])
def test_a_strange_name_is_refused(desk, who):
    assert desk("/take", {"who": who})[0] == 422 and desk()[1]["with_person"] is None


def test_the_page_opens_and_a_wrong_number_does_not(desk, site):
    status, page, _ = site(f"/desk/{desk.number}")
    assert status == 200 and "Take over" in page
    assert site("/desk/999")[0] == site("/desk/999/chat")[0] == site("/desk/999/take", {"who": "Ritu"})[0] == 404


def test_steps_of_an_earlier_case_of_the_same_parcel_are_not_mixed_in(customer, clock):
    customer().say("yes", "yes")
    clock.later(days=1)
    again = customer()
    with open_file() as db:
        number = db.execute("SELECT rowid FROM cases WHERE id = ?", [again.id]).fetchone()[0]
        assert [step["what"] for step in chat_and_timeline.show(db, number)["steps"]][0] == "case opened"
        assert not any(step["box"] == "write_back" for step in chat_and_timeline.show(db, number)["steps"])


def test_the_desk_sees_the_real_name_number_and_address(desk, pretend_tms):
    failed = pretend_tms.failures[-1]
    failed["customer"].update(name="Riya Kapoor", phone="+91 98765 43210")
    mask_saved._known.clear()  # as after a restart: the TMS is asked again
    pretend_tms.shipments[failed["awb"]]["address"] = {"line1": "Flat 12, Rose Apartments", "landmark": "Temple Gate",
                                                       "city": "Mumbai", "pincode": "400013"}  # changed after the failed delivery
    assert desk("/customer") == (200, {"name": "Riya Kapoor", "phone": "+91 98765 43210",
                                       "address": "Flat 12, Rose Apartments, Temple Gate, Mumbai 400013"})


def test_the_real_details_are_never_saved_logged_or_part_of_the_chat(desk, pretend_tms, tmp_path, caplog, capfd):
    caplog.set_level("DEBUG")
    failed = pretend_tms.failures[-1]
    failed["customer"].update(name="Riya Kapoor", phone="+91 98765 43210")
    pretend_tms.shipments[failed["awb"]]["address"]["line1"] = "7 Sunflower Road"
    mask_saved._known.clear()
    desk.customer("I am Riya, call me on 98765 43210")
    assert desk("/customer")[1]["name"] == "Riya Kapoor"
    saved = "".join(file.read_bytes().decode(errors="ignore") for file in tmp_path.glob("records.db*"))
    out, err = capfd.readouterr()
    everything = saved + caplog.text + out + err + json.dumps(desk()[1])
    assert not [word for word in ("Riya", "Kapoor", "98765", "43210", "Sunflower") if word in everything]


def test_when_the_tms_is_down_the_desk_is_told_and_the_page_still_works(desk, pretend_tms, monkeypatch):
    monkeypatch.setattr(chat_and_timeline, "WAIT", 0.3)
    pretend_tms.down = True
    assert desk("/customer")[0] == 503 and desk()[0] == 200
