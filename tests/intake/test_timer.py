"""Look on a timer: every new failure gets a case and a first message, whatever goes wrong on the way."""
import pytest

from app.intake import timer
from app.timeline.one_file import open_file
from app.tms_client import speed_limit


def chats():
    with open_file() as db:
        return [tuple(r) for r in db.execute("SELECT awb, COUNT(m.id) FROM cases LEFT JOIN messages m "
                                             "ON m.case_id = cases.id GROUP BY cases.id ORDER BY cases.rowid")]


def test_each_new_failure_gets_one_first_message(tms):
    timer.look()
    assert chats() == [("DLV1", 1)]
    tms.add("DLV2")
    timer.look()
    assert chats() == [("DLV1", 1), ("DLV2", 1)]


def test_one_strange_case_does_not_stop_the_others(tms):
    tms.add("STRANGE")["reason_code"] = "NEW_REASON"
    tms.add("DLV3")
    timer.look()
    assert [awb for awb, _ in chats()] == ["DLV1", "DLV3"]


def test_when_one_look_fails_the_next_one_still_happens(tms, monkeypatch, caplog):
    pauses = []

    class Enough(BaseException):
        pass

    def sleep(seconds):
        pauses.append(seconds)
        if len(pauses) == 2:  # after the first look, which failed
            tms.down = False
        if len(pauses) == 3:
            raise Enough
    monkeypatch.setattr(timer, "time", type("Time", (), {"sleep": staticmethod(sleep)}))
    tms.down = True
    with pytest.raises(Enough):
        timer.keep_looking()
    assert pauses == [speed_limit.MINUTE, timer.PAUSE, timer.PAUSE] and chats() == [("DLV1", 1)]
    assert "failed: TmsSaidNo" in caplog.text and "our-key" not in caplog.text


def test_after_a_restart_waiting_customers_go_before_the_first_look(tms, monkeypatch):
    """The TMS still counts the calls from before the restart, but we have forgotten them."""
    class Started(BaseException):
        pass

    def sleep(seconds):
        assert seconds >= speed_limit.MINUTE and chats() == []  # nothing was read yet
        raise Started
    monkeypatch.setattr(timer, "time", type("Time", (), {"sleep": staticmethod(sleep)}))
    with pytest.raises(Started):
        timer.keep_looking()


def test_even_the_worst_wait_is_under_30_minutes():
    """Just missed by one look, so it waits for the pause and a whole second look."""
    one_look = 2 * (2000 / 50) / speed_limit.BACKGROUND  # two rounds of 40 pages, in minutes
    assert one_look + timer.PAUSE / 60 + one_look <= 13
