"""Light up the path: only boxes that really did something for this case are lit."""
import json

from app.ops_console import light_the_path
from app.timeline.one_file import open_file


def lit(awb=None):
    with open_file() as db:
        number = db.execute("SELECT rowid FROM cases WHERE awb = ? ORDER BY rowid DESC", [awb or "DLV9"]).fetchone()[0]
        return {box["box"]: box["steps"] for box in light_the_path.path(db, number)["boxes"] if box["steps"]}


def test_before_the_customer_answers_only_the_first_boxes_are_lit(customer):
    customer()
    assert set(lit()) == {"intake", "conversation"}


def test_a_yes_goes_all_the_way_to_the_tms(customer):
    customer().say("yes", "yes")
    assert set(lit()) == {"intake", "channels", "conversation", "understand", "decide", "write_back", "tms_client"}


def test_a_message_the_ai_could_not_read_shows_where_it_ended(customer):
    customer().say("...")
    assert "decide" not in lit() and "write_back" not in lit() and lit()["channels"] == 1


def test_a_retry_is_counted_in_the_tms_box(customer, tms):
    riya = customer()
    tms.down = True
    riya.say("yes", "yes")
    tms.down = False
    riya.say("yes", "yes")
    assert lit()["tms_client"] == 2


def test_the_page_shows_the_path_and_no_private_link(site):
    link = site("/test-chat", {})[2]
    number = json.loads(site("/desk/cases")[1])["cases"][0]["number"]
    status, page, _ = site(f"/desk/{number}/path")
    assert status == 200 and "<title>" in page
    status, answer, _ = site(f"/desk/{number}/path/boxes")
    assert status == 200 and json.loads(answer)["awb"].startswith("DLVF") and link.split("/")[2] not in answer


def test_a_case_that_does_not_exist(site):
    assert site("/desk/999/path")[0] == site("/desk/999/path/boxes")[0] == 404
    assert site("/desk/abc/path")[0] == 422
