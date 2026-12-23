"""One reminder + STOP list: a STOP in one chat also stops the reminder in that customer's other chats."""
from app.conversation import one_reminder


def test_no_reminder_after_a_stop_in_another_chat(customer, clock, tms):
    first, second, neighbour = customer(awb="DLV5"), customer(awb="DLV6"), customer(awb="DLV7")
    first.say("STOP")  # each of these is known by its shipment, because the fake TMS gives no real phone
    clock.later(hours=1)
    one_reminder.look()
    assert [len(chat.saved()) for chat in (first, second, neighbour)] == [1, 2, 2]


def test_two_parcels_with_the_same_phone(customer, clock, tms):
    for awb in ("DLV5", "DLV6"):
        tms.add(awb)["customer"]["phone"] = "0123456789"
    first, second = customer(awb="DLV5"), customer(awb="DLV6")
    first.say("STOP")
    clock.later(hours=1)
    one_reminder.look()
    assert len(first.saved()) == len(second.saved()) == 1
