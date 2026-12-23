"""30 calls a minute: one shared count for each key, so we stop ourselves before the TMS does.

A live customer is waiting on their phone, so they go first. Background reading may use only 20
of the 30 calls. The last 10 are always kept for live chats.
"""
import threading
import time
from collections import defaultdict, deque

MINUTE = 60
LIVE = 30
BACKGROUND = 20

_lock = threading.Lock()
_sent = defaultdict(deque)  # for each key: when its calls of the last minute went out


def wait_for_turn(key, give_up_at, live=True):
    """Returns when this call may go out, and counts it. Raises TimeoutError if that would be too late."""
    limit = LIVE if live else BACKGROUND
    while True:
        with _lock:
            now, sent = time.monotonic(), _sent[key]
            while sent and sent[0] <= now - MINUTE:
                sent.popleft()
            if len(sent) < limit:
                sent.append(now)
                return
            free_at = sent[-limit] + MINUTE  # when enough old calls are over a minute old
        if free_at > give_up_at:
            raise TimeoutError("no call to the TMS is free in time")
        time.sleep(max(free_at - now, 0.001))
