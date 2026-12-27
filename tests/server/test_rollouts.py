import hashlib
from dataclasses import replace
from typing import Any
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from reprise.server.app import create_app, hash_of
from reprise.server.settings import Settings

ROBOTS = [f"robot-{number}" for number in range(8)]
MANAGER = {"Authorization": "Bearer release-token"}


@pytest.fixture
def fleet(settings: Settings) -> Any:
    with TestClient(create_app(replace(settings, release_token="release-token"))) as client:
        with psycopg.connect(settings.database) as connection:
            for robot in ROBOTS:
                connection.execute(
                    "INSERT INTO robots (name, token_hash) VALUES (%s, %s)", (robot, hash_of(robot))
                )
        yield client


def begin(client: TestClient, release: str, decision: str = "pass", **more: Any) -> Any:
    settings = more.pop("settings", f"# {release}")
    gate = {
        "decision": decision,
        "settings_sha256": hashlib.sha256(settings.encode()).hexdigest(),
        "fixed_runs": None,
    }
    new = {"release": release, "settings": settings, "gate": gate | more.pop("gate", {})} | more
    return client.post("/rollouts", json=new, headers=MANAGER)


def wanted(client: TestClient, robot: str) -> str | None:
    answer = client.get("/robot/release", headers={"Authorization": f"Bearer {robot}"})
    return str(answer.json()["name"]) if answer.status_code == 200 else None


def drive(client: TestClient, robot: str, release: str, result: str = "succeeded", id: str = "") -> None:
    body = {"id": id or str(uuid4()), "release": release, "result": result}
    answer = client.post("/robot/drives", json=body, headers={"Authorization": f"Bearer {robot}"})
    assert answer.status_code == 201


def rounds(client: TestClient, release: str, result: str = "succeeded") -> list[int]:
    """All robots with this release drive until the rollout ends. Return how many had it in each round."""
    had = []
    for _ in range(20):
        now = [robot for robot in ROBOTS if wanted(client, robot) == release]
        had.append(len(now))
        for robot in now:
            drive(client, robot, release, result)
        if newest(client)["state"] != "running":
            return had
    raise AssertionError("The rollout did not end.")


def newest(client: TestClient) -> Any:
    return client.get("/rollouts", headers={"Authorization": "Bearer test-read"}).json()[0]


def test_a_good_release_reaches_all_robots_in_stages(fleet: TestClient) -> None:
    assert wanted(fleet, ROBOTS[0]) is None
    assert begin(fleet, "2.0").status_code == 201
    had = rounds(fleet, "2.0")
    assert had == sorted(had)
    assert set(had) == {1, 2, 8}
    assert newest(fleet)["state"] == "done"
    assert {wanted(fleet, robot) for robot in ROBOTS} == {"2.0"}


def test_a_faulty_release_goes_back_by_itself(fleet: TestClient) -> None:
    begin(fleet, "2.0")
    rounds(fleet, "2.0")
    begin(fleet, "2.1")
    assert rounds(fleet, "2.1", "aborted") == [1, 1]
    rollout = newest(fleet)
    assert (rollout["state"], rollout["previous"]) == ("rolled back", "2.0")
    assert rollout["reason"] == "0 of 2 drives in stage 1 reached the goal"
    assert {wanted(fleet, robot) for robot in ROBOTS} == {"2.0"}


def test_without_a_release_before_the_server_names_none(fleet: TestClient) -> None:
    begin(fleet, "2.0")
    rounds(fleet, "2.0", "aborted")
    assert newest(fleet)["state"] == "rolled back"
    assert {wanted(fleet, robot) for robot in ROBOTS} == {None}


def test_only_drives_of_the_stage_count_and_each_one_once(fleet: TestClient) -> None:
    begin(fleet, "2.0")
    first = newest(fleet)["stages"][0]["robots"][0]
    other = next(robot for robot in ROBOTS if robot != first)
    drive(fleet, other, "2.0", "aborted")
    drive(fleet, first, "1.9", "aborted")
    drive(fleet, first, "2.0", "canceled")
    same = str(uuid4())
    for _ in range(3):
        drive(fleet, first, "2.0", "aborted", id=same)
    rollout = newest(fleet)
    assert rollout["state"] == "running"
    assert len(rollout["stages"][0]["drives"]) == 1


def test_who_can_start_a_rollout(fleet: TestClient, client: TestClient) -> None:
    assert begin(fleet, "2.0", "BLOCKED").status_code == 422
    assert begin(fleet, "2.0", stages=[50, 10, 100]).status_code == 422
    assert begin(fleet, "2.0", stages=[1, 50]).status_code == 422
    assert begin(fleet, "2.0", gate={"fixed_runs": 20}).status_code == 422
    assert begin(fleet, "2.0", gate={"settings_sha256": "0" * 64}).status_code == 422
    assert begin(client, "2.0").status_code == 401  # this server has no token for releases
    assert begin(fleet, "2.0").status_code == 201
    assert begin(fleet, "2.1").status_code == 409


def test_a_person_can_stop_a_rollout(fleet: TestClient) -> None:
    begin(fleet, "2.0")
    rounds(fleet, "2.0")
    number = begin(fleet, "2.1").json()["id"]
    assert fleet.post(f"/rollouts/{number}/stop", headers=MANAGER).json()["state"] == "rolled back"
    assert fleet.post(f"/rollouts/{number}/stop", headers=MANAGER).status_code == 409
    assert {wanted(fleet, robot) for robot in ROBOTS} == {"2.0"}
    # The name of a release always means the same settings.
    assert begin(fleet, "2.1", settings="# other").status_code == 409


def test_a_rollout_does_not_wait_for_a_computer_without_releases(
    fleet: TestClient, settings: Settings
) -> None:
    with psycopg.connect(settings.database) as connection:
        connection.execute(
            "INSERT INTO robots (name, token_hash, takes_releases) VALUES ('simulator', %s, false)",
            (hash_of("simulator"),),
        )
    begin(fleet, "2.0")
    assert set(rounds(fleet, "2.0")) == {1, 2, 8}
    assert newest(fleet)["state"] == "done"
