"""The command `reprise`."""

import argparse
import json
import shutil
import sys
from dataclasses import asdict, replace
from pathlib import Path

from reprise.drive import write, write_map
from reprise.rebuild import rebuild
from reprise.recording import RecordingError, read
from reprise.signature import end_of


def main() -> int:
    parser = argparse.ArgumentParser(prog="reprise", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    end = commands.add_parser("end", help="say how a recorded drive ended")
    end.add_argument("recording", type=Path)
    build = commands.add_parser("rebuild", help="make a simulation from a recorded drive")
    build.add_argument("recording", type=Path, help="folder with the MCAP file and nav2.yaml")
    build.add_argument("folder", type=Path, help="new folder for the simulation")
    build.add_argument(
        "--without-obstacles", action="store_true", help="leave out what the map does not show"
    )
    arguments = parser.parse_args()
    try:
        recording = read(arguments.recording)
        if arguments.command == "end":
            print(json.dumps(asdict(end_of(recording)), indent=2))
        else:
            drive = rebuild(recording)
            if arguments.without_obstacles:
                drive = replace(drive, obstacles=[])
            write(drive, arguments.folder)
            assert recording.grid
            write_map(recording.grid, arguments.folder)
            shutil.copy(arguments.recording / "nav2.yaml", arguments.folder)
            (arguments.folder / "rebuilt.json").write_text(json.dumps(asdict(drive), indent=2))
            print(f"{len(drive.walls)} walls, {len(drive.obstacles)} obstacles")
    except RecordingError as error:
        print(error, file=sys.stderr)
        return 1
    return 0
