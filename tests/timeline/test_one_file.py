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
