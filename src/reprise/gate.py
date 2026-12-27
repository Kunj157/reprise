"""Drive all stored scenarios with a new release of the robot, and say if the release may go out."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from reprise.drive import Drive, load
from reprise.evidence import Decision, Rule
from reprise.signature import DriveEnd
from reprise.simulation import SimulationError, Simulator


@dataclass(frozen=True)
class Verdict:
    scenario: str
    ends: list[DriveEnd]
    decision: Decision
    broken: bool = False
    """The simulation itself failed, so the drives are not complete."""


def check(
    scenarios: Path,
    settings: Path,
    repository: Path,
    image: str,
    work: Path,
    rule: Rule,
    only: Sequence[str] = (),
    runs: int | None = None,
) -> list[Verdict]:
    """Drive each scenario until the rule decides. `runs` gives a fixed number of drives for a measurement."""
    folders = sorted(file.parent for file in scenarios.glob("*/drive.json"))
    unknown = set(only) - {folder.name for folder in folders}
    if unknown:
        raise ValueError(f"{scenarios} does not hold {', '.join(sorted(unknown))}.")
    if not folders:
        # An empty gate would let every release pass.
        raise ValueError(f"{scenarios} holds no scenario.")
    verdicts = []
    for folder in folders:
        if only and folder.name not in only:
            continue
        simulator = Simulator(repository, image, settings, folder, work / folder.name)
        verdicts.append(judge(folder.name, load(folder / "drive.json"), simulator.run, rule, runs))
    return verdicts


def judge(
    scenario: str, drive: Drive, run: Callable[[Drive], DriveEnd], rule: Rule, runs: int | None = None
) -> Verdict:
    ends: list[DriveEnd] = []
    decision = Decision.UNDECIDED
    while len(ends) < (runs or rule.most):
        try:
            ends.append(run(drive))
        except SimulationError:
            # A broken simulation says nothing about the robot. The other scenarios still count.
            return Verdict(scenario, ends, Decision.UNDECIDED, broken=True)
        goals = sum(end.reached_goal for end in ends)
        decision = rule.decide(goals, len(ends) - goals)
        if runs is None and decision is not Decision.UNDECIDED:
            break
    return Verdict(scenario, ends, decision)


def overall(verdicts: list[Verdict]) -> Decision:
    """One blocked scenario blocks the release. It passes only if all scenarios pass."""
    decisions = {verdict.decision for verdict in verdicts}
    for decision in (Decision.BLOCKED, Decision.UNDECIDED):
        if decision in decisions:
            return decision
    return Decision.PASS


def table(verdicts: list[Verdict]) -> str:
    lines = ["| Scenario | Goal reached | First failed step | |", "|---|---|---|---|"]
    for verdict in verdicts:
        good = sum(end.reached_goal for end in verdict.ends)
        steps = sorted({end.failed_step or "none" for end in verdict.ends if not end.reached_goal})
        note = ", the simulation broke" if verdict.broken else ""
        lines.append(
            f"| {verdict.scenario} | {good} of {len(verdict.ends)} | {', '.join(steps)} "
            f"| {verdict.decision}{note} |"
        )
    return "\n".join(lines)
