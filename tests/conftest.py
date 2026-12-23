"""Shared by all tests: a pretend TMS, and our real app running next to it."""
import json
import os
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

os.environ.update(TMS_API_KEY="our-key", TEST_DOOR="on")

FAILED = {"awb": "DLV1", "brand": "Plum", "reason_code": "CUSTOMER_NOT_REACHABLE", "status": "open",
          "customer": {"name": "Asha Test", "phone": "PHONE", "preferred_language": "en"},
          "address": {"line1": "1 Test Road", "city": "Mumbai", "pincode": "400013"}}


@pytest.fixture(autouse=True)
def quick_and_fresh(monkeypatch):
    """Short waits, and no calls counted yet, so tests don't slow each other down."""
    from app.tms_client import retry, speed_limit
    monkeypatch.setattr(retry, "FIRST_WAIT", 0.01)
    monkeypatch.setattr(retry, "GIVE_UP_AFTER", {"live": 0.5, "background": 1})
    speed_limit._sent.clear()


@pytest.fixture
def pretend_tms(monkeypatch):
    """Like the real one, a ticket it already knows gets the old answer back. `down` makes it fail.
    `errors` and `lost` do it only that many times: an error, or the work done but no answer."""
    state = SimpleNamespace(bookings=[], keys=set(), down=False, errors=0, lost=0)
    answers = {}

    class Tms(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or "{}")
            state.keys.add(self.headers["Authorization"])
            status, answer = 200, {"data": [FAILED] if "awb=DLV1" in self.path else []}
            if state.down or state.errors:
                state.errors = max(state.errors - 1, 0)
                status, answer = 500, {"error": {"code": "INTERNAL", "message": "Upstream timeout"}}
            elif self.path.endswith("/sandbox/ndr"):
                answer = FAILED
            elif self.path.endswith("/reattempt"):
                ticket = self.headers["Idempotency-Key"]
                if ticket not in answers:
                    state.bookings.append((body["date"], body["slot"]))
                    answers[ticket] = {"awb": "DLV1", "next_attempt": body}
                answer = answers[ticket]
            if state.lost and status == 200:
                state.lost -= 1
                self.close_connection = True
                return
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps(answer).encode())
        do_GET = do_POST

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Tms)
    threading.Thread(target=server.serve_forever, args=[0.05], daemon=True).start()
    monkeypatch.setenv("TMS_URL", f"http://127.0.0.1:{server.server_port}")
    yield state
    server.shutdown()
    server.server_close()


@pytest.fixture
def site(pretend_tms, monkeypatch, tmp_path):
    """Our app on a real port. site(path) reads, site(path, {...}) posts. Returns status, text and address."""
    import uvicorn
    from app.main import app
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    base = "http://127.0.0.1:%d" % server.servers[0].sockets[0].getsockname()[1]

    def ask(path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(base + path, data, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=10) as r:
                return r.status, r.read().decode(), r.url.removeprefix(base)
        except urllib.error.HTTPError as r:
            return r.code, r.read().decode(), path
    yield ask
    server.should_exit = True
    thread.join()
