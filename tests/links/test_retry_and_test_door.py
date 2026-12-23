"""Try again + Judges' test door: we answer before their script is likely to stop waiting."""
from app.tms_client import retry

LIVE_LIMIT = retry.GIVE_UP_AFTER["live"]  # read before the tests shorten it


def test_the_real_limit_is_under_30_seconds():
    assert LIVE_LIMIT < 30


def test_when_the_tms_stays_down_the_door_still_answers(site, pretend_tms):
    pretend_tms.down = True
    assert site("/api/eval/conversations", {"awb": "DLV1", "tms_api_key": "judge-key"})[0] == 503
