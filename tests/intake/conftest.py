"""Shared by the Intake tests: the fake TMS and an empty records file."""
import pytest


@pytest.fixture
def tms(pretend_tms, monkeypatch, tmp_path):
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    return pretend_tms
