"""Try again, slower each time: every call to the TMS goes through here.

We try again after an error, no answer, or "too many calls". Each wait is twice as long as the
last, so a TMS in trouble isn't put under more pressure. The ticket number never changes.
"""
import time

from app.tms_client import right_key
from app.tms_client.right_key import TmsSaidNo
from app.tms_client.speed_limit import wait_for_turn

FIRST_WAIT = 0.5  # seconds, then 1, 2, 4...
GIVE_UP_AFTER = {"live": 25, "background": 90}  # a customer is waiting, a background check is not
ONE_CALL = 10  # the longest we wait for one answer


def call(key, method, path, body=None, ticket=None, live=True, give_up_at=None):
    """The TMS's answer. After the set time, raises the last problem: TmsSaidNo or OSError."""
    give_up_at = give_up_at or time.monotonic() + GIVE_UP_AFTER["live" if live else "background"]
    wait = FIRST_WAIT
    while True:
        wait_for_turn(key, give_up_at, live)  # a retry counts as a call too
        try:
            left = give_up_at - time.monotonic()
            return right_key.call(key, method, path, body, ticket, timeout=max(min(ONE_CALL, left), 0.1))
        except (TmsSaidNo, OSError) as problem:
            pause = max(wait, getattr(problem, "wait", 0))  # the TMS may say how long to wait
            if not _worth_another_try(problem, method, ticket) or time.monotonic() + pause >= give_up_at:
                raise
        time.sleep(pause)
        wait *= 2


def _worth_another_try(problem, method, ticket):
    status = getattr(problem, "status", None)
    if status == 429:
        return True  # too many calls: it was not even looked at
    if status is not None and status < 500:
        return False  # a real no, such as "pincode not served", stays a no
    # An error or no answer: it may have worked. Without a ticket, sending a write again could do it twice.
    return method == "GET" or ticket is not None
