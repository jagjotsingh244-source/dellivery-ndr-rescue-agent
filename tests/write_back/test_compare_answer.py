"""Compare the answer: OK only counts when the TMS saved what we asked for."""
import pytest

from app.foundation.handover_shapes import Prepaid, Return
from app.write_back import right_order, save_first
from app.write_back.compare_answer import did_it
from tests.write_back.save_first import writes


def test_only_the_slot_we_asked_for_counts(jobs):
    job = jobs["evening"]
    saved = {"awb": "DLV1", "next_attempt": {"date": job.day.isoformat(), "slot": "evening"}}
    assert did_it(job, saved)
    assert not did_it(jobs["morning"], saved)
    assert not did_it(job, {**saved, "awb": "OTHER"})


@pytest.mark.parametrize("answer", [None, [], {}, {"awb": "DLV1"}, {"awb": "DLV1", "next_attempt": None, "address": None}])
@pytest.mark.parametrize("name", ["evening", "address", "stop"])
def test_an_ok_that_shows_nothing_is_not_a_yes(jobs, name, answer):
    assert not did_it(jobs[name], answer)


def test_a_different_address_is_noticed(jobs):
    asked = jobs["address"].model_dump(exclude={"awb"})
    assert did_it(jobs["address"], {"awb": "DLV1", "address": asked})
    assert not did_it(jobs["address"], {"awb": "DLV1", "address": {**asked, "pincode": "560034"}})


def test_if_it_never_does_what_we_ask_a_person_gets_it(tms, jobs, monkeypatch):
    calls = []
    monkeypatch.setattr(save_first, "call", lambda *a, **k: calls.append(a) or {"awb": "DLV1", "next_attempt": None})
    result = right_order.do("c1", [jobs["evening"]])
    assert result.reason == "tms_did_something_else" and len(calls) == 2  # one new ticket, then stop
    assert [w["state"] for w in writes()] == ["gave_up", "gave_up"]


def test_prepaid_needs_the_link_and_a_return_needs_the_status():
    link = {"awb": "DLV1", "payment_mode": "PREPAID_PENDING", "payment_link": "https://pay/1"}
    assert did_it(Prepaid(awb="DLV1"), link)
    assert not did_it(Prepaid(awb="DLV1"), {**link, "payment_link": None})
    assert not did_it(Prepaid(awb="DLV1"), {**link, "payment_mode": "COD"})
    assert did_it(Return(awb="DLV1"), {"awb": "DLV1", "status": "RTO_CONFIRMED"})
    assert not did_it(Return(awb="DLV1"), {"awb": "DLV1", "status": "NDR"})
