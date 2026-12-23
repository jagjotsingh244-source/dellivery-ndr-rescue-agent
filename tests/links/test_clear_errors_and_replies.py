"""Clear errors + Approved replies: each reason for no has a true sentence of its own, or says that our team will look."""
import pytest

from app.decide.replies import SENTENCES, for_no
from app.tms_client.clear_errors import REASONS

# After a STOP we send nothing, and these two are our own problem, so the customer only hears that our team will look.
OUR_PROBLEM = {"no_answer", "no_such_shipment", "key_not_working", "unknown", "tms_did_something_else", "already_passed"}


@pytest.mark.parametrize("reason", {*REASONS.values(), *OUR_PROBLEM} - {"opted_out"})
def test_every_no_has_a_sentence(reason):
    name = for_no(reason)
    assert name in SENTENCES and (name == "not_confirmed") == (reason in OUR_PROBLEM)


def test_no_sentence_about_a_no_sounds_like_a_yes():
    for reason in {*REASONS.values(), *OUR_PROBLEM}:
        assert "booked" not in SENTENCES[for_no(reason)]["en"]
