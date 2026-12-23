"""Open a case: save what the chat needs to start. The facts come from the TMS, never from us.

The customer's name, phone and address stay in the TMS and in our memory, never in the file. We save
only a scrambled label of the phone, so a STOP also counts for their next parcel.
"""
import secrets
from datetime import datetime
from urllib.parse import quote

from app.foundation import india_clock
from app.foundation.handover_shapes import Case, Event
from app.timeline import event_log, mask_saved, opt_out_list
from app.tms_client.retry import call
from app.tms_client.right_key import save_judge_key


class NoSuchShipment(Exception):
    """The TMS has no failed delivery with this number."""


def read_failed_delivery(awb, key, give_up_at=None):
    """Asks for this one shipment only. Reading a whole list would use up the 30 calls a minute."""
    found = call(key, "GET", "/v1/ndr?awb=" + quote(awb, safe=""), give_up_at=give_up_at)["data"]
    for failed in reversed(found):  # the newest is last
        if failed["awb"] == awb:
            return failed
    raise NoSuchShipment("no failed delivery with this shipment number")


def open_case(db, failed, judge_key=None, test=False):
    case = Case(id=secrets.token_urlsafe(16),  # the chat's private link, too long to guess
                awb=failed["awb"], brand=failed["brand"], reason=failed["reason_code"],
                language=failed["customer"].get("preferred_language") or "en")
    failed_at = india_clock.in_india(datetime.fromisoformat(failed["attempted_at"])).isoformat()
    db.execute("INSERT INTO cases (id, awb, brand, reason, language, stage, opened_at, ndr_id, failed_at, test) "
               "VALUES (?, ?, ?, ?, ?, 'new', ?, ?, ?, ?)",
               [case.id, case.awb, case.brand, case.reason, case.language, india_clock.now().isoformat(),
                failed["ndr_id"], failed_at,
                "1" if test or judge_key or opt_out_list.shares_test_phone(failed) else None])
    opt_out_list.remember(db, case.id, opt_out_list.label(failed, judge_key, test))
    mask_saved.remember(case.id, failed)
    if judge_key:
        save_judge_key(db, case.id, judge_key)
    event_log.save(db, Event(awb=case.awb, box="intake", what="case opened", why=case.reason))
    return case
