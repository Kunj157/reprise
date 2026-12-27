"""The command `reprise`."""

import argparse
import hashlib
import json
import shutil
import sys
from dataclasses import asdict, replace
from pathlib import Path

from reprise import gate
from reprise.drive import Drive, write, write_map
from reprise.evidence import Decision, Rule
from reprise.minimize import minimize, route_to_failure
from reprise.rebuild import rebuild
from reprise.recording import Recording, RecordingError, read
from reprise.signature import DriveEnd, end_of
from reprise.simulation import SimulationError, Simulator
from reprise.triage import examine

# 2 says that the command itself failed.
EXIT_CODES = {Decision.PASS: 0, Decision.BLOCKED: 1, Decision.UNDECIDED: 3}


def main() -> int:
    parser = argparse.ArgumentParser(prog="reprise", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    end = commands.add_parser("end", help="say how a recorded drive ended")
    end.add_argument("recording", type=Path)
    end.set_defaults(run=_end)

    why = commands.add_parser("triage", help="say what kind of failure a recording shows, and why")
    why.add_argument("recording", type=Path)
    why.set_defaults(run=_triage)

    show = commands.add_parser("view", help="make a file for the Rerun viewer")
    show.add_argument("recording", type=Path)
    show.add_argument("file", type=Path, help="new file that ends with .rrd")
    show.add_argument("--rebuilt", type=Path, help="recording of the rebuilt drive, to see both side by side")
    show.set_defaults(run=_view)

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
    check.add_argument("--only", action="append", default=[], help="name of a scenario; can come again")
    check.add_argument(
        "--runs", type=int, help="measure: always drive this number of times, and only count the goals"
    )
    check.add_argument(
        "--report", type=Path, help="new JSON file with the decision and the end of each drive"
    )
    check.set_defaults(run=_gate)
    small.add_argument("--runs", type=int, default=2, help="drives for each question")

    for command in (small, check):
        command.add_argument("--repository", type=Path, default=Path.cwd(), help="folder with sim/run.sh")
        command.add_argument("--work", type=Path, required=True, help="new folder below runs/ for all files")

    arguments = parser.parse_args()
    try:
        return int(arguments.run(arguments))
    except (RecordingError, SimulationError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2


def _end(arguments: argparse.Namespace) -> int:
    print(json.dumps(asdict(end_of(read(arguments.recording))), indent=2))
    return 0


def _triage(arguments: argparse.Namespace) -> int:
    print(json.dumps(asdict(examine(read(arguments.recording))), indent=2))
    return 0


def _view(arguments: argparse.Namespace) -> int:
    # Only this command needs the extra "view".
    from reprise import view

    view.write(
        arguments.file, read(arguments.recording), read(arguments.rebuilt) if arguments.rebuilt else None
    )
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


def _words(end: DriveEnd) -> str:
    return f'"{end.result}, {end.failed_step or "no failed step"}"'


def _minimize(arguments: argparse.Namespace) -> int:
    recording = read(arguments.recording)
    failure = end_of(recording)
    if failure.reached_goal:
        raise RecordingError("The robot reached its goal, so there is no failure to cut down.")
    arguments.scenario.mkdir(parents=True)
    _save_map(recording, arguments.scenario)
    simulator = _simulator(arguments, arguments.recording / "nav2.yaml", arguments.scenario)

    last = failure

    def still_fails(drive: Drive) -> bool:
        nonlocal last
        # The place can change here, because a cut can move the start of the drive.
        for _ in range(arguments.runs):
            last = simulator.run(drive)
            if (last.result, last.failed_step) != (failure.result, failure.failed_step):
                return False
        return True

    whole = rebuild(recording)
    if not still_fails(whole):
        raise RecordingError(
            "The rebuilt drive does not repeat the failure, so it cannot be cut down. "
            f"The recording ends with {_words(failure)}, and the rebuilt drive with {_words(last)}."
        )
    small, steps = minimize(whole, route_to_failure(recording), still_fails)
    (arguments.scenario / "drive.json").write_text(json.dumps(asdict(small), indent=1) + "\n")
    origin = {"failure": asdict(failure), "steps": [asdict(step) for step in steps]}
    (arguments.scenario / "origin.json").write_text(json.dumps(origin, indent=1) + "\n")
    for step in steps:
        print("kept   " if step.kept else "refused", step.what)
    return 0


def _gate(arguments: argparse.Namespace) -> int:
    if arguments.runs is not None and arguments.runs < 1:
        raise ValueError("A measurement needs at least one drive.")
    image = (arguments.repository / "sim" / "image.txt").read_text().strip()
    verdicts = gate.check(
        arguments.scenarios,
        arguments.settings,
        arguments.repository.resolve(),
        image,
        arguments.work.resolve(),
        Rule(),
        arguments.only,
        arguments.runs,
    )
    print(gate.table(verdicts))
    if arguments.report:
        content = {
            "decision": gate.overall(verdicts),
            # A server starts a rollout only with these settings, and not from a fixed number of drives.
            "settings_sha256": hashlib.sha256(arguments.settings.read_bytes()).hexdigest(),
            "fixed_runs": arguments.runs,
            "scenarios": [asdict(one) for one in verdicts],
        }
        arguments.report.write_text(json.dumps(content, indent=1) + "\n")
    if arguments.runs is not None:
        return EXIT_CODES[Decision.UNDECIDED] if any(verdict.broken for verdict in verdicts) else 0
    return EXIT_CODES[gate.overall(verdicts)]


def _simulator(arguments: argparse.Namespace, settings: Path, map_folder: Path) -> Simulator:
    image = (arguments.repository / "sim" / "image.txt").read_text().strip()
    return Simulator(arguments.repository.resolve(), image, settings, map_folder, arguments.work.resolve())


def _save_map(recording: Recording, folder: Path) -> None:
    if recording.grid is None:
        raise RecordingError("The recording has no map.")
    write_map(recording.grid, folder)
