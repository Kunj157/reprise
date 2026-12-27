import math

import pytest
from test_rebuild import block, drive_past

from reprise.geometry import Pose
from reprise.recording import Recording, StepChange
from reprise.triage import Kind, examine, name_of


def failed(recording: Recording, step: str = "ComputePathToPose", at: float = 7.0) -> Recording:
    recording.steps.append(StepChange(at, step, "FAILURE"))
    recording.result, recording.result_time = "aborted", at + 1
    return recording


def test_a_box_on_the_way_explains_a_missing_path() -> None:
    finding = examine(failed(drive_past(block(2.925, -0.4, 3.225, 0.8))))
    assert finding.kind is Kind.BLOCKED
    assert "a box of 0.3 m x 1.2 m" in finding.reason


def test_a_box_does_not_explain_another_failed_step() -> None:
    assert examine(failed(drive_past(block(2.925, -0.4, 3.225, 0.8)), "FollowPath")).kind is Kind.UNKNOWN


def test_a_missing_path_without_a_box_stays_unknown() -> None:
    finding = examine(failed(drive_past(None)))
    assert (finding.kind, finding.reason) == (
        Kind.UNKNOWN,
        "First failure: path search. No rule explains it.",
    )


@pytest.mark.parametrize(("jump_at", "kind"), [(4.0, Kind.JUMP), (7.5, Kind.UNKNOWN)])
def test_a_jump_counts_only_before_the_failure(jump_at: float, kind: Kind) -> None:
    recording = failed(drive_past(None))
    recording.odom_in_map.add(jump_at, Pose(0.0, 2.0, math.pi / 2))
    finding = examine(recording)
    assert finding.kind is kind
    if kind is Kind.JUMP:
        assert finding.place is not None
        assert finding.place.x == pytest.approx(1.0, abs=0.1)


def test_a_drive_that_reached_its_goal_is_no_failure() -> None:
    recording = drive_past(None)
    recording.result = "succeeded"
    assert examine(recording).kind is Kind.NONE
    recording.result = "canceled"
    assert examine(recording).kind is Kind.UNKNOWN


def test_the_name_of_a_map_depends_on_its_cells() -> None:
    first, second = drive_past(None).grid, drive_past(None).grid
    assert first and second
    assert name_of(first) == name_of(second)
    second.cells[5, 5] = 100
    assert name_of(first) != name_of(second)
