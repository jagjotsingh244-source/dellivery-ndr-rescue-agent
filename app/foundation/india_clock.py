"""India clock: the one clock every box uses, always in Indian Standard Time.

Cloud servers usually run on UTC, 5 hours 30 minutes behind India. Until 5:30 AM their date is
still yesterday, so "tomorrow" would be booked a day early.
"""
from datetime import datetime, timedelta, timezone

INDIA = timezone(timedelta(hours=5, minutes=30), "IST")


def now():
    return in_india(datetime.now(timezone.utc))


def in_india(moment):
    """The same moment, as a clock in India shows it."""
    if moment.tzinfo is None:
        raise ValueError("this time has no time zone, so we can't tell which moment it is")
    return moment.astimezone(INDIA)
