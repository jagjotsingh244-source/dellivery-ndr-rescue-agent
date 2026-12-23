"""Open a case: save what the chat needs, and never invent a shipment."""
import pytest

from app.intake import open_case as intake
from app.timeline.event_log import steps
from app.timeline.one_file import open_file
from app.tms_client.right_key import key_for

FAILED = {"awb": "DLV1", "brand": "Wakefit", "reason_code": "CUSTOMER_NOT_REACHABLE", "status": "open",
          "ndr_id": "NDR1", "attempted_at": "2026-12-22T19:00:00.000Z",
          "customer": {"name": "Asha Test", "phone": "PHONE", "preferred_language": "hinglish"},
          "address": {"line1": "1 Test Road", "city": "Mumbai", "pincode": "400013"}}


@pytest.fixture
def path(tmp_path):
    return tmp_path / "records.db"


def test_saves_the_shipment_reason_brand_and_language(path):
    with open_file(path) as db:
        case = intake.open_case(db, FAILED)
    with open_file(path) as db:
        row = dict(db.execute("SELECT * FROM cases").fetchone())
        assert [s["box"] for s in steps(db, "DLV1")] == ["intake"]
    assert (case.awb, case.brand, case.reason, case.language) == (
        "DLV1", "Wakefit", "CUSTOMER_NOT_REACHABLE", "hinglish")
    assert row["ndr_id"] == "NDR1" and row["failed_at"] == "2026-12-23T00:30:00+05:30"  # India time
    assert row["id"] == case.id and len(case.id) >= 20  # long enough that nobody can guess the chat link


def test_the_name_phone_and_address_are_not_saved(path):
    with open_file(path) as db:
        intake.open_case(db, FAILED)
    saved = path.read_bytes()
    assert not any(private in saved for private in (b"Asha", b"PHONE", b"Test Road"))


def test_no_language_from_the_tms_means_english(path):
    with open_file(path) as db:
        case = intake.open_case(db, {**FAILED, "customer": {"preferred_language": None}})
    assert case.language == "en"


def test_a_judges_case_remembers_the_judges_key(path):
    with open_file(path) as db:
        case = intake.open_case(db, FAILED, judge_key="judge-key")
        assert key_for(db, case.id, our_key="our-key") == "judge-key"


@pytest.mark.parametrize("answer", [[], [{**FAILED, "awb": "OTHER"}]])
def test_a_shipment_that_does_not_exist_is_never_made_up(monkeypatch, answer):
    monkeypatch.setattr(intake, "call", lambda key, method, path, **_: {"data": answer})
    with pytest.raises(intake.NoSuchShipment):
        intake.read_failed_delivery("DLV1", "key")


def test_asks_the_tms_for_only_that_shipment(monkeypatch):
    asked = []
    monkeypatch.setattr(intake, "call", lambda key, method, path, **_: asked.append(path) or {"data": [FAILED]})
    assert intake.read_failed_delivery("DLV1", "key") == FAILED
    with pytest.raises(intake.NoSuchShipment):
        intake.read_failed_delivery("X&page=2", "key")
    assert asked == ["/v1/ndr?awb=DLV1", "/v1/ndr?awb=X%26page%3D2"]


@pytest.mark.parametrize("how, test", [({}, None), ({"test": True}, "1"), ({"judge_key": "their-key"}, "1")])
def test_it_remembers_which_parcels_are_only_tests(tms, how, test):
    with open_file() as db:
        case = intake.open_case(db, tms.failures[0], **how)
        assert db.execute("SELECT test FROM cases WHERE id = ?", [case.id]).fetchone()["test"] == test


def test_a_fresh_test_parcel_that_our_timer_finds_is_a_test_too(tms, monkeypatch):
    """Somebody made it in the TMS without our button. All of those share one phone."""
    monkeypatch.setenv("SHARED_TEST_PHONE", "0123456789")
    for phone, test in (("+91 0123456789", "1"), ("0123456780", None)):
        failed = tms.add()
        failed["customer"]["phone"] = phone
        with open_file() as db:
            case = intake.open_case(db, failed)
            assert db.execute("SELECT test FROM cases WHERE id = ?", [case.id]).fetchone()["test"] == test
