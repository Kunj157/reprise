import json
from dataclasses import asdict
from pathlib import Path

import pytest

from reprise import gate
from reprise.drive import Box, Drive, Obstacle, load
from reprise.geometry import Pose
from reprise.signature import DriveEnd

BOX = Box(Pose(3.0, 0.0, 0.1), 0.3, 0.8)
DRIVE = Drive([BOX], Pose(0.0, 0.0), Pose(6.0, 0.0), [Obstacle(BOX, Pose(1.0, 0.0)), Obstacle(BOX, None)])
GOOD = DriveEnd("succeeded")
BAD = DriveEnd("aborted", "path search", Pose(1.0, 0.0))


def test_a_drive_survives_the_way_through_a_file(tmp_path: Path) -> None:
    (tmp_path / "drive.json").write_text(json.dumps(asdict(DRIVE)))
    assert load(tmp_path / "drive.json") == DRIVE


def test_one_failed_run_blocks_the_release() -> None:
    assert gate.Verdict("door", [GOOD, GOOD]).passed
    blocked = gate.Verdict("door", [GOOD, BAD, GOOD])
    assert not blocked.passed
    assert "| door | 2 of 3 | path search | BLOCKED |" in gate.table([blocked])


def test_an_empty_gate_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no scenario"):
        gate.check(tmp_path, tmp_path, tmp_path, "image", tmp_path, 1)
