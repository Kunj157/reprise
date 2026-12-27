"""Check a file that a robot sent, and read from it how the drive ended."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from reprise.geometry import Pose
from reprise.recording import RecordingError, read
from reprise.signature import DriveEnd, end_of
from reprise.triage import Finding, examine, name_of


class Refused(Exception):
    """The file is damaged, or it is no recording of a robot. A new try cannot change that."""


class BadTransfer(Exception):
    """The file is not what the robot announced, so the robot must send it again."""


@dataclass(frozen=True)
class Facts:
    end: DriveEnd
    goal: Pose | None
    seconds: float | None
    finding: Finding
    map: str


def inspect(file: Path, size: int, sha256: str) -> Facts:
    if file.stat().st_size != size:
        raise BadTransfer(f"The file has {file.stat().st_size} bytes instead of {size}.")
    with file.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != sha256:
            raise BadTransfer("The content does not agree with its SHA-256 sum.")
    try:
        recording = read(file)
        end = end_of(recording)
        if recording.grid is None:
            raise RecordingError("The recording has no map.")
        finding, grid = examine(recording), name_of(recording.grid)
    except RecordingError as error:
        raise Refused(str(error)) from error
    except (OSError, MemoryError):
        # The fault is here and not in the file, so a later try can work.
        raise
    except Exception as error:
        # A damaged file can break the reader at any place.
        raise Refused(f"The file cannot be read: {type(error).__name__}.") from error
    begin, stop = recording.goal_time, recording.result_time
    seconds = stop - begin if begin is not None and stop is not None else None
    return Facts(end, recording.goal, seconds, finding, grid)
