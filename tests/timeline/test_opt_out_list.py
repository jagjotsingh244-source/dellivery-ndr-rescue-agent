"""STOP list: after a STOP, the same customer never gets another message."""
from app.conversation import stages
from app.foundation.handover_shapes import Booking, Result
from app.intake.open_case import open_case
from app.timeline import opt_out_list
from app.timeline.event_log import steps
from app.timeline.one_file import open_file

RIYA, ASHA = "0000000001", "0000000002"  # made-up numbers


def chat(tms, awb, phone, started=True, **how):
    failed = tms.add(awb)
    failed["customer"]["phone"] = phone
    with open_file() as db:
        case = open_case(db, failed, **how).id
    if started:
        assert stages.start(case)
    return case


def said_by_us(case):
    with open_file() as db:
        return db.execute("SELECT COUNT(*) FROM messages WHERE case_id = ? AND who = 'agent'", [case]).fetchone()[0]


def test_after_stop_every_message_gets_silence(tms):
    case = chat(tms, "A", RIYA)
    assert [stages.reply(case, text) for text in ("STOP", "hello?", "yes")] == [[], [], []]
    assert said_by_us(case) == 1  # only the first message, from before the STOP
    assert tms.shipments["A"]["opted_out"] and tms.bookings == []


def test_a_real_customers_next_parcel_starts_no_chat(tms):
    stages.reply(chat(tms, "A", RIYA), "stop")
    next_parcel = chat(tms, "B", "+91 " + RIYA, started=False)  # the same phone, written another way
    assert stages.start(next_parcel) == [] and said_by_us(next_parcel) == 0
    assert chat(tms, "C", ASHA)  # another customer still gets a message


def test_a_chat_that_was_already_open_goes_silent_too(tms):
    first, second = chat(tms, "A", RIYA), chat(tms, "B", RIYA)
    stages.reply(first, "stop")
    assert stages.reply(second, "yes") == [] and tms.bookings == []


def test_a_stop_in_our_own_test_chat_blocks_only_that_shipment(tms):
    stages.reply(chat(tms, "A", RIYA, test=True), "stop")
    assert chat(tms, "B", RIYA, test=True)


def test_a_stop_sent_while_we_are_booking_keeps_us_silent(tms):
    case = chat(tms, "A", RIYA)

    def slow_booking(case_id, jobs):
        if isinstance(jobs[0], Booking):
            assert stages.reply(case_id, "stop", slow_booking) == []
        return Result(done=True)
    assert stages.reply(case, "yes", slow_booking) == []
    assert said_by_us(case) == 1


def test_we_stay_silent_even_when_the_tms_is_down(tms):
    case = chat(tms, "A", RIYA)
    tms.down = True
    assert stages.reply(case, "stop") == [] and stages.reply(case, "hello?") == []


def test_a_case_from_before_the_list_can_still_be_stopped(tms):
    case = chat(tms, "A", RIYA)
    with open_file() as db:
        db.execute("DELETE FROM stop_labels")
    assert stages.reply(case, "stop") == [] and stages.reply(case, "yes") == []


def test_the_phone_number_itself_is_never_in_the_file_or_the_timeline(tms, tmp_path):
    case = chat(tms, "A", RIYA)
    stages.reply(case, "stop")
    assert RIYA.encode() not in (tmp_path / "records.db").read_bytes()
    with open_file() as db:
        assert [s["what"] for s in steps(db, "A")][-3:] == ["read as stop", "sending stop messages", "done: stop messages"]


def test_a_customer_without_a_full_phone_number_is_known_by_the_shipment():
    def failed(awb, phone):
        return {"awb": awb, "customer": {"phone": phone}}
    assert opt_out_list.label(failed("A", None)) != opt_out_list.label(failed("B", None))
    assert opt_out_list.label(failed("A", "XXXXXX0001")) != opt_out_list.label(failed("B", "XXXXXX0001"))
