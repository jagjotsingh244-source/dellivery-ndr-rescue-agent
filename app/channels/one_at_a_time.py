"""One message at a time: both doors to the chat go through here.

A copy is the same text again, before the first one got its answer: a double tap, or a script that got tired of
waiting. It does no work and gets the same answer. After the answer, the same "yes" is a new message, because it
may answer a new question. Different messages of one chat wait in line. A STOP and other chats never wait.
"""
import threading
from concurrent.futures import Future, wait

from app.conversation.stages import open_question
from app.conversation.stages import reply as work
from app.understand.stop_check import is_stop

_last = {}  # for each chat with work going on: its newest message, and where that answer will be
_lock = threading.Lock()


def in_line(case_id, do):
    """Work of our own for this chat, such as trying a booking again. None if a message is being worked on right now."""
    mine = Future()
    with _lock:
        if case_id in _last:
            return None
        _last[case_id] = None, mine  # a customer who writes now waits for it
    try:
        return do()
    finally:
        mine.set_result(None)
        _leave(case_id, mine)


def _leave(case_id, mine):
    with _lock:
        if _last.get(case_id, (None, None))[1] is mine:  # a faster next message may have cleared it
            del _last[case_id]


def reply(case_id, text):
    """The answer, once the TMS has it or we gave up."""
    if is_stop(text):
        return work(case_id, text)
    asked = open_question(case_id)  # what they were looking at when they wrote this
    mine = Future()
    with _lock:
        last_text, before = _last.get(case_id, (None, None))
        if before is None or last_text != text:
            _last[case_id] = text, mine
    if last_text == text:
        return before.result()
    if before:
        wait([before])
    try:
        mine.set_result(work(case_id, text, asked=asked))
    except Exception as problem:
        mine.set_exception(problem)
    finally:
        _leave(case_id, mine)
    return mine.result()
