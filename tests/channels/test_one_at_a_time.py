"""One message at a time: a copy does no work, two messages of one chat take turns, and nobody waits for another chat."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.channels import one_at_a_time

QUESTION = {"c1": "first"}


@pytest.fixture
def desk(monkeypatch):
    """Stands in for the chat: slow work that waits until we open the gate, and a list of what was worked on."""
    monkeypatch.setattr(one_at_a_time, "open_question", lambda case_id: QUESTION.get(case_id, ""))
    done, gate = [], threading.Event()

    def work(case_id, text, asked=None):
        done.append((case_id, text, asked))
        if text.startswith("slow"):
            gate.wait(5)
        return [f"answer {len(done)} to {text}"]
    monkeypatch.setattr(one_at_a_time, "work", work)
    with ThreadPoolExecutor(8) as pool:
        yield done, gate, lambda *message: pool.submit(one_at_a_time.reply, *message)
        gate.set()


def soon(true):
    for _ in range(200):
        if true():
            return True
        time.sleep(0.01)


def test_a_double_tap_works_once_and_both_get_the_same_answer(desk):
    done, gate, send = desk
    both = [send("c1", "slow yes") for _ in range(2)]
    assert soon(lambda: done)
    time.sleep(0.05)
    gate.set()
    assert both[0].result(5) == both[1].result(5) == ["answer 1 to slow yes"] and len(done) == 1


def test_a_second_yes_after_the_answer_is_a_new_message(desk):
    done, _, send = desk
    assert [send("c1", "yes").result(5), send("c1", "yes").result(5)] == [["answer 1 to yes"], ["answer 2 to yes"]]


def test_two_messages_of_one_chat_take_turns_and_keep_the_question_they_saw(desk, monkeypatch):
    done, gate, send = desk
    first = send("c1", "slow yes")
    assert soon(lambda: done)
    second = send("c1", "ok")
    time.sleep(0.05)
    assert len(done) == 1
    monkeypatch.setitem(QUESTION, "c1", "second")  # the first message moved the chat on
    gate.set()
    first.result(5), second.result(5)
    assert done == [("c1", "slow yes", "first"), ("c1", "ok", "first")]


def test_yes_no_yes_is_three_messages(desk):
    done, gate, send = desk
    waiting = []
    for text in ("slow yes", "no", "slow yes"):
        waiting.append(send("c1", text))
        time.sleep(0.05)
    gate.set()
    [w.result(5) for w in waiting]
    assert [text for _, text, _ in done] == ["slow yes", "no", "slow yes"]


def test_other_chats_and_a_stop_never_wait(desk):
    done, _, send = desk
    slow = send("c1", "slow yes")
    assert soon(lambda: done)
    assert send("c2", "yes").result(2) and send("c1", "STOP").result(2)
    assert not slow.done()


def test_a_problem_reaches_everyone_and_blocks_nobody(desk, monkeypatch):
    def broken(*_, **__):
        raise LookupError("no such chat")
    with monkeypatch.context() as m:
        m.setattr(one_at_a_time, "work", broken)
        with pytest.raises(LookupError):
            one_at_a_time.reply("c1", "yes")
    assert one_at_a_time.reply("c1", "yes") and one_at_a_time._last == {}


def test_a_next_message_that_is_faster_than_our_tidying_up_breaks_nothing(monkeypatch):
    """The next one can finish, and clear the list, in the moment after our answer is ready."""
    monkeypatch.setattr(one_at_a_time, "open_question", lambda _: "")
    monkeypatch.setattr(one_at_a_time, "work", lambda *_, **__: one_at_a_time._last.clear() or ["done"])
    assert one_at_a_time.reply("c1", "yes") == ["done"]
