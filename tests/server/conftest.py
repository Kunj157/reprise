"""These tests need a real database and a real storage: see `deploy/test.sh`."""

import os
import secrets
from collections.abc import Iterator
from dataclasses import replace

import psycopg
import pytest
from fastapi.testclient import TestClient

from reprise.server.app import create_app, hash_of
from reprise.server.database import migrate
from reprise.server.settings import Settings, from_environment


@pytest.fixture
def settings() -> Iterator[Settings]:
    if "REPRISE_DATABASE" not in os.environ:
        pytest.skip("needs a database and a storage, see deploy/test.sh")
    base = from_environment()
    name = f"test_{secrets.token_hex(6)}"
    with psycopg.connect(base.database, autocommit=True) as connection:
        connection.execute(f"CREATE DATABASE {name}")
    try:
        # 5 MB is the smallest part of S3. All tests share one bucket, because SeaweedFS reserves
        # disk space for each new one.
        yield replace(
            base,
            database=base.database.rsplit("/", 1)[0] + f"/{name}",
            part_bytes=5 * 1024 * 1024,
            max_bytes=20 * 1024 * 1024,
        )
    finally:
        with psycopg.connect(base.database, autocommit=True) as connection:
            connection.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with psycopg.connect(settings.database) as connection:
        migrate(connection)
        for robot in ("anna", "bert"):
            connection.execute(
                "INSERT INTO robots (name, token_hash) VALUES (%s, %s)", (robot, hash_of(f"{robot}-token"))
            )
    with TestClient(create_app(settings), follow_redirects=False) as client:
        yield client
