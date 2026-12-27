"""Run the uploader of the robot against a real server, over a network that breaks."""

import json
import os
import signal
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest
import uvicorn
from bags import empty_map, result, step, write

from reprise.server.app import create_app, hash_of
from reprise.server.database import migrate
from reprise.server.settings import MEGABYTE, Settings

PROGRAM = os.environ.get("REPRISE_UPLOADER")
pytestmark = pytest.mark.skipif(not PROGRAM, reason="needs the uploader, see deploy/test.sh")
NETWORK = "http://127.0.0.1:8465/proxies"
PARTS = 6


class Network:
    def __init__(self) -> None:
        httpx.delete(f"{NETWORK}/store")
        proxy = {"name": "store", "listen": "0.0.0.0:9000", "upstream": "store:8333"}
        httpx.post(NETWORK, json=proxy).raise_for_status()

    def slow(self, kilobytes: int) -> None:
        toxic = {"name": "slow", "type": "bandwidth", "stream": "upstream", "attributes": {"rate": kilobytes}}
        httpx.post(f"{NETWORK}/store/toxics", json=toxic).raise_for_status()

    def switch(self, on: bool) -> None:
        httpx.post(f"{NETWORK}/store", json={"enabled": on}).raise_for_status()


@pytest.fixture
def network() -> Network:
    return Network()


@pytest.fixture
def robot(settings: Settings, tmp_path: Path) -> Path:
    with psycopg.connect(settings.database) as connection:
        migrate(connection)
        connection.execute("INSERT INTO robots (name, token_hash) VALUES ('anna', %s)", (hash_of("anna"),))
    folder = tmp_path / "recordings"
    drive = folder / "drive_20261227T010203Z"
    drive.mkdir(parents=True)
    (drive / "nav2.yaml").write_text("robot_radius: 0.22")
    # Random bytes do not get smaller in the file. Two digits stand for one byte.
    noise = [(1.0, step(os.urandom(MEGABYTE).hex(), "RUNNING")) for _ in range(28)]
    write(
        drive / "drive_0.mcap",
        [(0.5, empty_map()), *noise, (2.0, step("ComputePathToPose", "FAILURE")), (3.0, result("aborted"))],
    )
    return folder


@contextmanager
def server(settings: Settings, port: int) -> Iterator[None]:
    app = create_app(replace(settings, store_public="http://127.0.0.1:8466", max_bytes=100 * MEGABYTE))
    program = uvicorn.Server(uvicorn.Config(app, port=port, log_level="warning"))
    thread = threading.Thread(target=program.run)
    thread.start()
    try:
        until(lambda: program.started)
        yield
    finally:
        program.should_exit = True
        thread.join()


def start(folder: Path, port: int, *options: str) -> subprocess.Popen[str]:
    assert PROGRAM
    command = [PROGRAM, str(folder), "--server", f"http://127.0.0.1:{port}", "--release", "1.2.0"]
    return subprocess.Popen(
        [*command, "--longest-pause", "1", *options],
        env={"REPRISE_ROBOT_TOKEN": "anna"}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )  # fmt: skip


def until(check: Callable[[], Any], seconds: float = 30) -> None:
    end = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < end, "This took too long."
        time.sleep(0.1)


def test_a_file_arrives_complete_although_the_network_and_the_program_stop(
    settings: Settings, robot: Path, network: Network
) -> None:
    answer = robot / "drive_20261227T010203Z" / "upload.json"
    reader = {"Authorization": f"Bearer {settings.read_token}"}
    lines: list[str] = []

    def listen(program: subprocess.Popen[str]) -> threading.Thread:
        assert program.stdout
        thread = threading.Thread(target=lines.extend, args=(program.stdout,))
        thread.start()
        return thread

    def sent() -> int:
        return sum("sent" in line for line in lines)

    with server(settings, 8467):
        network.slow(6 * 1024)
        first = start(robot, 8467)
        listening = listen(first)
        until(lambda: sent() >= 2)
        network.switch(False)
        time.sleep(1.5)
        assert not answer.exists()
        network.switch(True)
        now = sent()
        until(lambda: sent() > now)
        # The computer of the robot loses its power.
        first.send_signal(signal.SIGKILL)
        first.wait()
        listening.join()

        second = start(robot, 8467, "--once")
        listening = listen(second)
        assert second.wait(60) == 0
        listening.join()

        assert json.loads(answer.read_text())["state"] == "stored"
        [row] = httpx.get("http://127.0.0.1:8467/recordings", headers=reader).json()
        link = httpx.get(f"http://127.0.0.1:8467/recordings/{row['id']}/file", headers=reader).headers[
            "location"
        ]
        assert httpx.get(link).content == (robot / row["name"] / "drive_0.mcap").read_bytes()
    # Only the part that was on its way at the end of the program can come a second time.
    assert PARTS <= sent() <= PARTS + 1


def test_a_robot_can_start_before_the_server(settings: Settings, robot: Path, network: Network) -> None:
    program = start(robot, 8468)
    time.sleep(1.5)
    with server(settings, 8468):
        until((robot / "drive_20261227T010203Z" / "upload.json").exists)
    program.send_signal(signal.SIGTERM)
    assert program.wait(5) == 0


def test_a_file_that_the_server_refuses_is_not_sent_again(
    settings: Settings, robot: Path, network: Network
) -> None:
    [file] = robot.glob("*/*.mcap")
    file.write_text("no recording")
    with server(settings, 8469):
        program = start(robot, 8469, "--once")
        output = program.communicate(timeout=30)
        assert program.returncode == 0, output
        answer = json.loads((file.parent / "upload.json").read_text())
        assert (answer["state"], bool(answer["refusal"])) == ("refused", True)
        program = start(robot, 8469, "--once")
        assert program.communicate(timeout=30)[0] == ""


def test_a_wrong_token_is_an_error_that_can_be_repaired(
    settings: Settings, robot: Path, network: Network
) -> None:
    with psycopg.connect(settings.database) as connection:
        connection.execute("UPDATE robots SET token_hash = 'other'")
    with server(settings, 8470):
        program = start(robot, 8470, "--once")
        assert "does not know the token" in program.communicate(timeout=30)[1]
        assert program.returncode == 1
    assert not list(robot.glob("*/upload.json"))
