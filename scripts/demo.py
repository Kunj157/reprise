"""Fill a new server with drives from the proofs, and save its answers for the public page.

demo.py SERVER DRIVES ANSWERS

DRIVES has one folder for each drive, NAME/original.mcap and NAME/rebuilt.mcap, and also nav2.yaml and
rollouts.json with the rollouts of experiments/fleet. The names of the robots and the releases are invented,
because one simulated robot made all drives. REPRISE_READ_TOKEN, REPRISE_RELEASE_TOKEN and REPRISE_ROBOTS
(robot=token, with commas) come from the environment.
"""

import hashlib
import json
import os
import sys
import urllib.request
import uuid
from pathlib import Path
from typing import Any

SERVER, DRIVES, ANSWERS = sys.argv[1].rstrip("/"), Path(sys.argv[2]), Path(sys.argv[3])
ROBOTS = dict(pair.split("=") for pair in os.environ["REPRISE_ROBOTS"].split(","))
RELEASES = ("2.4.0", "2.4.1")


def ask(path: str, token: str, body: dict[str, Any] | None = None) -> bytes:
    request = urllib.request.Request(
        SERVER + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=120) as answer:
        return bytes(answer.read())


def send(file: Path, name: str, robot: str, release: str, original: str | None = None) -> str:
    content = file.read_bytes()
    new = {
        "name": name,
        "release": release,
        "settings": (DRIVES / "nav2.yaml").read_text(),
        "size": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "rebuild_of": original,
    }
    upload = json.loads(ask("/uploads", ROBOTS[robot], new))
    for part in upload["missing"]:
        first = part["first_byte"]
        data = content[first : first + part["size"]]
        urllib.request.urlopen(
            urllib.request.Request(part["link"], data=data, method="PUT"), timeout=60
        ).close()
    end = json.loads(ask(f"/uploads/{upload['id']}/complete", ROBOTS[robot], {}))
    if end["state"] != "stored":
        raise SystemExit(f"{name}: {end}")
    return str(upload["id"])


def roll_out(rollout: dict[str, Any]) -> None:
    """Report the drives of a real rollout again, in their order. The server must decide the same."""
    settings = f"# Settings of {rollout['release']}\n"
    gate = {"decision": "pass", "settings_sha256": hashlib.sha256(settings.encode()).hexdigest()}
    new = {"release": rollout["release"], "settings": settings, "gate": gate}
    begun = json.loads(ask("/rollouts", os.environ["REPRISE_RELEASE_TOKEN"], new))
    for stage in rollout["stages"]:
        for drive in stage["drives"]:
            body = {"id": str(uuid.uuid4()), "release": rollout["release"]}
            body |= {key: drive[key] for key in ("result", "failed_step")}
            ask("/robot/drives", ROBOTS[drive["robot"]], body)
    [now] = [
        one
        for one in json.loads(ask("/rollouts", os.environ["REPRISE_READ_TOKEN"]))
        if one["id"] == begun["id"]
    ]
    for key in ("state", "stage", "previous", "reason"):
        if now[key] != rollout[key]:
            raise SystemExit(f"{rollout['release']}: {key} is {now[key]}, not {rollout[key]}")


def main() -> None:
    reader = os.environ["REPRISE_READ_TOKEN"]
    ANSWERS.mkdir(parents=True)
    # The newest rollout is the first one in the file.
    for rollout in reversed(json.loads((DRIVES / "rollouts.json").read_text())):
        roll_out(rollout)
    (ANSWERS / "rollouts.json").write_bytes(ask("/rollouts", reader))
    robots = [name for name in ROBOTS if name != "simulator"][:3]
    for number, folder in enumerate(sorted(path for path in DRIVES.iterdir() if path.is_dir())):
        robot, release = robots[number % len(robots)], RELEASES[number // 2 % 2]
        identity = send(folder / "original.mcap", folder.name, robot, release)
        if (folder / "rebuilt.mcap").exists():
            send(folder / "rebuilt.mcap", folder.name, "simulator", release, identity)
        (ANSWERS / f"{identity}.json").write_bytes(ask(f"/recordings/{identity}", reader))
        (ANSWERS / f"{identity}.rrd").write_bytes(ask(f"/recordings/{identity}/view", reader))
        print(folder.name, identity, flush=True)
    (ANSWERS / "groups.json").write_bytes(ask("/groups", reader))
    (ANSWERS / "recordings.json").write_bytes(ask("/recordings?limit=200", reader))


if __name__ == "__main__":
    main()
