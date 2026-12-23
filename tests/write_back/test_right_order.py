"""Right order: address, then slot, then STOP, however the customer said it."""
from itertools import permutations

import pytest

from app.foundation.handover_shapes import Return
from app.write_back import right_order
from tests.write_back.save_first import writes


@pytest.mark.parametrize("said", list(permutations(["address", "evening", "stop"])))
def test_all_three_get_done_in_any_order_they_are_said(tms, jobs, said):
    assert right_order.do("c1", [jobs[name] for name in said]).done
    assert [w["action"] for w in writes()] == ["address", "reattempt", "opt-out"]
    shipment = tms.shipments["DLV1"]
    assert shipment["next_attempt"]["slot"] == "evening" and shipment["opted_out"]


def test_no_delivery_is_booked_when_the_new_address_is_refused(tms, jobs):
    result = right_order.do("c1", [jobs["evening"], jobs["far_address"]])
    assert result.reason == "pincode_not_served" and tms.bookings == []


def test_stop_goes_through_even_when_the_booking_does_not(tms, jobs):
    result = right_order.do("c1", [jobs["stop"], jobs["evening"], jobs["far_address"]])
    assert not result.done and tms.shipments["DLV1"]["opted_out"]


def test_a_return_is_never_sent_with_a_booking(tms, jobs):
    """The TMS would accept both, and a courier would drive to a parcel that is going back."""
    assert right_order.do("c1", [jobs["evening"], Return(awb="DLV1"), jobs["stop"]]).done
    assert [w["action"] for w in writes()] == ["rto", "opt-out"] and tms.bookings == []
