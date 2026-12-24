"""Mask before saving: our records never hold a customer's phone, name or address.

To find a name in a message, we have to know the name. So we keep the customer's details, but only in
memory, never in the file. After a restart the memory is empty, and we ask the TMS again.
"""
import time

from app.foundation import india_clock
from app.foundation.keys_and_switches import read_settings
from app.timeline.one_file import open_file
from app.tms_client.right_key import TmsSaidNo, key_for
from app.understand.hide_personal_data import hide

WAIT = 5  # seconds. The customer is waiting for a reply.
_known = {}  # for each case, the failed delivery from the TMS


def remember(case_id, failed):
    _known[case_id] = failed


def mask(case_id, text, question=None):
    """The safe text, for our records and for the AI. If we can't get the details, only safe words stay."""
    return hide(text, known(case_id), question)


def known(case_id):
    """The failed delivery with the customer's details, from memory or from the TMS. None if the TMS doesn't answer."""
    return _known[case_id] if case_id in _known else _ask_the_tms(case_id)


def save(db, case_id, who, text):
    """The only way a message gets into our records. `text` is already covered."""
    db.execute("INSERT INTO messages (case_id, who, text, at) VALUES (?, ?, ?, ?)",
               [case_id, who, text, india_clock.now().isoformat(timespec="seconds")])


def _ask_the_tms(case_id):
    from app.intake.open_case import NoSuchShipment, read_failed_delivery  # here, because open_case uses this file too
    with open_file() as db:
        key = key_for(db, case_id, read_settings().tms_key)
        awb = db.execute("SELECT awb FROM cases WHERE id = ?", [case_id]).fetchone()["awb"]
    try:
        remember(case_id, read_failed_delivery(awb, key, give_up_at=time.monotonic() + WAIT))
    except (NoSuchShipment, TmsSaidNo, OSError):
        return None
    return _known[case_id]
