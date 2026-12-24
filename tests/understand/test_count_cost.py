"""Count the cost: rupees for each chat, and a daily limit after which a person takes over."""
from datetime import datetime

import pytest

from app.foundation import india_clock
from app.foundation.india_clock import INDIA
from app.foundation.keys_and_switches import read_settings
from app.timeline.one_file import open_file
from app.understand import count_cost

SMALL = "gemini-3.1-flash-lite"


@pytest.fixture
def db(tmp_path, monkeypatch):
    at(monkeypatch, 23, 12)
    with open_file(tmp_path / "records.db") as db:
        for case in ("riya", "ritu"):
            db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                       "VALUES (?, 'DLV1', 'Plum', 'CUSTOMER_NOT_REACHABLE', 'en', 'new', 'now')", [case])
        yield db


def at(monkeypatch, day, hour):
    monkeypatch.setattr(india_clock, "now", lambda: datetime(2026, 12, day, hour, tzinfo=INDIA))


def test_the_price_of_one_message_is_what_google_lists():
    million = 1_000_000
    assert count_cost.rupees(SMALL, million, 0) == pytest.approx(0.25 * count_cost.RUPEES_PER_DOLLAR)
    assert count_cost.rupees(SMALL, 0, million) == pytest.approx(1.50 * count_cost.RUPEES_PER_DOLLAR)
    assert 0 < count_cost.rupees(SMALL, 700, 40) < 0.05  # one message costs a few paise


def test_a_model_without_a_known_price_is_refused_not_counted_as_free():
    with pytest.raises(KeyError):
        count_cost.rupees("some-new-model", 700, 40)


def test_each_chat_has_its_own_total(db):
    count_cost.add(db, "riya", SMALL, 700, 40)
    count_cost.add(db, "riya", SMALL, 700, 40)
    count_cost.add(db, "ritu", SMALL, 700, 40)
    one = count_cost.rupees(SMALL, 700, 40)
    assert count_cost.chat_total(db, "riya") == pytest.approx(2 * one)
    assert count_cost.chat_total(db, "ritu") == pytest.approx(one)
    assert count_cost.chat_total(db, "nobody") == 0


def test_at_the_limit_we_stop_and_the_next_day_in_india_starts_at_zero(db, monkeypatch):
    one = count_cost.rupees(SMALL, 700, 40)
    count_cost.add(db, "riya", SMALL, 700, 40)
    assert not count_cost.limit_reached(db, 2 * one)
    count_cost.add(db, "ritu", SMALL, 700, 40)  # all chats count together
    assert count_cost.limit_reached(db, 2 * one)
    at(monkeypatch, 24, 0)  # just after midnight in India, still yesterday on a cloud server's own clock
    assert not count_cost.limit_reached(db, 2 * one)


def test_a_limit_of_zero_switches_the_ai_off(db):
    assert count_cost.limit_reached(db, 0)


def test_the_limit_is_a_setting():
    env = {"TMS_API_KEY": "k", "TEST_DOOR": "on"}
    assert read_settings(env).ai_daily_rupees == 500
    assert read_settings({**env, "AI_DAILY_RUPEES": "20"}).ai_daily_rupees == 20
    for wrong in ("lots", "-5", "nan", "inf"):
        with pytest.raises(SystemExit, match="AI_DAILY_RUPEES"):
            read_settings({**env, "AI_DAILY_RUPEES": wrong})
