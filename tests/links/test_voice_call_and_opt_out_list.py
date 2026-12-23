"""Voice call + STOP list: no call after a STOP, also when they said it in another chat."""
from app.channels import voice_call
from app.conversation import one_reminder


def test_no_ring_and_no_words_after_a_stop_in_another_chat(customer, clock):
    first, second = customer(), customer()  # the same shipment, so the same customer
    clock.later(hours=1)
    one_reminder.look()
    clock.later(minutes=30)
    assert voice_call.rings(second.id)
    first.say("STOP")
    assert not voice_call.rings(second.id)
    assert voice_call.talk(second.id)["say"] == "" and not voice_call.talk(second.id)["listen"]
