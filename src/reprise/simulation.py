"""Run a drive in the simulation image and say how it ended."""

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from reprise.drive import Drive, write
from reprise.recording import read
from reprise.signature import DriveEnd, end_of


class SimulationError(Exception):
    """The simulation itself failed, so the drive says nothing about the robot."""


@dataclass
class Simulator:
    repository: Path
    image: str
    settings: Path
    """The Nav2 settings of the robot release that drives."""
    map_folder: Path
    work: Path
    """Folder below `runs/` for the files of each run."""
    tries: int = 3
    """A simulation error leads to a new try. The end of a drive never does."""
    _runs: int = 0

    def run(self, drive: Drive) -> DriveEnd:
        for _ in range(self.tries):
            folder = self.work / f"{self._runs:03}"
            self._runs += 1
            write(drive, folder / "world")
            for name in ("map.yaml", "map.pgm"):
                shutil.copy(self.map_folder / name, folder / "world")
            shutil.copy(self.settings, folder / "world" / "nav2.yaml")
            scenario, out = (
                (folder / part).relative_to(self.repository) for part in ("world/drive.osc", "run")
            )
            command = [str(self.repository / "sim" / "run.sh"), self.image, str(scenario), str(out)]
            subprocess.run(command, check=False, stdout=subprocess.DEVNULL)
            measurement = folder / "run" / "measurement.json"
            if measurement.exists() and json.loads(measurement.read_text())["exit_code"] == 0:
                [bag] = (folder / "run").glob("rosbag2_*")
                return end_of(read(bag))
        raise SimulationError(f"{self.tries} simulations failed. The logs are in {self.work}.")
