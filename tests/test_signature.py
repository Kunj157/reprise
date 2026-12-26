import math
from pathlib import Path

import bags
import pytest

from reprise.geometry import Pose
from reprise.recording import RecordingError, read
from reprise.signature import DriveEnd, end_of

# The robot stands 1 m in front of the odometry origin, which lies at (2, 3) and is turned to the left.
LOCATED = (
    bags.transform("map", "odom", 2.0, 3.0, math.pi / 2),
    bags.transform("odom", "base_footprint", 1.0, 0.0),
)


def test_names_the_first_failed_step_and_its_place(tmp_path: Path) -> None:
    file = bags.write(
        tmp_path / "drive.mcap",
        [
            (1, bags.tf(*LOCATED)),
            (2, bags.step("ComputePathToPose", "SUCCESS")),
            (3, bags.step("ComputePathToPose", "FAILURE")),
            (4, bags.tf(bags.transform("odom", "base_footprint", 9.0, 0.0))),
            (5, bags.step("FollowPath", "FAILURE")),
            (6, bags.result("aborted")),
        ],
    )
    end = end_of(read(file))
    assert (end.result, end.failed_step) == ("aborted", "path search")
    assert end.place is not None
    assert end.place.distance(Pose(2.0, 4.0)) < 1e-9


def test_a_drive_can_recover_from_a_failure(tmp_path: Path) -> None:
    file = bags.write(
        tmp_path / "drive.mcap",
        [(1, bags.tf(*LOCATED)), (2, bags.step("FollowPath", "FAILURE")), (3, bags.result("succeeded"))],
    )
    end = end_of(read(file))
    assert end.reached_goal
    assert end.same_as(DriveEnd("succeeded"))


def test_refuses_a_recording_without_a_result(tmp_path: Path) -> None:
    file = bags.write(tmp_path / "drive.mcap", [(1, bags.tf(*LOCATED))])
    with pytest.raises(RecordingError, match="no result"):
        end_of(read(file))


def test_refuses_a_topic_that_only_a_simulator_has(tmp_path: Path) -> None:
    file = bags.write(tmp_path / "drive.mcap", [(1, ("/true_pose", {"data": "1 2"}))])
    with pytest.raises(RecordingError, match="/true_pose"):
        read(file)


BLOCKED = DriveEnd("aborted", "path search", Pose(1.0, 1.0))


@pytest.mark.parametrize(
    ("other", "same"),
    [
        (DriveEnd("aborted", "path search", Pose(1.0, 1.4)), True),
        (DriveEnd("aborted", "path search", Pose(1.0, 1.6)), False),
        (DriveEnd("aborted", "path following", Pose(1.0, 1.0)), False),
        (DriveEnd("aborted", "path search", None), False),
        (DriveEnd("succeeded"), False),
    ],
)
def test_compares_result_step_and_place(other: DriveEnd, same: bool) -> None:
    assert BLOCKED.same_as(other) is same
    assert other.same_as(BLOCKED) is same
