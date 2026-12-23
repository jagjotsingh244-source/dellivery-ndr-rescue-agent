"""Right order: the address first, then prepaid, then the slot, and STOP last.

The TMS refuses every booking after a STOP, so "come tomorrow evening, and stop messaging me"
has to book first. A return goes without a booking, because the TMS would accept both.
"""
import time

from app.foundation.handover_shapes import Address, Booking, Prepaid, Result, Return, Stop
from app.tms_client import retry
from app.write_back.save_first import send

ORDER = [Address, Prepaid, Booking, Return, Stop]


def do(case_id, jobs):
    """Does one decision, which may be several jobs. Returns done, or the first reason it isn't."""
    give_up_at = time.monotonic() + retry.GIVE_UP_AFTER["live"]  # shared, so three jobs don't take three times as long
    if any(isinstance(job, Return) for job in jobs):
        jobs = [job for job in jobs if isinstance(job, (Return, Stop))]
    result, link = Result(done=True), None
    for job in sorted(jobs, key=lambda job: ORDER.index(type(job))):
        if result.done:
            result = send(case_id, job, give_up_at)
            link = link or result.link
        elif isinstance(job, Stop):  # they asked us to stop, so that goes through whatever happened before
            send(case_id, job, give_up_at)
    return result.model_copy(update={"link": link})
