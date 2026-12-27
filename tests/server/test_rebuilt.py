import dataclasses
from pathlib import Path
from uuid import uuid4

import pytest
from bags import empty_map, result, step, tf, transform, write
from fastapi.testclient import TestClient
from server.test_uploads import announce, complete, send

from reprise.server.app import create_app
from reprise.server.settings import Settings


@pytest.fixture
def reader(settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.read_token}"}


def drive(client: TestClient, folder: Path, x: float, **new: str) -> str:
    messages = [
        (0.5, empty_map()),
        (0.9, tf(transform("map", "odom", 0.0, 0.0), transform("odom", "base_footprint", x, 0.0))),
        (2.0, step("ComputePathToPose", "FAILURE")),
        (3.0, result("aborted")),
    ]
    content = write(folder / "drive.mcap", messages).read_bytes()
    upload = announce(client, content, **new).json()
    send(upload["missing"][0], content)
    assert complete(client, upload).json()["state"] == "stored"
    return str(upload["id"])


def test_a_rebuilt_drive_belongs_to_its_original(
    client: TestClient, tmp_path: Path, reader: dict[str, str]
) -> None:
    original = drive(client, tmp_path, 1.0)
    assert client.get(f"/recordings/{original}", headers=reader).json()["rebuilt"] is None
    far = drive(client, tmp_path, 3.0, rebuild_of=original)
    rebuilt = client.get(f"/recordings/{original}", headers=reader).json()["rebuilt"]
    assert (rebuilt["id"], rebuilt["same"]) == (far, False)
    near = drive(client, tmp_path, 1.2, rebuild_of=original)
    rebuilt = client.get(f"/recordings/{original}", headers=reader).json()["rebuilt"]
    assert (rebuilt["id"], rebuilt["same"]) == (near, True)

    # It is no new failure of a robot.
    assert [row["id"] for row in client.get("/recordings", headers=reader).json()] == [original]
    [group] = client.get("/groups", headers=reader).json()
    assert group["failures"] == 1


def test_a_rebuilt_drive_needs_an_original(client: TestClient, tmp_path: Path) -> None:
    original = drive(client, tmp_path, 1.0)
    rebuilt = drive(client, tmp_path, 1.1, rebuild_of=original)
    for wrong in (str(uuid4()), rebuilt):
        assert announce(client, b"other", rebuild_of=wrong).status_code == 422


def test_a_recording_without_a_goal_has_no_view(
    client: TestClient, tmp_path: Path, reader: dict[str, str]
) -> None:
    original = drive(client, tmp_path, 1.0)
    assert client.get(f"/recordings/{original}/view").status_code in (401, 403)
    answer = client.get(f"/recordings/{original}/view", headers=reader)
    assert answer.status_code == 422
    assert "goal" in answer.json()["detail"]


def test_the_server_gives_out_the_web_app(settings: Settings, tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("the app")
    with TestClient(create_app(dataclasses.replace(settings, web=str(tmp_path)))) as client:
        assert client.get("/app/").text == "the app"
