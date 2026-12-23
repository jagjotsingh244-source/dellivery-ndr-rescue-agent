"""Light up the path + Every step, in order: the box name on each step decides which box is lit."""
from typing import get_args

from app.foundation.handover_shapes import Box, Event
from app.ops_console import light_the_path
from app.timeline import event_log
from app.timeline.one_file import open_file


def boxes(db, awb="DLV9"):
    number = db.execute("SELECT MAX(rowid) FROM cases WHERE awb = ?", [awb]).fetchone()[0]
    return {box["box"]: box for box in light_the_path.path(db, number)["boxes"]}


def test_every_box_name_a_step_can_have_is_on_the_picture():
    assert set(get_args(Box)) - {"timeline", "ops_console"} == {box for box, _ in light_the_path.BOXES}


def test_a_step_lights_its_box_and_its_words_are_shown(customer):
    customer()
    with open_file() as db:
        assert boxes(db)["decide"]["steps"] == 0
        event_log.save(db, Event(awb="DLV9", box="decide", what="slot refused", why="sunday"))
        assert (boxes(db)["decide"]["steps"], boxes(db)["decide"]["last"]) == (1, "slot refused: sunday")


def test_steps_of_an_earlier_case_of_the_same_parcel_are_not_mixed_in(customer, clock):
    customer().say("yes", "yes")
    clock.later(days=1)
    customer()
    with open_file() as db:
        assert boxes(db)["write_back"]["steps"] == 0 and boxes(db)["intake"]["steps"] == 1
