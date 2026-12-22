"""One database file: cases, chats and events in a single SQLite file that survives restarts."""
import os
import sqlite3
from contextlib import contextmanager

TABLES = """
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY, awb TEXT NOT NULL, brand TEXT NOT NULL, reason TEXT NOT NULL,
    language TEXT NOT NULL, stage TEXT NOT NULL, opened_at TEXT NOT NULL,
    offer_day TEXT, offer_slot TEXT);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases (id),
    who TEXT NOT NULL CHECK (who IN ('customer', 'agent')), text TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, awb TEXT NOT NULL, box TEXT NOT NULL,
    what TEXT NOT NULL, why TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases (id),
    day TEXT NOT NULL, slot TEXT NOT NULL, ticket TEXT NOT NULL UNIQUE, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS judge_keys (
    case_id TEXT PRIMARY KEY REFERENCES cases (id), tms_key TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS no_changes BEFORE UPDATE ON events
    BEGIN SELECT RAISE(ABORT, 'old steps are never changed'); END;
CREATE TRIGGER IF NOT EXISTS no_deletes BEFORE DELETE ON events
    BEGIN SELECT RAISE(ABORT, 'old steps are never changed or deleted'); END;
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
        db.executescript(TABLES)
        with db:
            yield db
    finally:
        db.close()
