from pathlib import Path

import pytest
from bags import empty_map, result, step, tf, transform, write
from fastapi.testclient import TestClient
from server.test_uploads import announce, complete, send

from reprise.server.cli import triage
from reprise.server.settings import Settings


def fail(
    client: TestClient, folder: Path, x: float, failed: str = "ComputePathToPose", width: int = 80, **new: str
) -> None:
    """A robot stands at x and gives up."""
    file = write(
        folder / "drive.mcap",
        [
            (0.5, empty_map(width)),
            (1.0, tf(transform("map", "odom", 0.0, 0.0), transform("odom", "base_footprint", x, 0.0))),
            (2.0, step(failed, "FAILURE")),
            (3.0, result("aborted")),
        ],
    )
    content = file.read_bytes()
    upload = announce(client, content, **new).json()
    send(upload["missing"][0], content)
    assert complete(client, upload).json()["state"] == "stored"


@pytest.fixture
def reader(settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.read_token}"}


def test_similar_failures_form_one_group(
    client: TestClient, tmp_path: Path, reader: dict[str, str], settings: Settings
) -> None:
    fail(client, tmp_path, 1.0)
    fail(client, tmp_path, 1.6, release="1.3.0")
    fail(client, tmp_path, 4.0)
    fail(client, tmp_path, 1.1, failed="FollowPath")
    fail(client, tmp_path, 1.2, width=90)

    def groups() -> list[tuple[object, ...]]:
        rows = client.get("/groups", headers=reader).json()
        return [(row["failures"], row["failed_step"], row["x"], row["releases"]) for row in rows]

    first = groups()
    assert first[0] == (2, "path search", 1.0, ["1.2.0", "1.3.0"])
    assert sorted(group[0] for group in first) == [1, 1, 1, 2]
    group = client.get("/groups", headers=reader).json()[0]
    assert (group["kind"], group["robots"]) == ("unknown", 1)
    assert len(client.get("/recordings", params={"group": group["id"]}, headers=reader).json()) == 2

    # The same rules give the same groups again.
    assert triage(settings) == 5
    assert groups() == first


def test_a_drive_without_a_failure_has_no_group(
    client: TestClient, tmp_path: Path, reader: dict[str, str]
) -> None:
    content = write(tmp_path / "good.mcap", [(0.5, empty_map()), (3.0, result("succeeded"))]).read_bytes()
    upload = announce(client, content).json()
    send(upload["missing"][0], content)
    complete(client, upload)
    [row] = client.get("/recordings", headers=reader).json()
    assert (row["kind"], row["group_id"]) == ("no failure", None)
    assert client.get("/groups", headers=reader).json() == []
