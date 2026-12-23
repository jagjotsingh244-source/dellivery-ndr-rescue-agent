"""Shared by all tests: the fake TMS, and our real app running next to it."""
import json
import os
import threading
import time
import urllib.error
import urllib.request

import pytest

from tests.proof.fake_tms import FakeTms, serve

os.environ.update(TMS_API_KEY="our-key", TEST_DOOR="on", TIMER="off",
                  TMS_URL="http://127.0.0.1:9")  # nobody answers there, so a test can never reach the real TMS
pytest_plugins = ["tests.write_back.save_first", "tests.conversation.read_back"]  # an open case with jobs, and a customer


def pretend_google(model, body):
    """An AI that knows only "yes". No test may reach the real one, because that costs money."""
    said = json.loads(body["contents"][0]["parts"][0]["text"])["customer_message"].strip(" .!").lower()
    words = json.dumps({"wants": ["yes" if said == "yes" else "unclear"]})
    return {"candidates": [{"content": {"parts": [{"text": words}]}, "finishReason": "STOP"}]}


@pytest.fixture(autouse=True)
def quick_and_fresh(monkeypatch):
    """Short waits, and an empty memory, so tests don't slow each other down or know each other's customers."""
    from app.decide import pincode_first
    from app.timeline import mask_saved
    from app.tms_client import retry, speed_limit
    from app.understand import ask_ai
    monkeypatch.setattr(ask_ai, "send", pretend_google)
    monkeypatch.setattr(retry, "FIRST_WAIT", 0.01)
    monkeypatch.setattr(retry, "GIVE_UP_AFTER", {"live": 0.5, "background": 1})
    for memory in (speed_limit._sent, mask_saved._known, pincode_first._answers, pincode_first._drafts):
        memory.clear()


@pytest.fixture
def pretend_tms(monkeypatch):
    """The fake TMS on a real port, with one failed delivery: DLV1."""
    tms = FakeTms()
    tms.add("DLV1")
    server = serve(tms)
    monkeypatch.setenv("TMS_URL", f"http://127.0.0.1:{server.server_port}")
    yield tms
    server.shutdown()
    server.server_close()


@pytest.fixture
def tms(pretend_tms, monkeypatch, tmp_path):
    """The fake TMS and an empty records file."""
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    return pretend_tms


@pytest.fixture
def site(pretend_tms, monkeypatch, tmp_path):
    """Our app on a real port. site(path) reads, site(path, {...}) posts. Returns status, text and address."""
    import uvicorn
    from app.main import app
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error"))
    (thread := threading.Thread(target=server.run, daemon=True)).start()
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
