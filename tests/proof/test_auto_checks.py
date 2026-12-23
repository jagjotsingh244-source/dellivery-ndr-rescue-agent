"""Checks on every commit: GitHub runs every test, and this one checks that the map matches the code."""
import re
from pathlib import Path

ROOT = Path(__file__).parents[2]
MECHANIC = re.compile(r'^    (\w+) = mechanic "[^"]+" \{\n      (#.+)$', re.M)
BUILT = {(box.stem, name) for box in (ROOT / "docs/map/boxes").glob("*.c4")
         for name, tags in MECHANIC.findall(box.read_text(encoding="utf-8")) if "#built" in tags}
# These are not a file in app/.
ELSEWHERE = {("foundation", "live_server"): "deploy/ndr-rescue.service",
             ("proof", "fake_tms"): "tests/proof/fake_tms.py",
             ("proof", "full_journey"): "tests/proof/test_full_journey.py",
             ("proof", "leak_test"): "tests/proof/test_leak_test.py",
             ("proof", "scores"): "tests/proof/scores.py",
             ("proof", "auto_checks"): ".github/workflows/checks.yml"}
# The full journey goes in through the judges' door, and the leak test plays chats through the hider and the mask.
# So they are their own shared tests.
SHARED_ALREADY = {("full_journey", "test_door"), ("leak_test", "hide_personal_data"), ("leak_test", "mask_saved")}


def test_everything_marked_built_has_its_code_and_its_test():
    assert len(BUILT) >= 28
    for box, name in BUILT:
        assert (ROOT / ELSEWHERE.get((box, name), f"app/{box}/{name}.py")).exists(), f"{box}.{name} has no code"
        assert (ROOT / f"tests/{box}/test_{name}.py").exists(), f"{box}.{name} has no test"


def test_all_code_is_on_the_map():
    for file in (ROOT / "app").glob("*/*.py"):
        if file.stem not in ("stand_in", "__init__"):
            assert (file.parent.name, file.stem) in BUILT, f"{file.name} is not marked built on the map"


def test_built_pairs_that_must_fit_are_tested_together():
    links = (ROOT / "docs/map/links.c4").read_text(encoding="utf-8")
    pairs = re.findall(r"rescue\.(\w+)\.(\w+) -\[fits\]-> rescue\.(\w+)\.(\w+)", links)
    assert len(pairs) > 40
    for box, name, other_box, other in pairs:
        if (name, other) not in SHARED_ALREADY and (box, name) in BUILT and (other_box, other) in BUILT:
            assert (ROOT / f"tests/links/test_{name}_and_{other}.py").exists(), f"{name} and {other} have no shared test"


def test_github_runs_all_of_it_on_every_push():
    checks = (ROOT / ".github/workflows/checks.yml").read_text()
    assert "\non: push\n" in checks and "python -m pytest\n" in checks and "validate docs/map" in checks
