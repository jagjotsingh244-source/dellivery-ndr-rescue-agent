"""Ask the AI + India clock: "kal" is counted from the day in India, also just after midnight."""
import json
from datetime import datetime, timezone

from app.foundation import india_clock
from app.understand import ask_ai


def test_just_after_midnight_in_india_tomorrow_is_the_right_day():
    sent = []
    now = india_clock.in_india(datetime(2026, 12, 23, 19, 0, tzinfo=timezone.utc))  # 00:30 on the 24th in India

    def google(model, body):
        sent.append(json.loads(body["contents"][0]["parts"][0]["text"])["calendar"])
        return {"candidates": [{"content": {"parts": [{"text": "{}"}]}, "finishReason": "STOP"}]}
    ask_ai.ask("kal aana", "", now, "gemini-3.1-flash-lite", lambda *_: None, google)
    assert sent[0][:2] == ["2026-12-24 Thursday (today)", "2026-12-25 Friday (tomorrow)"]
