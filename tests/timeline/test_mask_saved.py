"""Mask before saving: our records never hold a customer's phone, name or address. All details are made up."""
import pytest

from app.conversation import stages
from app.intake.open_case import open_case
from app.timeline import mask_saved
from app.timeline.one_file import open_file

TEXT = "I'm Riya, call 99999 99999, Flat 12, Rose Apartments, near City Mall, 400013. Come tomorrow evening."
SAFE = "I'm [name], call [number], [address], near [address], [number]. Come tomorrow evening."


@pytest.fixture
def riya(tms):
    failed = tms.failures[0]
    failed["customer"].update(name="Riya Kapoor", phone="9999999999")
    with open_file() as db:
        case = open_case(db, failed).id
    stages.start(case)
    return case


def saved(case):
    with open_file() as db:
        return [m["text"] for m in db.execute("SELECT text FROM messages WHERE case_id = ? AND who = 'customer'", [case])]


def test_the_message_is_saved_with_the_private_parts_covered(riya):
    stages.reply(riya, TEXT)
    assert saved(riya) == [SAFE]


def test_what_reads_the_message_gets_the_covered_text_too(riya, monkeypatch):
    got, real = [], stages.understand.read
    monkeypatch.setattr(stages.understand, "read", lambda case, text, asked: got.append(text) or real(case, text, asked))
    stages.reply(riya, TEXT)
    assert got == [SAFE]


def test_the_customers_details_are_in_memory_only(riya, tmp_path):
    for file in tmp_path.glob("records.db*"):
        for detail in (b"Riya", b"Kapoor", b"9999999999", b"Test Road"):
            assert detail not in file.read_bytes()


def test_after_a_restart_we_ask_the_tms_for_the_details_again(riya):
    mask_saved._known.clear()  # a restart empties the memory
    stages.reply(riya, "Riya Kapoor here")
    assert saved(riya) == ["[name] here"]


def test_if_the_tms_is_down_after_a_restart_only_safe_words_are_kept(riya, tms, monkeypatch):
    monkeypatch.setattr(mask_saved, "WAIT", 0.2)
    mask_saved._known.clear()
    tms.down = True
    assert "is no longer available" not in stages.reply(riya, "Riya here, come tomorrow evening to 12 Rose Street")[0]
    assert saved(riya) == ["[hidden] tomorrow evening [hidden]"]
    tms.down = False
    assert "is booked for" in stages.reply(riya, "yes")[0]
