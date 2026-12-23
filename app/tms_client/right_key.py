"""Right key: every call to the TMS carries our key, or the key that came with a judge's chat.

A key is never shown: not in an error, a log or the timeline.
"""
import http.client
import json
import os
import urllib.error
import urllib.request

TMS_URL = "https://d2fx6o52qv8n2b.cloudfront.net"


class TmsSaidNo(Exception):
    """The TMS answered, but refused. Holds its reason, and how many seconds it asked us to wait."""

    def __init__(self, status, answer, wait=0):
        super().__init__(f"the TMS said no ({status})")
        self.status, self.answer, self.wait = status, answer, wait


def save_judge_key(db, case_id, key):
    db.execute("INSERT INTO judge_keys (case_id, tms_key) VALUES (?, ?)", [case_id, key])


def key_for(db, case_id, our_key):
    row = db.execute("SELECT tms_key FROM cases LEFT JOIN judge_keys ON case_id = cases.id WHERE cases.id = ?",
                     [case_id]).fetchone()
    if row is None:
        raise LookupError("no such chat, so we can't tell whose key to use")
    return row["tms_key"] or our_key


def call(key, method, path, body=None, ticket=None, timeout=10):
    """One call, one try. The other boxes use retry.call, which also keeps to the speed limit."""
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise ValueError("this TMS key is not usable")  # Python's own error would print the key
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "ndr-rescue"}
    if ticket:
        headers["Idempotency-Key"] = ticket
    request = urllib.request.Request(os.environ.get("TMS_URL", TMS_URL) + path, method=method, headers=headers,
                                     data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            text = reply.read()
    except urllib.error.HTTPError as no:
        text = no.read().decode(errors="replace")
        try:
            answer = json.loads(text)
        except ValueError:
            answer = {"error": text[:200]}
        wait = no.headers.get("Retry-After") or ""
        raise TmsSaidNo(no.code, answer, int(wait) if wait.isdecimal() else 0) from None
    except http.client.HTTPException:
        raise ConnectionError("the TMS's answer was cut off") from None
    try:
        return json.loads(text)
    except ValueError:
        raise ConnectionError("the TMS's answer made no sense") from None
