"""Save before sending + Mask before saving: a new address waits in our file only until the TMS has it."""
import time

from app.timeline.event_log import steps
from app.timeline.one_file import open_file
from app.write_back import save_first


def test_once_the_tms_has_the_address_it_is_gone_from_our_file(tms, jobs, tmp_path):
    assert save_first.send("c1", jobs["address"], time.monotonic() + 5).done
    assert tms.shipments["DLV1"]["address"]["line1"] == "7 Secret Lane"
    for file in tmp_path.glob("records.db*"):
        assert b"Secret Lane" not in file.read_bytes()
    with open_file() as db:
        assert "Secret" not in str(steps(db, "DLV1"))
