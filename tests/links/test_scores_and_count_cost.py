"""Chat scores + Count the cost: every AI model is measured with the same meter."""
import pytest
from tests.proof import scores

from app.understand.count_cost import PRICES, rupees


@pytest.mark.parametrize("model", PRICES)
def test_a_score_costs_what_the_meter_says(model):
    def ask(text, question, now, name, count):
        count(name, 700, 30)
        return '{"wants": ["yes"]}'
    chats = [scores.one("en", "ok then", [{"yes"}]), scores.one("en", "fine", [{"yes"}])]
    assert scores.mark(chats, model, ask).rupees == pytest.approx(2 * rupees(model, 700, 30))
