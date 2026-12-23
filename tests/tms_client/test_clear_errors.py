"""Clear errors: every code becomes a reason. The replies are copied from the real TMS, 23 Dec."""
import pytest

from app.tms_client.clear_errors import reason
from app.tms_client.right_key import TmsSaidNo


@pytest.mark.parametrize("status, code, message, expected", [
    (422, "NOT_SERVICEABLE", "We do not deliver to this pincode", "pincode_not_served"),
    (422, "BAD_PINCODE", "pincode must be 6 digits", "pincode_wrong"),
    (422, "BAD_ADDRESS", "line1 is required", "address_incomplete"),
    (422, "BAD_DATE", "date must be between 2026-12-23 and 2026-12-26", "slot_not_allowed"),
    (422, "SUNDAY", "No deliveries on Sunday", "slot_not_allowed"),
    (422, "BAD_SLOT", "slot must be morning, afternoon or evening", "slot_not_allowed"),
    (409, "OPTED_OUT", "Customer opted out of messages", "opted_out"),
    (404, "NOT_FOUND", "No such shipment", "no_such_shipment"),
    (401, "UNAUTHORIZED", "Missing or invalid API key", "key_not_working"),
    (429, "RATE_LIMITED", "Too many requests", "no_answer"),
    (500, "INTERNAL", "Upstream timeout", "no_answer"),
    (422, "BAD_MODE", "Only prepaid is supported", "unknown"),  # we never send this, so it's our bug
])
def test_each_code_from_the_real_tms(status, code, message, expected):
    assert reason(TmsSaidNo(status, {"error": {"code": code, "message": message}})) == expected


@pytest.mark.parametrize("answer", [{}, [], None, {"error": "a web page"}, {"error": {}}, {"error": {"code": None}}])
def test_a_strange_answer_is_unknown_not_a_crash(answer):
    assert reason(TmsSaidNo(422, answer)) == "unknown"
    assert reason(TmsSaidNo(502, answer)) == "no_answer"


@pytest.mark.parametrize("problem", [TimeoutError(), ConnectionResetError()])
def test_silence_is_no_answer(problem):
    assert reason(problem) == "no_answer"
