"""One database file: cases, chats and events in a single SQLite file that survives restarts."""
import hashlib
import os
import sqlite3
from contextlib import contextmanager

TABLES = """
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY, awb TEXT NOT NULL, brand TEXT NOT NULL, reason TEXT NOT NULL,
    language TEXT NOT NULL, stage TEXT NOT NULL, opened_at TEXT NOT NULL,
    offer_day TEXT, offer_slot TEXT, ndr_id TEXT, failed_at TEXT, started_at TEXT, question TEXT,
    wish_day TEXT, wish_slot TEXT, booked_day TEXT, booked_slot TEXT,
    reminded_at TEXT, with_person TEXT, needs_person TEXT, needs_person_at TEXT, test TEXT, try_again TEXT, refused TEXT);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases (id),
    who TEXT NOT NULL CHECK (who IN ('customer', 'agent')), text TEXT NOT NULL, at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS messages_of_a_case ON messages (case_id);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, awb TEXT NOT NULL, box TEXT NOT NULL,
    what TEXT NOT NULL, why TEXT NOT NULL, at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS events_of_a_shipment ON events (awb);
CREATE TABLE IF NOT EXISTS writes (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases (id),
    action TEXT NOT NULL, body TEXT, ticket TEXT NOT NULL UNIQUE,
    state TEXT NOT NULL CHECK (state IN ('waiting', 'done', 'gave_up')), reason TEXT, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ai_calls (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases (id),
    model TEXT NOT NULL, rupees REAL NOT NULL, day TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS judge_keys (
    case_id TEXT PRIMARY KEY REFERENCES cases (id), tms_key TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS stop_labels (
    case_id TEXT PRIMARY KEY REFERENCES cases (id), label TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS stop_list (label TEXT PRIMARY KEY);
CREATE TRIGGER IF NOT EXISTS no_changes BEFORE UPDATE ON events
    BEGIN SELECT RAISE(ABORT, 'old steps are never changed'); END;
CREATE TRIGGER IF NOT EXISTS no_deletes BEFORE DELETE ON events
    BEGIN SELECT RAISE(ABORT, 'old steps are never changed or deleted'); END;
"""


# A file from an earlier step has fewer columns for a case, and one from step 1 has its tickets in another table.
# It is changed once, so an old chat keeps what it had.
NEW_COLUMNS = ("ndr_id", "failed_at", "started_at", "question", "wish_day", "wish_slot",
               "booked_day", "booked_slot", "reminded_at", "with_person", "needs_person", "needs_person_at", "test", "try_again", "refused")
MOVE_OLD_TICKETS = """
INSERT OR IGNORE INTO writes (case_id, action, body, ticket, state, reason, at)
    SELECT case_id, 'reattempt', '{"date": "' || day || '", "slot": "' || slot || '"}', ticket,
           CASE stage WHEN 'booked' THEN 'done' ELSE 'gave_up' END,
           CASE stage WHEN 'booked' THEN NULL ELSE 'no_answer' END, at
    FROM tickets JOIN cases ON cases.id = case_id ORDER BY tickets.id
"""


@contextmanager
def open_file(path=None):
    """Use as `with open_file() as db:`. Saves everything at the end, or nothing if it breaks."""
    # timeout: if another chat is saving, wait up to 10 seconds for our turn.
    db = sqlite3.connect(path or os.environ.get("RECORDS_FILE", "records.db"), timeout=10)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")  # a message must belong to a case
        db.execute("PRAGMA recursive_triggers = ON")  # so REPLACE counts as a delete too
        db.execute("PRAGMA secure_delete = ON")  # wiped means overwritten, so an old address can't be dug out of the file
        db.executescript(TABLES)
        if _missing_columns(db):
            with db:
                db.execute("BEGIN IMMEDIATE")
                missing = _missing_columns(db)  # asked again, now that it's our turn
                for column in missing:
                    db.execute(f"ALTER TABLE cases ADD COLUMN {column} TEXT")
                if "test" in missing:
                    _find_old_tests(db)
                db.execute("UPDATE cases SET booked_day = offer_day, booked_slot = offer_slot "
                           "WHERE stage = 'booked' AND booked_day IS NULL")
                if _from_step_1(db):
                    db.execute(MOVE_OLD_TICKETS)
                    db.execute("DROP TABLE tickets")
        with db:
            yield db
    finally:
        db.close()


def _find_old_tests(db):
    """Chats with a judge's key, and fresh test parcels: only those have a STOP label made from the shipment."""
    db.execute("UPDATE cases SET test = '1' WHERE id IN (SELECT case_id FROM judge_keys)")
    for row in db.execute("SELECT id, awb, label FROM cases JOIN stop_labels ON case_id = id").fetchall():
        if row["label"] == hashlib.sha256(f"shipment {row['awb']}".encode()).hexdigest():
            db.execute("UPDATE cases SET test = '1' WHERE id = ?", [row["id"]])


def _missing_columns(db):
    there = {column["name"] for column in db.execute("PRAGMA table_info(cases)")}
    return [name for name in NEW_COLUMNS if name not in there]


def _from_step_1(db):
    return db.execute("SELECT 1 FROM sqlite_master WHERE name = 'tickets'").fetchone() is not None
