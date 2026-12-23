"""STOP list: customers who never want another message. Checked before every message we send.

A customer is known by their phone, because it stays the same for every parcel. The one exception: all
fresh test shipments in the TMS share a single phone. Blocking it would silence every later test, so
there we use the shipment.
We save a scrambled label, so the list never shows a phone number.
"""
import hashlib
import re

from app.foundation.keys_and_switches import read_settings


def label(failed, judge_key=None, test=False):
    """The same customer always gets the same label."""
    phone = _phone(failed)
    if test or len(phone) < 10 or shares_test_phone(failed):
        who = f"shipment {failed['awb']}"
    else:
        who = f"phone {phone}"
    if judge_key:
        who += f" {judge_key}"  # each judge has their own TMS, with a copy of the same customers
    return hashlib.sha256(who.encode()).hexdigest()


def shares_test_phone(failed):
    """True for a fresh test parcel, also one that was made without our button."""
    return _phone(failed) != "" and _phone(failed) == read_settings().shared_test_phone


def _phone(failed):
    return re.sub(r"\D", "", failed["customer"].get("phone") or "")[-10:]  # without +91 or spaces


def remember(db, case_id, label):
    """When a case opens: whose chat is this?"""
    db.execute("INSERT INTO stop_labels (case_id, label) VALUES (?, ?)", [case_id, label])


def add(db, case_id):
    """The customer said STOP."""
    db.execute("INSERT OR IGNORE INTO stop_list (label) VALUES (?)", [_label_of(db, case_id)])


def stopped(db, case_id):
    return has(db, _label_of(db, case_id))


def has(db, label):
    return db.execute("SELECT 1 FROM stop_list WHERE label = ?", [label]).fetchone() is not None


def _label_of(db, case_id):
    row = db.execute("SELECT label FROM stop_labels WHERE case_id = ?", [case_id]).fetchone()
    return row["label"] if row else case_id  # a case from before this list: we can only stop that chat
