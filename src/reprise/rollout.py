"""Bring a release to the robots in stages, and decide from their drives if it goes on or back."""

import hashlib
import math
from collections.abc import Sequence

from reprise.evidence import Decision, Rule


def order(robots: Sequence[str], release: str) -> list[str]:
    """Return who gets the release first. Each release begins with other robots."""
    return sorted(robots, key=lambda robot: hashlib.sha256(f"{release}/{robot}".encode()).digest())


def reached(robots: Sequence[str], percent: int) -> list[str]:
    """Return the robots of a stage. Each stage has at least one."""
    return list(robots[: max(1, math.ceil(len(robots) * percent / 100))])


def assess(drives: Sequence[tuple[str, bool]], robots: Sequence[str], rule: Rule) -> Decision:
    """Look at the drives of one stage in their order: the robot, and if it reached its goal.

    PASS needs enough evidence and at least one drive of each robot in the stage. After enough evidence for a
    good release, the test begins again, so that later failures still count. One failure then holds the stage
    until there is enough new evidence.
    """
    passed = False
    goals = failures = 0
    for _, goal in drives:
        goals, failures = goals + goal, failures + (not goal)
        match rule.decide(goals, failures):
            case Decision.BLOCKED:
                return Decision.BLOCKED
            case Decision.PASS:
                passed = True
                goals = failures = 0
            case Decision.UNDECIDED if goals + failures >= rule.most:
                # A release that nobody can judge must not go further.
                return Decision.BLOCKED
    everybody = set(robots) <= {robot for robot, _ in drives}
    return Decision.PASS if passed and everybody and not failures else Decision.UNDECIDED
