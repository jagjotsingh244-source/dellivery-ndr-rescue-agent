"""Hide personal data + Mask before saving: one set of rules, used with the right customer's details."""
import pytest

from app.intake.open_case import open_case
from app.timeline import mask_saved
from app.timeline.one_file import open_file
from app.understand.hide_personal_data import hide


@pytest.mark.parametrize("text", ["Riya here, 99999 99999", "Asha here, 99999 99999", "Flat 12, Hill Road, 400013", "yes, kal shaam"])
def test_each_chat_uses_its_own_customers_details(tms, text):
    riya, asha = tms.failures[0], tms.add("DLV2")
    riya["customer"]["name"], asha["customer"]["name"] = "Riya", "Asha"  # made up
    with open_file() as db:
        cases = {open_case(db, failed).id: failed for failed in (riya, asha)}
    for case, failed in cases.items():
        assert mask_saved.mask(case, text) == hide(text, failed)
    assert len({mask_saved.mask(case, "Riya and Asha") for case in cases}) == 2  # each hides its own name
