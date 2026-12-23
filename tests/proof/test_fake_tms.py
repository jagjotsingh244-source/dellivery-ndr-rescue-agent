"""Fake TMS: asks the fake the same questions as the real one, and expects the same answers.

As a test, it checks the fake. To check the real sandbox, with a new throwaway key:
    python -m tests.proof.test_fake_tms
"""
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

import pytest

from tests.proof.fake_tms import FakeTms, serve

REAL = "https://d2fx6o52qv8n2b.cloudfront.net"
LIST = {"data", "page", "per_page", "total", "next_page"}
FAILURE = {"ndr_id", "awb", "brand", "reason_code", "courier_remark", "attempt_no", "attempted_at",
           "payment_mode", "cod_amount", "customer", "address", "items"}
SHIPMENT = {"awb", "status", "next_attempt", "address", "payment_mode", "payment_link", "opted_out"}


def same_as_the_real_one(base, key):
    def ask(method, path, body=None, ticket=None, key=key):
        headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "ndr-rescue"}
        if ticket:
            headers["Idempotency-Key"] = ticket
        for _ in range(6):
            request = urllib.request.Request(base + path, None if body is None else json.dumps(body).encode(),
                                             headers, method=method)
            try:
                with urllib.request.urlopen(request, timeout=20) as r:
                    return r.status, json.load(r)
            except urllib.error.HTTPError as r:
                if r.code == 429:
                    time.sleep(int(r.headers["Retry-After"]))
                    continue
                if r.code < 500:
                    return r.code, json.load(r)["error"]["code"]
                time.sleep(0.5)
        raise SystemExit("the TMS keeps failing")

    fresh = {"reason_code": "ADDRESS_ISSUE", "language": "en", "customer_name": "Test"}
    status, failure = ask("POST", "/v1/sandbox/ndr", fresh)
    assert status == 201 and set(failure) >= FAILURE
    awb, shipment = failure["awb"], "/v1/shipments/" + failure["awb"]
    status, page = ask("GET", "/v1/ndr?awb=" + awb)
    assert set(page) >= LIST and [f["awb"] for f in page["data"]] == [awb] and page["next_page"] is None

    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
    day = next(d for d in (today + timedelta(days=n) for n in (1, 2)) if d.weekday() != 6).isoformat()
    far = (today + timedelta(days=9)).isoformat()
    good = {"line1": "1 Test Road", "landmark": "Park", "city": "Mumbai", "pincode": "400013"}
    book, address = shipment + "/reattempt", shipment + "/address"
    assert ask("GET", "/v1/ndr?awb=" + awb, key="bad") == (401, "UNAUTHORIZED")
    assert ask("GET", "/v1/shipments/NOPE") == (404, "NOT_FOUND")
    assert ask("POST", book, {"date": far, "slot": "morning"}, "t1") == (422, "BAD_DATE")
    for sunday in (d for d in (today + timedelta(days=n) for n in range(4)) if d.weekday() == 6):
        assert ask("POST", book, {"date": sunday.isoformat(), "slot": "morning"}, "t0") == (422, "SUNDAY")
    assert ask("POST", book, {"date": day, "slot": "night"}, "t2") == (422, "BAD_SLOT")
    assert ask("POST", address, {"pincode": "400013"}, "t3") == (422, "BAD_ADDRESS")
    assert ask("POST", address, {**good, "pincode": "56003"}, "t4") == (422, "BAD_PINCODE")
    assert ask("POST", address, {**good, "pincode": "999999"}, "t5") == (422, "NOT_SERVICEABLE")
    assert ask("GET", "/v1/pincodes/999999")[1] == {"pincode": "999999", "valid": True, "serviceable": False}

    def booked():
        steps = ask("GET", shipment)[1]["timeline"]
        return len([s for s in steps if s["event"] == "REATTEMPT_SCHEDULED"])
    status, answer = ask("POST", book, {"date": day, "slot": "morning"}, "t6")
    assert status == 200 and set(answer) >= SHIPMENT and answer["status"] == "REATTEMPT_SCHEDULED"
    # The trap: the same ticket with a new slot says OK, but keeps the old slot.
    status, answer = ask("POST", book, {"date": day, "slot": "evening"}, "t6")
    assert status == 200 and answer["next_attempt"] == {"date": day, "slot": "morning"} and booked() == 1
    status, answer = ask("POST", book, {"date": day, "slot": "evening"}, "t7")
    assert answer["next_attempt"] == {"date": day, "slot": "evening"} and booked() == 2
    assert ask("POST", shipment + "/opt-out", {}, "t8")[1]["opted_out"] is True
    assert ask("POST", book, {"date": day, "slot": "morning"}, "t9") == (409, "OPTED_OUT")

    def new_shipment(reason):
        return "/v1/shipments/" + ask("POST", "/v1/sandbox/ndr", {**fresh, "reason_code": reason})[1]["awb"]
    # The trap: a switch to prepaid or a new address leaves the case open, with no delivery date.
    unpaid = new_shipment("COD_NOT_READY")
    status, answer = ask("POST", unpaid + "/payment-mode", {"mode": "prepaid"}, "t10")
    assert status == 200 and answer["payment_mode"] == "PREPAID_PENDING" and answer["payment_link"].startswith("https://")
    assert (answer["status"], answer["next_attempt"]) == ("NDR", None)
    status, answer = ask("POST", unpaid + "/address", good, "t11")
    assert status == 200 and (answer["status"], answer["next_attempt"]) == ("NDR", None)
    # The trap: after a return it still accepts a booking, so our own code has to refuse it.
    refused = new_shipment("CUSTOMER_REFUSED")
    status, answer = ask("POST", refused + "/rto", {"reason": "customer refused"}, "t12")
    assert status == 200 and (answer["status"], answer["next_attempt"]) == ("RTO_CONFIRMED", None)
    assert ask("POST", refused + "/reattempt", {"date": day, "slot": "morning"}, "t13")[1]["status"] == "REATTEMPT_SCHEDULED"
    assert ask("POST", refused + "/rto", {"reason": "customer refused"}, "t12")[1]["status"] == "RTO_CONFIRMED"  # the old answer
    assert [step["event"] for step in ask("GET", refused)[1]["timeline"]][-2:] == ["RTO_CONFIRMED", "REATTEMPT_SCHEDULED"]


