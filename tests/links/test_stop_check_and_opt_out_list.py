"""STOP check + STOP list: only an exact STOP puts the customer on the list."""
import pytest

from app.conversation import stages
from app.intake.open_case import open_case
from app.timeline.one_file import open_file


@pytest.mark.parametrize("text, listed", [("STOP!!", 1), ("रोको", 1), ("நிறுத்து", 1), ("landmark Bus Stop", 0)])
def test_only_an_exact_stop_goes_on_the_list(tms, text, listed):
    with open_file() as db:
        case = open_case(db, tms.failures[0]).id
    stages.start(case)
    replies = stages.reply(case, text)
    with open_file() as db:
        assert db.execute("SELECT COUNT(*) FROM stop_list").fetchone()[0] == listed
    assert len(replies) == 1 - listed
