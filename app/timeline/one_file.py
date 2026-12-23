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
CREATE TABLE IF NOT EXISTS writes (
    id INTEGER PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases (id),
    action TEXT NOT NULL, body TEXT, ticket TEXT NOT NULL UNIQUE,
    state TEXT NOT NULL CHECK (state IN ('waiting', 'done', 'gave_up')), reason TEXT, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS judge_keys (
    case_id TEXT PRIMARY KEY REFERENCES cases (id), tms_key TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS no_changes BEFORE UPDATE ON events
    BEGIN SELECT RAISE(ABORT, 'old steps are never changed'); END;
CREATE TRIGGER IF NOT EXISTS no_deletes BEFORE DELETE ON events
    BEGIN SELECT RAISE(ABORT, 'old steps are never changed or deleted'); END;
"""


# Step 1 kept its tickets in another table. Move them over once, so an old chat keeps its ticket.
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
        db.executescript(TABLES)
        if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'tickets'").fetchone():
            with db:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'tickets'").fetchone():
                    db.execute(MOVE_OLD_TICKETS)
                    db.execute("DROP TABLE tickets")
        with db:
            yield db
    finally:
        db.close()
