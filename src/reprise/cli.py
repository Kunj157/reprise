"""The command `reprise`."""

import argparse
import json
import shutil
import sys
from dataclasses import asdict, replace
from pathlib import Path

from reprise import gate
from reprise.drive import Drive, write, write_map
from reprise.minimize import minimize, route_to_failure
from reprise.rebuild import rebuild
from reprise.recording import Recording, RecordingError, read
from reprise.signature import end_of
from reprise.simulation import SimulationError, Simulator


def main() -> int:
    parser = argparse.ArgumentParser(prog="reprise", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    end = commands.add_parser("end", help="say how a recorded drive ended")
    end.add_argument("recording", type=Path)
    end.set_defaults(run=_end)

    build = commands.add_parser("rebuild", help="make a simulation from a recorded drive")
    build.add_argument("recording", type=Path, help="folder with the MCAP file and nav2.yaml")
    build.add_argument("folder", type=Path, help="new folder for the simulation")
    build.add_argument(
        "--without-obstacles", action="store_true", help="leave out what the map does not show"
    )
    build.set_defaults(run=_rebuild)

    small = commands.add_parser("minimize", help="cut a recorded failure to a small scenario for the gate")
    small.add_argument("recording", type=Path, help="folder with the MCAP file and nav2.yaml")
    small.add_argument("scenario", type=Path, help="new folder for the scenario")
    small.set_defaults(run=_minimize)

    check = commands.add_parser("gate", help="drive all stored scenarios with a release of the robot")
    check.add_argument("scenarios", type=Path)
    check.add_argument("settings", type=Path, help="the Nav2 settings of the release")
    check.set_defaults(run=_gate)

    for command, runs in ((small, 2), (check, 3)):
        command.add_argument("--repository", type=Path, default=Path.cwd(), help="folder with sim/run.sh")
        command.add_argument("--work", type=Path, required=True, help="new folder below runs/ for all files")
        command.add_argument("--runs", type=int, default=runs, help="drives for each question")

    arguments = parser.parse_args()
    try:
        return int(arguments.run(arguments))
    except (RecordingError, SimulationError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2


def _end(arguments: argparse.Namespace) -> int:
    print(json.dumps(asdict(end_of(read(arguments.recording))), indent=2))
    return 0


def _rebuild(arguments: argparse.Namespace) -> int:
    recording = read(arguments.recording)
    drive = rebuild(recording)
    if arguments.without_obstacles:
        drive = replace(drive, obstacles=[])
    write(drive, arguments.folder)
    _save_map(recording, arguments.folder)
    shutil.copy(arguments.recording / "nav2.yaml", arguments.folder)
    (arguments.folder / "rebuilt.json").write_text(json.dumps(asdict(drive), indent=2))
    print(f"{len(drive.walls)} walls, {len(drive.obstacles)} obstacles")
    return 0


def _minimize(arguments: argparse.Namespace) -> int:
    recording = read(arguments.recording)
    failure = end_of(recording)
    if failure.reached_goal:
        raise RecordingError("The robot reached its goal, so there is no failure to cut down.")
    arguments.scenario.mkdir(parents=True)
    _save_map(recording, arguments.scenario)
    simulator = _simulator(arguments, arguments.recording / "nav2.yaml", arguments.scenario)

    def still_fails(drive: Drive) -> bool:
        # The place can change here, because a cut can move the start of the drive.
        for _ in range(arguments.runs):
            end = simulator.run(drive)
            if (end.result, end.failed_step) != (failure.result, failure.failed_step):
                return False
        return True

    whole = rebuild(recording)
    if not still_fails(whole):
        raise RecordingError("The rebuilt drive does not repeat the failure, so it cannot be cut down.")
    small, steps = minimize(whole, route_to_failure(recording), still_fails)
    (arguments.scenario / "drive.json").write_text(json.dumps(asdict(small), indent=1) + "\n")
    origin = {"failure": asdict(failure), "steps": [asdict(step) for step in steps]}
    (arguments.scenario / "origin.json").write_text(json.dumps(origin, indent=1) + "\n")
    for step in steps:
        print("kept   " if step.kept else "refused", step.what)
    return 0


def _gate(arguments: argparse.Namespace) -> int:
    image = (arguments.repository / "sim" / "image.txt").read_text().strip()
    verdicts = gate.check(
        arguments.scenarios,
        arguments.settings,
        arguments.repository.resolve(),
        image,
        arguments.work.resolve(),
        arguments.runs,
    )
    print(gate.table(verdicts))
    return 0 if all(verdict.passed for verdict in verdicts) else 1


def _simulator(arguments: argparse.Namespace, settings: Path, map_folder: Path) -> Simulator:
    image = (arguments.repository / "sim" / "image.txt").read_text().strip()
    return Simulator(arguments.repository.resolve(), image, settings, map_folder, arguments.work.resolve())


def _save_map(recording: Recording, folder: Path) -> None:
    if recording.grid is None:
        raise RecordingError("The recording has no map.")
    write_map(recording.grid, folder)
