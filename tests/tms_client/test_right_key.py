"""Right key: ours for our chats, the judge's for the judge's chat, and never shown."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.timeline.one_file import open_file
from app.tms_client.right_key import TmsSaidNo, call, key_for, save_judge_key

CASE = ("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at) "
        "VALUES (?, 'DLV1', 'Plum', 'ADDRESS_ISSUE', 'en', 'opening', 'now')")


@pytest.fixture
def path(tmp_path):
    path = tmp_path / "records.db"
    with open_file(path) as db:
        db.execute(CASE, ["ours"])
        db.execute(CASE, ["judge"])
        save_judge_key(db, "judge", "judge-key")
    return path


@pytest.fixture
def tms(monkeypatch):
    """A pretend TMS that remembers what it was sent."""
    seen = []

    class Tms(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            seen.append((self.path, self.headers["Authorization"], self.headers["Idempotency-Key"], body))
            no = self.path == "/v1/no"
            self.send_response(422 if no else 200)
            self.end_headers()
            self.wfile.write(json.dumps({"error": {"code": "NOT_SERVICEABLE"}} if no else {"ok": True}).encode())
        do_GET = do_POST

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Tms)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("TMS_URL", f"http://127.0.0.1:{server.server_port}")
    yield seen
    server.shutdown()
    server.server_close()


def test_each_chat_gets_its_own_key_even_after_a_restart(path):
    with open_file(path) as db:
        assert key_for(db, "judge", our_key="our-key") == "judge-key"
        assert key_for(db, "ours", our_key="our-key") == "our-key"


def test_an_unknown_chat_never_falls_back_to_our_key(path):
    with open_file(path) as db, pytest.raises(LookupError):
        key_for(db, "nobody", our_key="our-key")


def test_the_call_carries_the_key_the_ticket_and_the_body(tms):
    assert call("judge-key", "POST", "/v1/shipments/DLV1/reattempt", {"slot": "evening"}, ticket="t1") == {"ok": True}
    path, auth, ticket, body = tms[0]
    assert (path, auth, ticket) == ("/v1/shipments/DLV1/reattempt", "Bearer judge-key", "t1")
    assert json.loads(body) == {"slot": "evening"}


def test_a_no_from_the_tms_keeps_its_reason_but_not_the_key(tms):
    with pytest.raises(TmsSaidNo) as no:
        call("judge-key", "GET", "/v1/no")
    assert no.value.status == 422 and no.value.answer == {"error": {"code": "NOT_SERVICEABLE"}}
    assert "judge-key" not in f"{no.value} {no.value!r}"


@pytest.mark.parametrize("bad", ["", "secret\n123", "secret 123", "sécret"])
def test_a_broken_key_is_refused_without_showing_it(tms, bad):
    with pytest.raises(ValueError) as error:
        call(bad, "GET", "/v1/ndr")
    assert "cret" not in str(error.value)
    assert tms == []
