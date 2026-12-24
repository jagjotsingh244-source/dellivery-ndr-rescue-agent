"""Chat and timeline + Mask before saving: a saved chat never shows a full phone number or address, whoever wrote it."""
import json

from app.conversation import hand_over
from app.ops_console import chat_and_timeline
from app.timeline.one_file import open_file
from tests.conversation.read_back import HOME


def screen(chat):
    with open_file() as db:
        number = db.execute("SELECT rowid FROM cases WHERE id = ?", [chat.id]).fetchone()[0]
        return json.dumps(chat_and_timeline.show(db, number))


def test_the_customers_phone_and_new_address_are_covered(customer):
    riya = customer("ADDRESS_ISSUE")
    riya.say(f"{HOME}, call me on 0123456789", "new_address")
    assert "0123456789" not in screen(riya) and "Test Towers" not in screen(riya) and "560034" not in screen(riya)
    assert "[address]" in screen(riya)


def test_a_phone_number_that_the_desk_writes_is_covered_too(customer):
    riya = customer()
    hand_over.take(riya.id, "Ritu")
    hand_over.write(riya.id, "Ritu", "Call us on 0123456789")
    assert "0123456789" not in screen(riya) and "Call us on [number]" in screen(riya)
