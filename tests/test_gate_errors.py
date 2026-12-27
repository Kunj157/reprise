import importlib.util
import json
from pathlib import Path

FILE = Path(__file__).parent.parent / "experiments" / "gate_errors" / "report.py"
spec = importlib.util.spec_from_file_location("gate_errors_report", FILE)
assert spec and spec.loader
errors = importlib.util.module_from_spec(spec)
spec.loader.exec_module(errors)

RELEASES = [{"release": 1, "robot_radius": 0.22}, {"release": 2, "robot_radius": 0.32}]


def test_clear_releases_give_no_error() -> None:
    text, passed = errors.report(RELEASES, {1: [True] * 30, 2: [False] * 30})
    assert passed
    assert "| good | 3 | 3 | 0 | 0 | 5.0 |" in text
    assert "| faulty | 3 | 0 | 3 | 0 | 2.0 |" in text


def test_a_release_that_changes_its_mind_is_an_error() -> None:
    # In the first block, the release looks good. The other two blocks say that it is faulty.
    text, passed = errors.report(RELEASES, {1: [True] * 30, 2: [True] * 10 + [False] * 20})
    assert not passed
    assert "| A faulty release passes | 1 of 3 | 33.3% | 1 of 1 | 100.0% | 10% | FAIL |" in text


def test_missing_drives_fail_the_report() -> None:
    text, passed = errors.report(RELEASES, {1: [True] * 30, 2: [False] * 29})
    assert not passed
    assert "Releases without all drives: 2" in text


def test_the_upper_bound_is_exact() -> None:
    # The rule of three: no error in 30 cases still allows a rate of about 3 / 30.
    assert abs(errors.highest(0, 30) - 0.0950) < 0.001
    assert errors.highest(30, 30) == 1.0


def test_a_block_that_is_not_complete_removes_its_release(tmp_path: Path) -> None:
    for block, drives in ((1, 10), (2, 10), (3, 9)):
        (tmp_path / f"4-{block}.json").write_text(json.dumps([{"result": "succeeded"}] * drives))
    assert errors.read(tmp_path, 4) == []
    (tmp_path / "4-3.json").write_text(json.dumps([{"result": "aborted"}] * 10))
    assert errors.read(tmp_path, 4) == [True] * 20 + [False] * 10
