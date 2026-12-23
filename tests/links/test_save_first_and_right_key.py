"""Save before sending + Right key: after a restart, a judge's booking still goes out with the judge's key."""
from app.conversation import stages
from app.timeline.one_file import open_file
from app.tms_client.right_key import save_judge_key
from app.write_back import save_first
from tests.write_back.conftest import jobs, tms  # noqa: F401


def test_the_judges_key_survives_the_restart_and_is_never_shown(tms, jobs):  # noqa: F811
    with open_file() as db:
        save_judge_key(db, "c2", "judge-key")
    with open_file() as db:
        save_first.ticket_for(db, "c2", *save_first._as_write(jobs["morning"])[:2])  # saved, then the power went
    stages.after_restart(save_first.unfinished())
    assert tms.keys == {"Bearer judge-key"} and len(tms.bookings) == 1
    with open_file() as db:
        for table in ("events", "messages", "writes"):
            assert "judge-key" not in str([tuple(row) for row in db.execute(f"SELECT * FROM {table}")])