@pytest.fixture
def fake():
    tms = FakeTms()
    server = serve(tms)
    tms.url = f"http://127.0.0.1:{server.server_port}"
    yield tms
    server.shutdown()
    server.server_close()


def test_the_fake_answers_like_the_real_one(fake):
    same_as_the_real_one(fake.url, "k")


def test_the_31st_call_in_a_minute_is_refused_and_says_how_long_to_wait():
    tms = FakeTms()
    answers = [tms.answer("GET", "/v1/pincodes/400013", "k", None, {}) for _ in range(31)]
    assert [a[0] for a in answers] == [200] * 30 + [429]
    assert 1 <= int(answers[-1][2]["Retry-After"]) <= 61


def test_a_lost_answer_still_did_the_work():
    tms = FakeTms()
    tms.add("A")
    tms.lost = 1
    day = datetime.now(timezone(timedelta(hours=5, minutes=30))).date() + timedelta(days=1)
    day += timedelta(days=day.weekday() == 6)
    answer = tms.answer("POST", "/v1/shipments/A/reattempt", "k", "t", {"date": day.isoformat(), "slot": "morning"})
    assert (answer is None or answer[0] == 500) and len(tms.bookings) == 1


if __name__ == "__main__":
    request = urllib.request.Request(REAL + "/v1/sandbox/tenants", b'{"name": "ndr-rescue"}',
                                     {"Content-Type": "application/json", "User-Agent": "ndr-rescue"})
    same_as_the_real_one(REAL, json.load(urllib.request.urlopen(request, timeout=30))["api_key"])
    print("The real TMS still answers like our fake.")
