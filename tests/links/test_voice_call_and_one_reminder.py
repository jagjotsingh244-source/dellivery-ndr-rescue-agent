"""Voice call + One reminder: it rings only when the reminder got no reply, and before the desk gets the case."""
from app.channels import voice_call
from app.conversation import hand_over, one_reminder
from app.timeline.one_file import open_file


def remind(clock):
    clock.later(hours=1)
    one_reminder.look()


def test_message_then_reminder_then_a_call_then_the_desk(customer, clock):
    riya = customer()
    assert not voice_call.rings(riya.id)
    remind(clock)
    assert not voice_call.rings(riya.id)  # they get half an hour to answer the reminder
    clock.later(minutes=30)
    assert voice_call.rings(riya.id)
    clock.later(minutes=30)
    one_reminder.look()
    assert not voice_call.rings(riya.id)
    with open_file() as db:
        assert hand_over.waiting(db) == {riya.id: "no reply after the reminder"}


def test_no_call_when_they_answered_the_reminder(customer, clock):
    riya = customer()
    remind(clock)
    riya.say("what?", "unclear")
    clock.later(minutes=30)
    assert not voice_call.rings(riya.id)


def test_no_call_at_night(customer, clock):
    riya = customer()
    clock.now = clock.now.replace(hour=20, minute=45)
    one_reminder.look()
    clock.later(minutes=30)
    assert riya.case()["reminded_at"] and not voice_call.rings(riya.id)


def test_no_call_when_a_person_has_the_chat_or_when_we_need_the_address(customer, clock):
    riya, home = customer(), customer("ADDRESS_ISSUE", awb="DLV8")
    remind(clock)
    clock.later(minutes=30)
    assert not voice_call.rings(home.id)  # an address must not be said on the call
    hand_over.take(riya.id, "Ritu")
    assert not voice_call.rings(riya.id)
