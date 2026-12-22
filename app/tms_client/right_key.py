"""Right key: every call to the TMS carries our key, or the key that came with a judge's chat.

A key is never shown: not in an error, a log or the timeline.
"""
import json
import os
import urllib.error
import urllib.request

TMS_URL = "https://d2fx6o52qv8n2b.cloudfront.net"


class TmsSaidNo(Exception):
    """The TMS answered, but refused. Holds its reason."""

    def __init__(self, status, answer):
        super().__init__(f"the TMS said no ({status})")
        self.status, self.answer = status, answer


def save_judge_key(db, case_id, key):
    db.execute("INSERT INTO judge_keys (case_id, tms_key) VALUES (?, ?)", [case_id, key])


def key_for(db, case_id, our_key):
    row = db.execute("SELECT tms_key FROM cases LEFT JOIN judge_keys ON case_id = cases.id WHERE cases.id = ?",
                     [case_id]).fetchone()
    if row is None:
        raise LookupError("no such chat, so we can't tell whose key to use")
    return row["tms_key"] or our_key


def call(key, method, path, body=None, ticket=None):
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise ValueError("this TMS key is not usable")  # Python's own error would print the key
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "ndr-rescue"}
    if ticket:
        headers["Idempotency-Key"] = ticket
    request = urllib.request.Request(os.environ.get("TMS_URL", TMS_URL) + path, method=method, headers=headers,
                                     data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(request, timeout=10) as reply:
            return json.load(reply)
    except urllib.error.HTTPError as no:
        text = no.read().decode(errors="replace")
        try:
            answer = json.loads(text)
        except ValueError:
            answer = {"error": text[:200]}
        raise TmsSaidNo(no.code, answer) from None
