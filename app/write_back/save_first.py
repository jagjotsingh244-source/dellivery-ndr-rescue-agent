"""Save before sending: the job and its ticket are in our file before the TMS hears about them.

If the server restarts in the middle, the job is still there as "waiting". We send it again with
the same ticket, so it is neither lost nor done twice.
"""
import json
from datetime import date

from app.foundation.handover_shapes import Address, Booking, Event, Prepaid, Result, Return, Stop
from app.foundation.keys_and_switches import read_settings
from app.timeline import event_log
from app.timeline.one_file import open_file
from app.tms_client.clear_errors import reason
from app.tms_client.retry import call
from app.tms_client.right_key import TmsSaidNo, key_for
from app.write_back.compare_answer import did_it
from app.write_back.give_up import give_up
from app.write_back.one_ticket import WIPE, ticket_for


def send(case_id, job, give_up_at):
    """Sends one job. Returns only when the TMS has done it, or when a person has to look at it."""
    action, body, words = _as_write(job)
    for new_ticket in (False, True):
        with open_file() as db:
            ticket = ticket_for(db, case_id, action, body, new_ticket)
            key = key_for(db, case_id, read_settings().tms_key)
            _step(db, job, f"sending {words}", f"ticket {ticket}")
        problem = "tms_did_something_else"
        try:
            answer = call(key, "POST", f"/v1/shipments/{job.awb}/{action}", body, ticket, give_up_at=give_up_at)
            if did_it(job, answer):
                with open_file() as db:
                    # The address was only kept until it was sent. The TMS has it now, so we wipe ours.
                    db.execute(f"UPDATE writes SET state = 'done', reason = NULL, {WIPE} WHERE ticket = ?", [ticket])
                    _step(db, job, f"done: {words}", "the TMS's answer matches")
                return Result(done=True, link=answer["payment_link"] if isinstance(job, Prepaid) else None)
        except (TmsSaidNo, OSError) as no:
            problem = reason(no)
            break
        # It said OK but did something else, as it does with an old ticket. A new ticket gets one try.
    with open_file() as db:
        give_up(db, job.awb, ticket, words, problem)
    return Result(done=False, reason=problem)


def unfinished():
    """What a restart interrupted: for each case, its jobs."""
    cases = {}
    with open_file() as db:
        for row in db.execute("SELECT case_id, awb, action, body FROM writes JOIN cases ON cases.id = case_id "
                              "WHERE state = 'waiting' ORDER BY writes.id"):
            cases.setdefault(row["case_id"], {})[row["action"]] = _as_job(row)  # only the newest of each kind
    return {case_id: list(jobs.values()) for case_id, jobs in cases.items()}


def got_no_answer(db, case_id, job):
    """Did we give up on exactly this job because the TMS did not answer? Then it may be sent again."""
    action, body, _ = _as_write(job)
    last = db.execute("SELECT state, reason, body FROM writes WHERE case_id = ? AND action = ? ORDER BY id DESC LIMIT 1",
                      [case_id, action]).fetchone()
    return bool(last) and (last["state"], last["reason"]) == ("gave_up", "no_answer") and (
        action == "address" or last["body"] == json.dumps(body, sort_keys=True))  # an address is wiped by now


def too_late(case_id, job, reason="already_passed"):
    """The slot passed while we were down, or the parcel is going back. So this booking must not be sent again."""
    action, _, words = _as_write(job)
    with open_file() as db:
        for row in db.execute("SELECT ticket FROM writes WHERE case_id = ? AND action = ? AND state = 'waiting'",
                              [case_id, action]).fetchall():
            give_up(db, job.awb, row["ticket"], words, reason)


def _as_write(job):
    """(the TMS's name for it, what to send, words for the timeline). The words never hold an address."""
    if isinstance(job, Booking):
        return "reattempt", {"date": job.day.isoformat(), "slot": job.slot}, f"{job.day} {job.slot}"
    if isinstance(job, Address):
        return "address", job.model_dump(exclude={"awb"}), "new address"
    if isinstance(job, Prepaid):
        return "payment-mode", {"mode": "prepaid"}, "switch to prepaid"
    if isinstance(job, Return):
        return "rto", {"reason": "customer refused"}, "return to the seller"
    return "opt-out", {}, "stop messages"


def _as_job(row):
    body = json.loads(row["body"])
    if row["action"] == "reattempt":
        return Booking(awb=row["awb"], day=date.fromisoformat(body["date"]), slot=body["slot"])
    if row["action"] == "address":
        return Address(awb=row["awb"], **body)
    return {"payment-mode": Prepaid, "rto": Return, "opt-out": Stop}[row["action"]](awb=row["awb"])


def _step(db, job, what, why):
    event_log.save(db, Event(awb=job.awb, box="write_back", what=what, why=why))
