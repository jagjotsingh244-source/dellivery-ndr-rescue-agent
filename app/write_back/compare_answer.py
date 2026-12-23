"""Compare the answer: OK is not enough. Did the TMS do what we asked?

When it knows a ticket, it says OK and keeps the old slot. So we look at what it saved.
"""
from app.foundation.handover_shapes import Address, Booking, Prepaid, Return


def did_it(job, answer):
    if not isinstance(answer, dict) or answer.get("awb") != job.awb:
        return False
    if isinstance(job, Booking):
        return answer.get("next_attempt") == {"date": job.day.isoformat(), "slot": job.slot}
    if isinstance(job, Address):
        saved = answer.get("address") or {}
        return all(saved.get(name) == value for name, value in job.model_dump(exclude={"awb"}).items())
    if isinstance(job, Prepaid):
        return (answer.get("payment_mode") == "PREPAID_PENDING"
                and str(answer.get("payment_link")).startswith("https://"))
    if isinstance(job, Return):
        return answer.get("status") == "RTO_CONFIRMED"
    return answer.get("opted_out") is True
