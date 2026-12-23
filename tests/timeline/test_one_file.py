"""One database file: everything stays after a restart, and nothing is half saved."""
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.timeline.one_file import open_file

MESSAGE = "INSERT INTO messages (case_id, who, text, at) VALUES ('c1', 'customer', ?, 'now')"


@pytest.fixture
def path(tmp_path):
    path = tmp_path / "records.db"
    with open_file(path) as db:
        db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                   "VALUES ('c1', 'DLV1', 'Plum', 'ADDRESS_ISSUE', 'en', 'opening', 'now')")
    return path


def texts(path):
    with open_file(path) as db:
        return [row["text"] for row in db.execute("SELECT text FROM messages ORDER BY id")]


def test_everything_is_still_there_when_opened_again(path):
    with open_file(path) as db:
        db.execute(MESSAGE, ["yes"])
    assert texts(path) == ["yes"]


def test_if_it_breaks_in_the_middle_nothing_is_half_saved(path):
    with pytest.raises(RuntimeError):
        with open_file(path) as db:
            db.execute(MESSAGE, ["half"])
            raise RuntimeError("crashed here")
    assert texts(path) == []


def test_many_chats_saving_at_the_same_moment_lose_nothing(path):
    def save(n):
        with open_file(path) as db:
            db.execute(MESSAGE, [str(n)])
    with ThreadPoolExecutor(20) as pool:
        list(pool.map(save, range(100)))
    assert sorted(map(int, texts(path))) == list(range(100))


def test_a_message_must_belong_to_a_case(path):
    with pytest.raises(sqlite3.IntegrityError):
        with open_file(path) as db:
            db.execute(MESSAGE.replace("'c1'", "'nobody'"), ["hello"])


def test_a_file_from_before_step_4_gets_the_new_column_and_keeps_its_chats(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE cases (id TEXT PRIMARY KEY, awb TEXT NOT NULL, brand TEXT NOT NULL, reason TEXT NOT NULL, "
                   "language TEXT NOT NULL, stage TEXT NOT NULL, opened_at TEXT NOT NULL, offer_day TEXT, offer_slot TEXT, "
                   "ndr_id TEXT, failed_at TEXT, started_at TEXT)")
        db.execute("INSERT INTO cases VALUES ('c1', 'DLV1', 'Plum', 'COD_NOT_READY', 'en', 'offered', 'now', "
                   "'2026-12-24', 'morning', 'N1', 'then', 'now')")
    db.close()

    def look(_):
        with open_file(path) as db:
            return tuple(db.execute("SELECT stage, offer_day, started_at, question, wish_day FROM cases").fetchone())
    with ThreadPoolExecutor(8) as pool:  # many visitors at once, right after the release
        assert set(pool.map(look, range(20))) == {("offered", "2026-12-24", "now", None, None)}


def test_a_file_from_before_the_change_of_mind_keeps_its_bookings_and_gets_the_new_columns(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE cases (id TEXT PRIMARY KEY, awb TEXT NOT NULL, brand TEXT NOT NULL, reason TEXT NOT NULL, "
                   "language TEXT NOT NULL, stage TEXT NOT NULL, opened_at TEXT NOT NULL, offer_day TEXT, offer_slot TEXT, "
                   "ndr_id TEXT, failed_at TEXT, started_at TEXT, question TEXT, wish_day TEXT, wish_slot TEXT)")
        db.executemany("INSERT INTO cases VALUES (?, 'DLV1', 'Plum', 'COD_NOT_READY', 'en', ?, 'now', '2026-12-24', 'morning', "
                       "'N1', 'then', 'now', 'slot', NULL, NULL)", [("c1", "booked"), ("c2", "offered")])
    db.close()
    for _ in range(2):  # opening it again changes nothing
        with open_file(path) as db:
            assert [tuple(row) for row in db.execute("SELECT stage, booked_day, booked_slot, reminded_at, with_person, needs_person "
                                                     "FROM cases ORDER BY id")] == [
                ("booked", "2026-12-24", "morning", None, None, None), ("offered", None, None, None, None, None)]


def test_an_older_file_learns_which_of_its_chats_were_tests(tmp_path):
    """By then the phone is unknown, but the STOP label tells: only test parcels are labelled by their shipment."""
    import hashlib
    path = tmp_path / "older.db"
    with open_file(path) as db:
        for case in ("real", "fresh", "judge", "no_label"):
            db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
                       "VALUES (?, ?, 'Plum', 'ADDRESS_ISSUE', 'en', 'new', 'now')", [case, case.upper()])
        for case, who in (("real", "phone 0123456789"), ("fresh", "shipment FRESH")):
            db.execute("INSERT INTO stop_labels VALUES (?, ?)", [case, hashlib.sha256(who.encode()).hexdigest()])
        db.execute("INSERT INTO judge_keys VALUES ('judge', 'their-key')")
        db.execute("ALTER TABLE cases DROP COLUMN test")
    with open_file(path) as db:
        assert dict(db.execute("SELECT id, test FROM cases").fetchall()) == {"real": None, "fresh": "1", "judge": "1", "no_label": None}
