"""Look on a timer: read the TMS's open list every few minutes, all day.

The TMS can also send an alert, but it drops some. A dropped alert would be a customer nobody
contacts, so we look ourselves. If one look fails, the next one finds the same cases.
After each look, the same timer sends the reminders that are due. A second one tries again what the TMS did not answer.
"""
import logging
import time

from app.channels import one_at_a_time
from app.conversation import one_reminder, stages
from app.foundation.keys_and_switches import read_settings
from app.intake.open_case import open_case
from app.intake.skip_known import only_new
from app.intake.start_in_time import start_waiting
from app.timeline.one_file import open_file
from app.tms_client.all_pages import failed_deliveries
from app.tms_client.speed_limit import MINUTE

# One look at 2,000 cases takes about 4 minutes. With this pause, a customer waits 13 minutes at worst.
PAUSE = 5 * 60


def look():
    found = failed_deliveries(read_settings().tms_key)
    with open_file() as db:
        new = only_new(db, found)
    for failed in new:
        with open_file() as db:  # one at a time, so a strange case can't undo the others
            try:
                open_case(db, failed)
            except (KeyError, TypeError, ValueError) as problem:
                logging.error("a failed delivery could not be opened: %s", type(problem).__name__)
    start_waiting()


def try_again():
    """One round. If the TMS still doesn't answer, the other chats wait for the next round."""
    for case_id in stages.not_answered():
        if one_at_a_time.in_line(case_id, lambda: stages.try_again(case_id)) is False:
            break


def keep_trying():
    while True:
        time.sleep(MINUTE)  # by then some of our 30 calls are free again
        try:
            try_again()
        except Exception as problem:
            logging.error("trying again failed: %s", type(problem).__name__)


def keep_looking():
    # After a restart we have forgotten our last minute of calls, but the TMS still counts them. A first look
    # right away could use up the 30, and a customer who is waiting would get no answer.
    time.sleep(MINUTE)
    while True:
        for job, name in ((look, "a look at the open list"), (one_reminder.look, "a round of reminders")):
            try:
                job()
            except Exception as problem:  # only the kind of problem, because its text could hold personal data
                logging.error("%s failed: %s", name, type(problem).__name__)
        time.sleep(PAUSE)
