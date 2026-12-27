import json
from collections.abc import Callable
from dataclasses import asdict
from itertools import product
from pathlib import Path

import pytest

from reprise import gate
from reprise.drive import Box, Drive, Obstacle, load
from reprise.evidence import Decision, Rule
from reprise.geometry import Pose
from reprise.signature import DriveEnd
from reprise.simulation import SimulationError

BOX = Box(Pose(3.0, 0.0, 0.1), 0.3, 0.8)
DRIVE = Drive([BOX], Pose(0.0, 0.0), Pose(6.0, 0.0), [Obstacle(BOX, Pose(1.0, 0.0)), Obstacle(BOX, None)])
GOOD = DriveEnd("succeeded")
BAD = DriveEnd("aborted", "path search", Pose(1.0, 0.0))


def test_a_drive_survives_the_way_through_a_file(tmp_path: Path) -> None:
    (tmp_path / "drive.json").write_text(json.dumps(asdict(DRIVE)))
    assert load(tmp_path / "drive.json") == DRIVE


def runner(ends: list[DriveEnd | None]) -> Callable[[Drive], DriveEnd]:
    """Give these ends one after the other. None is a simulation that broke."""
    left = iter(ends)

    def run(_: Drive) -> DriveEnd:
        end = next(left)
        if end is None:
            raise SimulationError
        return end

    return run


@pytest.mark.parametrize(
    ("ends", "drives", "decision"),
    [
        ([GOOD] * 10, 5, Decision.PASS),
        ([BAD] * 10, 2, Decision.BLOCKED),
        ([GOOD, BAD, GOOD, BAD], 4, Decision.BLOCKED),
        # One early failure needs nine goals, and the last drive still counts.
        ([BAD, *[GOOD] * 9], 10, Decision.PASS),
        ([*[GOOD] * 4, BAD, BAD, *[GOOD] * 4], 10, Decision.UNDECIDED),
    ],
)
def test_the_gate_stops_when_the_drives_decide(ends: list[DriveEnd], drives: int, decision: Decision) -> None:
    verdict = gate.judge("door", DRIVE, runner([*ends]), Rule())
    assert (len(verdict.ends), verdict.decision) == (drives, decision)


def test_a_broken_simulation_is_no_evidence() -> None:
    verdict = gate.judge("door", DRIVE, runner([GOOD, None]), Rule())
    assert verdict.decision is Decision.UNDECIDED
    assert "| door | 1 of 1 |  | not enough evidence, the simulation broke |" in gate.table([verdict])


def test_a_measurement_does_not_stop_early() -> None:
    verdict = gate.judge("door", DRIVE, runner([BAD] * 6), Rule(), runs=6)
    assert "| door | 0 of 6 | path search | BLOCKED |" in gate.table([verdict])


def test_a_release_passes_only_if_all_scenarios_pass() -> None:
    good, blocked, open_ = (gate.Verdict("door", [], decision) for decision in Decision)
    assert gate.overall([good, good]) is Decision.PASS
    assert gate.overall([good, open_]) is Decision.UNDECIDED
    assert gate.overall([open_, good, blocked]) is Decision.BLOCKED


def test_the_exact_chances_agree_with_all_orders() -> None:
    rule, share = Rule(), 0.9
    counted = dict.fromkeys(Decision, 0.0)
    for order in product((True, False), repeat=rule.most):
        ends = [GOOD if goal else BAD for goal in order]
        goals = sum(order)
        counted[gate.judge("door", DRIVE, runner([*ends]), rule).decision] += share**goals * (1 - share) ** (
            rule.most - goals
        )
    assert rule.chances(share) == pytest.approx(counted)


def test_the_rule_keeps_its_errors_small() -> None:
    rule = Rule()
    assert rule.chances(rule.good)[Decision.BLOCKED] < rule.error
    assert rule.chances(rule.bad)[Decision.PASS] < rule.error


def test_an_empty_gate_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no scenario"):
        gate.check(tmp_path, tmp_path, tmp_path, "image", tmp_path, Rule())


def test_a_wrong_name_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="does not hold dor"):
        gate.check(tmp_path, tmp_path, tmp_path, "image", tmp_path, Rule(), only=["dor"])
