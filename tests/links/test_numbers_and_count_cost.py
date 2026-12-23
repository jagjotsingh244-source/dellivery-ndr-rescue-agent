"""The desk's numbers + Count the cost: rupees per rescue pays for every chat, also the ones that were not rescued."""
import pytest

from app.timeline import numbers
from app.timeline.one_file import open_file
from app.understand import count_cost


def test_chats_that_failed_also_cost_money(customer):
    rescued, silent = customer(awb="DLV5"), customer(awb="DLV6")
    rescued.say("yes", "yes")
    with open_file() as db:
        for chat in (rescued, silent):
            count_cost.add(db, chat.id, "gemini-3.1-flash-lite", 1_000_000, 0)  # Rs 25 each
        assert numbers.count(db)["real"]["rupees_per_rescue"] == pytest.approx(50)


def test_money_spent_without_a_rescue_is_never_shown_as_free(customer):
    with open_file() as db:
        count_cost.add(db, customer().id, "gemini-3.1-flash-lite", 1000, 10)
        assert numbers.count(db)["real"]["rupees_per_rescue"] is None
