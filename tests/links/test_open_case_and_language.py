"""Open a case + Spot the language: the chat opens in the TMS's language, then follows the customer."""
import pytest

from app.conversation import stages
from app.intake.open_case import open_case
from app.timeline.event_log import steps
from app.timeline.one_file import open_file

FAILED = {"awb": "DLV1", "ndr_id": "N1", "brand": "Plum", "reason_code": "CUSTOMER_NOT_REACHABLE",
          "attempted_at": "2026-12-22T09:00:00+00:00",
          "customer": {"name": "Riya Test", "phone": "0123456789", "preferred_language": "ta"},
          "address": {}}


@pytest.fixture
def case(tmp_path, monkeypatch):
    monkeypatch.setenv("RECORDS_FILE", str(tmp_path / "records.db"))
    with open_file() as db:
        case = open_case(db, FAILED)
    stages.start(case.id)
    return case


def language_of(case):
    with open_file() as db:
        return db.execute("SELECT language FROM cases WHERE id = ?", [case.id]).fetchone()[0]


def test_it_opens_in_the_tms_language_and_then_follows_the_customer(case):
    seen = [language_of(case)]
    for text in ("ok", "mujhe parso chahiye", "hmm", "नहीं, कल"):
        stages.reply(case.id, text)
        seen.append(language_of(case))
    assert seen == ["ta", "ta", "hinglish", "hinglish", "hi"]


def test_the_switch_is_a_step_we_can_look_up_and_holds_none_of_the_message(case):
    stages.reply(case.id, "mujhe parso chahiye")
    with open_file() as db:
        switched = [s for s in steps(db, "DLV1") if "language" in s["what"]]
    assert [(s["what"], s["why"]) for s in switched] == [("language is now hinglish", "it was ta")]
