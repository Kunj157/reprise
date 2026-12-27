import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest
from bags import empty_map, result, step, tf, transform, write
from fastapi.testclient import TestClient

from reprise.server.app import create_app
from reprise.server.database import migrate
from reprise.server.settings import Settings

ANNA = {"Authorization": "Bearer anna-token"}
BERT = {"Authorization": "Bearer bert-token"}
FAILED = [
    (0.5, empty_map()),
    (1.0, tf(transform("map", "odom", 1.0, 0.0), transform("odom", "base_footprint", 2.0, 0.5))),
    (2.0, step("ComputePathToPose", "FAILURE")),
    (3.0, result("aborted")),
]


@pytest.fixture
def reader(settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.read_token}"}


@pytest.fixture
def failure(tmp_path: Path) -> bytes:
    return write(tmp_path / "drive.mcap", FAILED).read_bytes()


def announce(
    client: TestClient, content: bytes, robot: dict[str, str] = ANNA, **other: Any
) -> httpx.Response:
    new = {
        "name": "drive_20261227T010203Z",
        "release": "1.2.0",
        "settings": "robot_radius: 0.32",
        "size": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }
    return client.post("/uploads", json=new | other, headers=robot)


def send(part: dict[str, Any], content: bytes) -> None:
    first = part["first_byte"]
    httpx.put(part["link"], content=content[first : first + part["size"]]).raise_for_status()


def complete(client: TestClient, upload: dict[str, Any], robot: dict[str, str] = ANNA) -> httpx.Response:
    return client.post(f"/uploads/{upload['id']}/complete", headers=robot)


def big(failure: bytes) -> bytes:
    """An MCAP file stays no recording with bytes behind its end, but it has more than one part."""
    return failure + bytes(11 * 1024 * 1024)


def test_a_recording_arrives_and_can_be_read_back(
    client: TestClient, failure: bytes, reader: dict[str, str]
) -> None:
    answer = announce(client, failure)
    assert answer.status_code == 201
    for part in answer.json()["missing"]:
        send(part, failure)
    assert complete(client, answer.json()).json()["state"] == "stored"

    [row] = client.get("/recordings", headers=reader).json()
    assert (row["robot"], row["release"], row["result"]) == ("anna", "1.2.0", "aborted")
    assert (row["failed_step"], row["place"]) == ("path search", [3.0, 0.5, 0.0])
    assert client.get(f"/recordings/{row['id']}", headers=reader).json()["settings"] == "robot_radius: 0.32"
    link = client.get(f"/recordings/{row['id']}/file", headers=reader).headers["location"]
    assert httpx.get(link).content == failure


def test_an_upload_continues_with_the_parts_that_are_missing(client: TestClient, failure: bytes) -> None:
    content = big(failure)
    first = announce(client, content).json()
    assert [part["number"] for part in first["missing"]] == [1, 2, 3]
    send(first["missing"][1], content)
    assert complete(client, first).status_code == 409

    again = announce(client, content)
    assert again.status_code == 200
    assert again.json()["id"] == first["id"]
    assert [part["number"] for part in again.json()["missing"]] == [1, 3]
    assert client.get(f"/uploads/{first['id']}", headers=ANNA).json()["id"] == first["id"]


def test_the_same_file_is_stored_one_time(client: TestClient, failure: bytes, reader: dict[str, str]) -> None:
    with ThreadPoolExecutor(8) as pool:
        uploads = list(pool.map(lambda _: announce(client, failure).json(), range(8)))
        assert len({upload["id"] for upload in uploads}) == 1
        send(uploads[0]["missing"][0], failure)
        states = list(pool.map(lambda _: complete(client, uploads[0]).json()["state"], range(8)))
    assert states == ["stored"] * 8
    assert announce(client, failure).json()["state"] == "stored"
    assert len(client.get("/recordings", headers=reader).json()) == 1


