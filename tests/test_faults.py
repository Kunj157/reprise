import json
import math
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pytest

from reprise.drive import Drive, Jump, LateScan, load, write
from reprise.faults import jumps, late_scan
from reprise.geometry import Pose
from reprise.recording import Recording, Scan


def driving(seconds: float = 10.0) -> Recording:
    """A robot drives along x with 0.3 m/s. Its odometry begins 1 m beside the origin of the map."""
    recording = Recording(goal=Pose(6.0, 0.0), goal_time=0.0, result="aborted", result_time=seconds)
    recording.odom_in_map.add(-1.0, Pose(0.0, 1.0))
    for tick in range(int(seconds * 30)):
        recording.robot_in_odom.add(tick / 30, Pose(tick / 100, -1.0))
    return recording


def scans(recording: Recording, lateness: list[float]) -> None:
    for number, late in enumerate(lateness):
        time = number / 5
        recording.scans.append(Scan(time, time + late, np.array([1.0]), 0.0, 0.1, 20.0))
    recording.end = max(scan.arrival for scan in recording.scans) + 0.1


def test_a_jump_is_found_with_its_place_and_its_size() -> None:
    recording = driving()
    recording.odom_in_map.add(2.0, Pose(0.05, 1.0))  # a small correction is no jump
    recording.odom_in_map.add(5.0, Pose(0.05, 1.0).then(Pose(2.0, 1.5, 0.0)))
    [found] = jumps(recording)
    assert isinstance(found.fault, Jump)
    assert found.time == 5.0
    assert (found.fault.offset.x, found.fault.offset.y) == pytest.approx((2.0, 1.5))
    assert found.fault.at is not None
    assert found.fault.at.x == pytest.approx(1.5 + 0.05 + 0.3)


def test_the_way_of_a_jump_is_seen_from_the_robot() -> None:
    recording = driving()
    recording.robot_in_odom.poses = [Pose(p.x, p.y, math.pi / 2) for p in recording.robot_in_odom.poses]
    recording.odom_in_map.add(5.0, Pose(1.0, 1.0))
    [found] = jumps(recording)
    assert isinstance(found.fault, Jump)
    assert (found.fault.offset.x, found.fault.offset.y) == pytest.approx((0.0, -1.0), abs=1e-9)


def test_a_jump_outside_the_drive_does_not_count() -> None:
    recording = driving()
    recording.odom_in_map.add(-0.5, Pose(3.0, 1.0))
    recording.odom_in_map.add(10.5, Pose(0.0, 1.0))
    assert jumps(recording) == []


def test_late_scans_are_found_with_their_delay() -> None:
    recording = driving()
    scans(recording, [0.05] * 20 + [2.05] * 15)
    [found] = late_scan(recording)
    assert isinstance(found.fault, LateScan)
    assert found.fault.delay == pytest.approx(2.0)
    assert found.time == pytest.approx(4.0)


@pytest.mark.parametrize(
    "lateness",
    [
        [0.05] * 40,
        [0.05] * 20 + [0.9] * 4 + [0.05] * 16,
        [0.05, 0.25] * 20,
        [0.9] * 6 + [0.05] * 34,
        [2.0] * 3,
    ],
)
def test_normal_scans_are_no_fault(lateness: list[float]) -> None:
    recording = driving()
    scans(recording, lateness)
    assert late_scan(recording) == []


def test_one_scan_with_a_wrong_clock_does_not_change_the_delay() -> None:
    recording = driving()
    scans(recording, [1.4, 0.9, -0.15] + [0.02] * 17 + [1.52] * 15)
    [found] = late_scan(recording)
    assert isinstance(found.fault, LateScan)
    assert found.fault.delay == pytest.approx(1.5)


def test_two_late_scans_after_a_pause_are_enough() -> None:
    recording = driving(4.5)
    scans(recording, [0.05] * 20 + [0.95] * 2)
    [found] = late_scan(recording)
    assert isinstance(found.fault, LateScan)
    assert found.fault.delay == pytest.approx(0.9)


def test_a_silent_scanner_is_late_by_its_silence() -> None:
    recording = driving(5.0)
    scans(recording, [0.05] * 20)
    recording.end = 6.85
    [found] = late_scan(recording)
    assert isinstance(found.fault, LateScan)
    assert found.fault.delay == pytest.approx(3.0)
    assert found.time == pytest.approx(4.0)


def test_silence_after_the_result_is_no_fault() -> None:
    recording = driving(3.9)
    scans(recording, [0.05] * 20)
    recording.end = 6.0
    assert late_scan(recording) == []


def test_faults_survive_the_way_through_a_file(tmp_path: Path) -> None:
    place = Pose(1.0, 0.0)
    drive = Drive([], place, place, [], [Jump(Pose(1.0, 2.0, 0.5), place), LateScan(1.5, None)])
    (tmp_path / "drive.json").write_text(json.dumps(asdict(drive)))
    assert load(tmp_path / "drive.json") == drive


def test_only_a_drive_with_late_scans_uses_the_other_scanner(tmp_path: Path) -> None:
    place = Pose(1.0, 0.0)
    for name, faults in {"none": [], "jump": [Jump(place, None)], "late": [LateScan(1.0, None)]}.items():
        write(Drive([], place, place, [], [*faults]), tmp_path / name)
        scenario = (tmp_path / name / "drive.osc").read_text()
        assert ("late_scan.sdf" in scenario, "/scan_true@" in scenario) == ((name == "late"),) * 2
        assert (tmp_path / name / "faults.json").exists() == ("faults.py" in scenario) == bool(faults)
