"""Read the address + Pincode check: the pincode our reader finds is checked before the customer confirms anything."""
import pytest

from app.decide.pincode_first import look, step

HOUSE = "Flat 12, Test Towers, near City Bank"


@pytest.mark.parametrize("pincode, problem, asks", [
    ("560034", None, "confirm_address"), ("560 034", None, "confirm_address"), ("५६००३४", None, "confirm_address"),
    ("999999", "pincode_not_served", "pincode"), ("56003", "pincode_wrong", "pincode"), ("5600345", "pincode_wrong", "pincode"),
    ("012345", "pincode_wrong", "pincode")])
def test_however_it_is_written(customer, pincode, problem, asks):
    draft = look(customer("ADDRESS_ISSUE").case(), f"{HOUSE}, pincode {pincode}", "address", {"new_address"})
    assert draft.problem == problem and step("address", {"new_address"}, draft).ask == asks


def test_the_newest_pincode_is_the_one_we_check(customer):
    case = customer("ADDRESS_ISSUE").case()
    look(case, f"{HOUSE}, 999999", "address", {"new_address"})
    assert look(case, "sorry, 560034", "pincode", {"unclear"}).found.pincode == "560034"
    assert look(case, "no, it is 999999", "confirm_address", {"no", "new_address"}).found.pincode is None
