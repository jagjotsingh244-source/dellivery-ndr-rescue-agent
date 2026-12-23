"""Stay on track, or close politely: anger gets no argument and writes nothing, and a real request always counts."""
import pytest

from app.conversation import stages
from app.conversation.stay_polite import step
from app.foundation.handover_shapes import Booking, Facts, Result, Step
from app.timeline import mask_saved
from app.timeline.event_log import steps
from app.timeline.one_file import open_file


def test_insults_get_one_simple_question_then_we_close():
    assert step("slot", {"abuse"}, upset=False) == Step(ask="want_it", lead="upset")
    assert step("want_it", {"abuse"}, upset=True) == Step(lead="goodbye")


def test_off_topic_goes_back_to_the_open_question():
    assert step("pay_online", {"off_topic"}, upset=False) == Step(ask="pay_online", lead="off_topic")


@pytest.mark.parametrize("wants", [{"abuse", "new_slot"}, {"abuse", "return"}, {"off_topic", "yes"}, {"yes"}, set()])
def test_a_message_with_a_real_request_is_not_ours(wants):
    assert step("slot", wants, upset=True) is None


@pytest.fixture
def chat(tmp_path, monkeypatch):
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    with open_file() as db:
        db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                   "VALUES ('c1', 'DLV1', 'Plum', 'CUSTOMER_NOT_REACHABLE', 'en', 'new', 'now')")
    mask_saved.remember("c1", {})
    stages.start("c1")
    jobs = []

    def say(text, *wants):
        monkeypatch.setattr(stages.understand, "read", lambda *_: (Facts(wants=wants), "test"))
        return stages.reply("c1", text, lambda _, new: jobs.extend(new) or Result(done=True))[0]
    return say, jobs


def test_only_insults(chat):
    say, jobs = chat
    first = say("useless idiots", "abuse")
    assert "a person from our team" in first and first.endswith("Do you still want the parcel?")
    second = say("idiots!", "abuse")
    assert "?" not in second and "won't ask any more" in second
    assert "?" not in say("IDIOTS", "abuse") and jobs == []
    with open_file() as db:
        assert "closed politely, a person can look at this chat" in [s["what"] for s in steps(db, "DLV1")]


def test_after_the_goodbye_a_real_request_still_counts(chat):
    say, jobs = chat
    say("idiots", "abuse")
    say("idiots", "abuse")
    assert "Shall we come" in say("ok sorry, I want it", "still_wants")
    say("yes", "yes")
    assert [type(job) for job in jobs] == [Booking]


def test_who_won_the_match(chat):
    say, jobs = chat
    assert say("who won the match?", "off_topic").startswith("Good question, but we can only help with your delivery here. Shall we come")
    assert jobs == []
