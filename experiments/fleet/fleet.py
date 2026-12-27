"""A fleet of simulated robots that take their release from the server.

fleet.py SERVER SCENARIO RELEASE SETTINGS GATE WORK

It starts a rollout of the release. Then the robots drive in turn, and each drive runs in the simulator. No
result is invented. A robot asks for its release before each drive and reports the end of the drive.
REPRISE_ROBOTS (robot=token, with commas), REPRISE_RELEASE_TOKEN and REPRISE_READ_TOKEN come from the
environment. GATE is the report of `reprise gate --report`.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from uuid import uuid4

from reprise.drive import load
from reprise.simulation import Simulator

ROUNDS = 12  # far more than a rollout needs

server, scenario, release = sys.argv[1].rstrip("/"), Path(sys.argv[2]), sys.argv[3]
settings, gate, work = Path(sys.argv[4]), Path(sys.argv[5]), Path(sys.argv[6]).resolve()
ROBOTS = dict(pair.split("=") for pair in os.environ["REPRISE_ROBOTS"].split(","))


def ask(path: str, token: str, body: dict[str, Any] | None = None) -> Any:
    request = urllib.request.Request(
        server + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as answer:
        return json.load(answer)


def wanted(robot: str) -> dict[str, str] | None:
    try:
        return dict(ask("/robot/release", ROBOTS[robot]))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def main() -> None:
    repository = Path.cwd()
    image = (repository / "sim" / "image.txt").read_text().strip()
    drive = load(scenario / "drive.json")
    new = {"release": release, "settings": settings.read_text(), "gate": json.loads(gate.read_text())}
    ask("/rollouts", os.environ["REPRISE_RELEASE_TOKEN"], new)

    for number in range(1, ROUNDS + 1):
        for robot in ROBOTS:
            own = wanted(robot)
            # Robots with the old release also drive in real life. Here they only cost time.
            if own is None or own["name"] != release:
                continue
            folder = work / f"{number}-{robot}"
            folder.mkdir(parents=True)
            (folder / "nav2.yaml").write_text(own["settings"])
            end = Simulator(repository, image, folder / "nav2.yaml", scenario, folder / "drives").run(drive)
            report = {
                "id": str(uuid4()),
                "release": own["name"],
                "result": end.result,
                "failed_step": end.failed_step,
            }
            ask("/robot/drives", ROBOTS[robot], report)
            print(f"round {number}, {robot} with {own['name']}: {end.result}", flush=True)
        rollout = ask("/rollouts", os.environ["REPRISE_READ_TOKEN"])[0]
        if rollout["state"] != "running":
            break
    have = {robot: (wanted(robot) or {"name": None})["name"] for robot in ROBOTS}
    print(json.dumps({"rollout": rollout, "robots": have}, indent=1))
    (work / "end.json").write_text(json.dumps({"rollout": rollout, "robots": have}, indent=1) + "\n")


if __name__ == "__main__":
    main()
