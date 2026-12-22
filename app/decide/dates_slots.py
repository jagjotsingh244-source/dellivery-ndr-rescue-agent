"""Dates and slots: today to 3 days ahead, no Sundays, and no slot that has already started.

The TMS says OK to a slot that has passed, so we can't leave this check to it.
"""
from datetime import timedelta

# The hour each slot starts, in India. The brief gives no hours, so these are our own choice.
STARTS = {"morning": 9, "afternoon": 12, "evening": 16}
SUNDAY = 6


def why_not(day, slot, now):
    """None if the slot is allowed, else the reason it isn't. `now` comes from the India clock."""
    today = now.date()
    if day < today or (day == today and now.hour >= STARTS[slot]):
        return "already_passed"
    if day > today + timedelta(days=3):
        return "too_far"
    if day.weekday() == SUNDAY:
        return "sunday"
    return None
