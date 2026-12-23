"""A fix still needs a slot + Right order: whatever order the jobs come in, the fix goes to the TMS before the slot."""
from itertools import permutations

import pytest

from app.foundation.handover_shapes import Prepaid
from app.write_back import right_order
from tests.write_back.save_first import writes


@pytest.mark.parametrize("said", list(permutations(["address", "prepaid", "evening"])))
def test_the_fix_comes_first(tms, jobs, said):
    jobs["prepaid"] = Prepaid(awb="DLV1")
    result = right_order.do("c1", [jobs[name] for name in said])
    assert [w["action"] for w in writes()] == ["address", "payment-mode", "reattempt"]
    shipment = tms.shipments["DLV1"]
    assert result.done and result.link == shipment["payment_link"] and shipment["next_attempt"]["slot"] == "evening"
