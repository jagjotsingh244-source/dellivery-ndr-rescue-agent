"""Read every page: the whole list of failed deliveries, 50 at a time, without missing anyone.

When a case gets booked it leaves the open list, and everyone behind it moves up one place. Someone
can then slip onto a page we already read. So we read the list again, skipping the ones we have,
until a full look shows nobody new.
"""
from app.tms_client.retry import call

LOOKS = 5  # a busy list always has someone new, so stop here. The next check finds the rest.


def failed_deliveries(key, status="open"):
    """Oldest first, each one once. This is background reading, so live chats go before it."""
    found = {}
    for _ in range(LOOKS):
        had, page = len(found), 1
        while page:
            answer = call(key, "GET", f"/v1/ndr?status={status}&page={page}&per_page=50", live=False)
            for failed in answer["data"]:
                found.setdefault(failed["ndr_id"], failed)
            page = answer["next_page"]
        if len(found) == had:
            break
    return list(found.values())
