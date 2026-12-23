"""Live list + Hand over: the clock starts when the agent can't go on by itself, and stops when a person or the customer solved it."""
from app.conversation import hand_over
from app.ops_console import live_list
from app.timeline.one_file import open_file


def top():
    with open_file() as db:
        return live_list.cases(db)["cases"][0]


def test_the_waiting_time_starts_when_the_agent_got_stuck_and_starts_again_next_time(customer, clock):
    riya = customer()
    clock.later(hours=5)
    riya.say("...")  # the AI is down
    stuck = clock.now
    clock.later(minutes=30)
    riya.say("...")
    assert top()["waiting_since"] == stuck.isoformat(timespec="seconds")
    hand_over.take(riya.id, "Ritu")
    hand_over.hand_back(riya.id)
    assert top()["waiting_since"] is None and not top()["needs_person"]
    clock.later(hours=1)
    riya.say("...")
    assert top()["waiting_since"] == clock.now.isoformat(timespec="seconds")


def test_every_reason_on_the_desks_list_has_plain_words(customer, tms, clock):
    from app.conversation import one_reminder
    customer(awb="SILENT")
    for _ in range(2):
        clock.later(hours=1)
        one_reminder.look()
    assert top()["status"] == "No reply after the reminder"
