"""Say how a drive ended, and if two drives ended in the same way."""

from dataclasses import dataclass

from reprise.geometry import Pose
from reprise.recording import Recording, RecordingError

SUCCEEDED = "succeeded"
SAME_PLACE = 0.5  # metres

# The steps of the behaviour tree that can fail, and what they do.
STEPS = {"ComputePathToPose": "path search", "FollowPath": "path following"}


@dataclass(frozen=True)
class DriveEnd:
    """`failed_step` and `place` belong to the first failure. The drive can still succeed."""

    result: str
    failed_step: str | None = None
    place: Pose | None = None

    @property
    def reached_goal(self) -> bool:
        return self.result == SUCCEEDED

    def same_as(self, other: "DriveEnd") -> bool:
        if self.result != other.result:
            return False
        if self.reached_goal:
            return True
        if self.failed_step != other.failed_step:
            return False
        if self.place is None or other.place is None:
            return False
        return self.place.distance(other.place) <= SAME_PLACE


def end_of(recording: Recording) -> DriveEnd:
    if recording.result is None:
        raise RecordingError("The recording has no result of the goal.")
    for change in recording.steps:
        if change.state == "FAILURE" and change.step in STEPS:
            return DriveEnd(recording.result, STEPS[change.step], recording.robot_at(change.time))
    return DriveEnd(recording.result)
