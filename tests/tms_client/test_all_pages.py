"""Read every page: nobody is missed or listed twice, even when the list moves while we read."""
import pytest

from app.tms_client import all_pages


@pytest.fixture
def queue(monkeypatch):
    """A list of `people`. `then` runs after each page is read, so the list can move."""
    class Queue:
        people, pages, then = [], [], staticmethod(lambda pages_read: None)

    queue = Queue()
    queue.pages = []

    def call(key, method, path, live):
        assert live is False  # live chats go first
        page = int(path.split("&page=")[1].split("&")[0])
        end = page * 50
        answer = {"data": [{"ndr_id": p} for p in queue.people[end - 50:end]],
                  "next_page": page + 1 if end < len(queue.people) else None}
        queue.pages.append(page)
        queue.then(len(queue.pages))
        return answer
    monkeypatch.setattr(all_pages, "call", call)
    return queue


def read():
    return [failed["ndr_id"] for failed in all_pages.failed_deliveries("k")]


@pytest.mark.parametrize("size", [0, 1, 50, 51, 120])
def test_everyone_once_oldest_first(queue, size):
    queue.people = list(range(size))
    assert read() == list(range(size))


def test_someone_who_slips_onto_a_page_we_already_read_is_still_found(queue):
    queue.people = list(range(120))
    queue.then = lambda pages_read: queue.people.pop(0) if pages_read == 1 else None  # A leaves
    assert sorted(read()) == list(range(120))  # number 50 is our D
    assert queue.pages[:3] == [1, 2, 3] and queue.pages[3] == 1  # and we did look again


def test_a_new_failure_that_arrives_while_we_read_is_found(queue):
    queue.people = list(range(50))
    queue.then = lambda pages_read: queue.people.append(50) if pages_read == 1 else None
    assert read() == list(range(51))


def test_a_list_that_never_stops_growing_does_not_keep_us_forever(queue):
    queue.people = list(range(10))
    queue.then = lambda pages_read: queue.people.append(100 + pages_read)
    assert len(read()) >= 10 and len(queue.pages) == all_pages.LOOKS


def test_it_reads_the_fake_tms_and_leaves_out_booked_cases(pretend_tms):
    for _ in range(60):
        pretend_tms.add()
    pretend_tms.shipments["DLV1"]["status"] = "REATTEMPT_SCHEDULED"
    assert len(all_pages.failed_deliveries("k")) == 60
    assert [f["awb"] for f in all_pages.failed_deliveries("k", "closed")] == ["DLV1"]
