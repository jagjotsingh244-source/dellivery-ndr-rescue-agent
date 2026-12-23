"""STOP list: customers who never want another message. Checked before every message we send.

A real customer is known by their phone, because it stays the same for every parcel. All test
shipments share one phone, so in a test we use the shipment. Otherwise one STOP would block every test.
We save a scrambled label, so the list never shows a phone number.
"""
import hashlib
import re


def label(failed, judge_key=None, test=False):
    """The same customer always gets the same label."""
    phone = re.sub(r"\D", "", failed["customer"].get("phone") or "")[-10:]  # without +91 or spaces
    if judge_key or test or len(phone) < 10:
        who = f"shipment {failed['awb']} {judge_key or ''}"  # each judge has their own TMS
    else:
        who = f"phone {phone}"
    return hashlib.sha256(who.encode()).hexdigest()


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
