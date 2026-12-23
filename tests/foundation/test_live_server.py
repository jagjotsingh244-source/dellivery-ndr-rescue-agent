"""Live server: always on, comes back by itself, and an update never wipes keys or records."""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parents[2]


def service_settings():
    lines = (ROOT / "deploy/ndr-rescue.service").read_text().splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))


def test_the_app_answers_a_health_check():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "error"],
        cwd=ROOT, env={**os.environ, "TMS_API_KEY": "test-key", "TEST_DOOR": "off", "TIMER": "off"})
    try:
        for _ in range(50):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as reply:
                    assert json.load(reply) == {"ok": True}
                    return
            except OSError:
                time.sleep(0.1)
        raise AssertionError("the app never answered")
    finally:
        server.terminate()
        server.wait()


def test_the_agent_opens_again_after_a_crash_and_after_a_restart():
    s = service_settings()
    assert s["Restart"] == "always"
    assert s["WantedBy"] == "multi-user.target"  # opens when the machine starts


def test_an_update_cannot_wipe_keys_or_records():
    s = service_settings()
    code = s["WorkingDirectory"]
    assert not s["EnvironmentFile"].startswith(code)
    assert not s["ReadWritePaths"].startswith(code)
