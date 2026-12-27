"""Decide from a few drives if a release is good, bad, or if nobody can say.

The rule is the sequential probability ratio test of Wald. It compares two robots, a good one and a bad one,
and stops as soon as the drives fit clearly to one of them.
"""

import math
from dataclasses import dataclass
from enum import StrEnum


class Decision(StrEnum):
    PASS = "pass"
    BLOCKED = "BLOCKED"
    UNDECIDED = "not enough evidence"


@dataclass(frozen=True)
class Rule:
    good: float = 0.95
    """Share of drives in which a good release reaches the goal."""
    bad: float = 0.5
    """Share of drives in which a release that must not go out still reaches the goal."""
    error: float = 0.05
    """Aim for both errors: a good release that is blocked, and a bad one that passes."""
    most: int = 10
    """After this many drives, the gate stops without a decision."""

    def __post_init__(self) -> None:
        if not 0 < self.bad < self.good < 1 or not 0 < self.error < 0.5 or self.most < 1:
            raise ValueError(f"These numbers make no rule: {self}")

    def decide(self, goals: int, failures: int) -> Decision:
        weight = goals * math.log(self.bad / self.good)
        weight += failures * math.log((1 - self.bad) / (1 - self.good))
        limit = math.log((1 - self.error) / self.error)
        if weight <= -limit:
            return Decision.PASS
        return Decision.BLOCKED if weight >= limit else Decision.UNDECIDED

    def chances(self, share: float) -> dict[Decision, float]:
        """Return how often each decision comes for a release that reaches the goal in this share of drives.

        This is exact: it follows all possible orders of goals and failures.
        """
        chances = dict.fromkeys(Decision, 0.0)
        going = {(0, 0): 1.0}
        for _ in range(self.most):
            following: dict[tuple[int, int], float] = {}
            for (goals, failures), chance in going.items():
                for after, part in (((goals + 1, failures), share), ((goals, failures + 1), 1 - share)):
                    decision = self.decide(*after)
                    if decision is Decision.UNDECIDED:
                        following[after] = following.get(after, 0.0) + chance * part
                    else:
                        chances[decision] += chance * part
            going = following
        chances[Decision.UNDECIDED] = sum(going.values())
        return chances
