"""Positions on the floor."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Pose:
    x: float
    y: float
    yaw: float = 0.0

    def then(self, step: "Pose") -> "Pose":
        """Return the pose that `step`, seen from this pose, has in the outer frame."""
        cos, sin = math.cos(self.yaw), math.sin(self.yaw)
        return Pose(
            self.x + cos * step.x - sin * step.y,
            self.y + sin * step.x + cos * step.y,
            math.remainder(self.yaw + step.yaw, math.tau),
        )

    def distance(self, other: "Pose") -> float:
        return math.hypot(self.x - other.x, self.y - other.y)


def yaw_of(x: float, y: float, z: float, w: float) -> float:
    """Return the turn around the vertical axis of a quaternion."""
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
