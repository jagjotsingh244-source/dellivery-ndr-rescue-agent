"""One message at a time + One ticket: the same "yes" five times at once makes one decision, one ticket, one booking."""
from concurrent.futures import ThreadPoolExecutor

from app.channels import one_at_a_time
from app.conversation import stages
from app.intake.open_case import open_case
from app.timeline.one_file import open_file
from tests.write_back.save_first import writes


def test_five_copies_of_yes_book_once(tms):
    with open_file() as db:
        case = open_case(db, tms.failures[0]).id
    stages.start(case)
    with ThreadPoolExecutor(5) as pool:
        answers = list(pool.map(lambda _: one_at_a_time.reply(case, "yes"), range(5)))
    assert len(tms.bookings) == 1 and len({w["ticket"] for w in writes()}) == 1
    assert all("booked for" in answer[0] for answer in answers)
