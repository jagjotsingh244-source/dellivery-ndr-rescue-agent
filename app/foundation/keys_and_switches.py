"""Keys and switches: the secrets and on/off decisions the agent gets when it starts.

They live in a private file on the server (/etc/ndr-rescue/settings.env), never in the code.
If one is missing, the agent refuses to start and says which.
"""
import os
import re
from dataclasses import dataclass, field


@dataclass(frozen=True)  # frozen: the agent can use these, but never change them
class Settings:
    tms_key: str = field(repr=False)  # left out whenever the settings are printed
    test_door_open: bool
    timer_on: bool
    ai_model: str = "gemini-3.1-flash-lite"  # the cheapest first. A stronger one is one line in the settings file
    ai_daily_rupees: float = 500  # at this much in one day we stop asking the AI, and a person takes over
    shared_test_phone: str = field(default="", repr=False)  # the one phone all fresh TMS test shipments have


def read_settings(env=os.environ):
    key = env.get("TMS_API_KEY", "").strip()
    if not key:
        raise SystemExit("The TMS key is missing. Add TMS_API_KEY to the settings file.")
    switch = env.get("TEST_DOOR", "").strip().lower()
    if switch not in ("on", "off"):
        raise SystemExit("TEST_DOOR must be on or off. Fix it in the settings file.")
    timer = env.get("TIMER", "").strip().lower() or "on"  # normally on. The tests turn it off.
    if timer not in ("on", "off"):
        raise SystemExit("TIMER must be on or off. Fix it in the settings file.")
    try:
        limit = float(env.get("AI_DAILY_RUPEES", "").strip() or Settings.ai_daily_rupees)
    except ValueError:
        limit = -1
    if not 0 <= limit < 100_000:  # also refuses "nan" and "inf", which would mean no limit at all
        raise SystemExit("AI_DAILY_RUPEES must be a number of rupees. Fix it in the settings file.")
    return Settings(tms_key=key, ai_daily_rupees=limit, ai_model=env.get("AI_MODEL", "").strip() or Settings.ai_model, test_door_open=switch == "on", timer_on=timer == "on",
                    shared_test_phone=re.sub(r"\D", "", env.get("SHARED_TEST_PHONE", ""))[-10:])
