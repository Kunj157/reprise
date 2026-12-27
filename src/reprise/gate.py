"""Drive all stored scenarios with a new release of the robot, and say if the release may go out."""

from dataclasses import dataclass
from pathlib import Path

from reprise.drive import load
from reprise.signature import DriveEnd
from reprise.simulation import Simulator


@dataclass(frozen=True)
class Verdict:
    scenario: str
    ends: list[DriveEnd]

    @property
    def passed(self) -> bool:
        """The robot must reach the goal in each run. One failure blocks the release."""
        return all(end.reached_goal for end in self.ends)


def check(
    scenarios: Path, settings: Path, repository: Path, image: str, work: Path, runs: int
) -> list[Verdict]:
    if runs < 1:
        raise ValueError("The gate needs at least one run.")
    folders = sorted(file.parent for file in scenarios.glob("*/drive.json"))
    if not folders:
        # An empty gate would let every release pass.
        raise ValueError(f"{scenarios} holds no scenario.")
    verdicts = []
    for folder in folders:
        simulator = Simulator(repository, image, settings, folder, work / folder.name)
        drive = load(folder / "drive.json")
        verdicts.append(Verdict(folder.name, [simulator.run(drive) for _ in range(runs)]))
    return verdicts


def table(verdicts: list[Verdict]) -> str:
    lines = ["| Scenario | Goal reached | First failed step | |", "|---|---|---|---|"]
    for verdict in verdicts:
        good = sum(end.reached_goal for end in verdict.ends)
        steps = sorted({end.failed_step or "none" for end in verdict.ends if not end.reached_goal})
        lines.append(
            f"| {verdict.scenario} | {good} of {len(verdict.ends)} | {', '.join(steps)} "
            f"| {'pass' if verdict.passed else 'BLOCKED'} |"
        )
    return "\n".join(lines)