def test_a_bad_transfer_starts_again(client: TestClient, failure: bytes) -> None:
    upload = announce(client, failure).json()
    send(upload["missing"][0], bytes(len(failure)))
    again = complete(client, upload).json()
    assert (again["state"], len(again["missing"])) == ("uploading", 1)
    send(again["missing"][0], failure)
    assert complete(client, upload).json()["state"] == "stored"


@pytest.mark.parametrize("damage", ["cut", "changed", "simulator", "no result", "no map", "text"])
def test_a_file_that_is_no_recording_is_refused(
    client: TestClient, failure: bytes, tmp_path: Path, damage: str, reader: dict[str, str]
) -> None:
    middle = len(failure) // 2
    content = {
        "cut": failure[:middle],
        "changed": failure[:middle] + bytes(40) + failure[middle + 40 :],
        "simulator": write(tmp_path / "1.mcap", [*FAILED, (3.5, ("/true_pose", {"data": "x"}))]).read_bytes(),
        "no result": write(tmp_path / "2.mcap", FAILED[:3]).read_bytes(),
        "no map": write(tmp_path / "3.mcap", FAILED[1:]).read_bytes(),
        "text": b"hello",
    }[damage]
    upload = announce(client, content).json()
    send(upload["missing"][0], content)
    answer = complete(client, upload).json()
    assert answer["state"] == "refused"
    assert answer["refusal"]
    assert client.get("/recordings", headers=reader).json() == []
    assert client.get(f"/recordings/{upload['id']}/file", headers=reader).status_code == 409


def test_a_stop_of_the_server_after_the_join_loses_nothing(
    client: TestClient, failure: bytes, monkeypatch: pytest.MonkeyPatch
) -> None:
    upload = announce(client, failure).json()
    send(upload["missing"][0], failure)
    with monkeypatch.context() as patch:
        patch.setattr("reprise.server.store.Store.fetch", lambda *_: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            complete(client, upload)
    assert announce(client, failure).json()["missing"] == []
    assert complete(client, upload).json()["state"] == "stored"


def test_a_lost_upload_starts_again(client: TestClient, failure: bytes, settings: Settings) -> None:
    from reprise.server.store import Store

    upload = announce(client, failure).json()
    with psycopg.connect(settings.database) as connection:
        row = connection.execute("SELECT upload FROM recordings").fetchone()
    assert row
    Store(settings).drop(f"{upload['id']}.mcap", row[0])
    assert complete(client, upload).status_code == 410
    again = announce(client, failure).json()
    assert again["id"] == upload["id"]
    send(again["missing"][0], failure)
    assert complete(client, upload).json()["state"] == "stored"


def test_each_robot_sees_only_its_own_uploads(client: TestClient, failure: bytes) -> None:
    upload = announce(client, failure).json()
    assert client.get(f"/uploads/{upload['id']}", headers=BERT).status_code == 404
    assert complete(client, upload, BERT).status_code == 404
    assert announce(client, failure, BERT).json()["id"] != upload["id"]


def test_a_wrong_token_opens_nothing(client: TestClient, failure: bytes, reader: dict[str, str]) -> None:
    assert announce(client, failure, reader).status_code == 401
    assert client.get("/recordings", headers=ANNA).status_code == 401
    assert client.get("/recordings").status_code in (401, 403)


@pytest.mark.parametrize(
    ("change", "status"),
    [({"size": 10**9}, 413), ({"size": 0}, 422), ({"name": "../x"}, 422), ({"sha256": "x"}, 422)],
)
def test_a_wrong_announcement_is_refused(
    client: TestClient, failure: bytes, change: dict[str, Any], status: int
) -> None:
    assert announce(client, failure, **change).status_code == status


def test_two_servers_can_start_together(settings: Settings) -> None:
    def start(_: int) -> list[str]:
        with psycopg.connect(settings.database) as connection:
            return migrate(connection)

    with ThreadPoolExecutor(4) as pool:
        done = [name for names in pool.map(start, range(4)) for name in names]
    assert done
    assert len(done) == len(set(done))
    with TestClient(create_app(settings)) as client:
        assert client.get("/health").json() == {"state": "ok"}
