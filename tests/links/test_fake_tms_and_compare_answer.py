"""Fake TMS + Compare the answer: an old ticket gets OK with the old slot. We notice, and use a new one."""
from app.write_back import right_order, save_first
from tests.write_back.conftest import jobs, tms, writes  # noqa: F401


def test_an_ok_with_the_old_slot_is_noticed_and_fixed(tms, jobs, monkeypatch):  # noqa: F811
    right_order.do("c1", [jobs["morning"]])
    old = writes()[0]["ticket"]
    real, sent = save_first.call, []

    def wrong_ticket_first(key, method, path, body, ticket, **more):
        sent.append(ticket)
        return real(key, method, path, body, old if len(sent) == 1 else ticket, **more)
    monkeypatch.setattr(save_first, "call", wrong_ticket_first)
    assert right_order.do("c1", [jobs["evening"]]).done
    assert len(sent) == 2 and tms.shipments["DLV1"]["next_attempt"]["slot"] == "evening"
