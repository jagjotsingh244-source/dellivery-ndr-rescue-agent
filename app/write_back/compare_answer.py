"""Compare the answer: OK is not enough. Did the TMS do what we asked?

When it knows a ticket, it says OK and keeps the old slot. So we look at what it saved.
"""
from app.foundation.handover_shapes import Address, Booking


def did_it(job, answer):
    if not isinstance(answer, dict) or answer.get("awb") != job.awb:
        return False
    if isinstance(job, Booking):
        return answer.get("next_attempt") == {"date": job.day.isoformat(), "slot": job.slot}
    if isinstance(job, Address):
        saved = answer.get("address") or {}
        return all(saved.get(name) == value for name, value in job.model_dump(exclude={"awb"}).items())
    return answer.get("opted_out") is True
