"""One database file + Live server: a new release must not wipe the file."""
from pathlib import Path

SERVICE = (Path(__file__).parents[2] / "deploy/ndr-rescue.service").read_text()


def test_the_file_is_in_the_records_folder_not_with_the_code():
    assert "Environment=RECORDS_FILE=/var/lib/ndr-rescue/records.db" in SERVICE
    assert "ReadWritePaths=/var/lib/ndr-rescue\n" in SERVICE
    assert "WorkingDirectory=/opt/ndr-rescue\n" in SERVICE
