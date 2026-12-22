"""Every step, in order: which box did what, and why. Like a bank passbook, old lines never change.

The database itself refuses to change or delete a step (see the triggers in one_file.py).
"""
from app.foundation import india_clock


def save(db, event):
    """Uses the caller's open file, so the step and the work it describes are saved together."""
    db.execute("INSERT INTO events (awb, box, what, why, at) VALUES (?, ?, ?, ?, ?)",
               [event.awb, event.box, event.what, event.why, india_clock.now().isoformat(timespec="seconds")])


def steps(db, awb):
    return [dict(row) for row in
            db.execute("SELECT at, box, what, why FROM events WHERE awb = ? ORDER BY id", [awb])]
