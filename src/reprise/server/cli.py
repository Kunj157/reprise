"""The command `reprise-server`."""

import argparse
import re
import secrets
import tempfile
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from reprise.server.app import create_app, hash_of, key_of
from reprise.server.database import migrate
from reprise.server.groups import sort_in
from reprise.server.inspect import inspect
from reprise.server.settings import Settings, from_environment
from reprise.server.store import Store


def main() -> None:
    parser = argparse.ArgumentParser(prog="reprise-server", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="start the server")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    robot = commands.add_parser("add-robot", help="make a token for a robot, or replace its old one")
    robot.add_argument("name")
    robot.add_argument(
        "--no-releases",
        action="store_true",
        help="it only sends recordings, so new rollouts do not wait for it",
    )
    commands.add_parser("triage", help="examine all stored recordings again, for example after a new rule")
    arguments = parser.parse_args()
    settings = from_environment()

    if arguments.command == "serve":
        import uvicorn

        uvicorn.run(create_app(settings), host=arguments.host, port=arguments.port)
        return
    if arguments.command == "triage":
        print(f"{triage(settings)} recordings examined")
        return
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", arguments.name):
        parser.error("A name has only letters, digits, dots, dashes and underscores.")
    token = secrets.token_urlsafe(32)
    with psycopg.connect(settings.database) as connection:
        migrate(connection)
        connection.execute(
            "INSERT INTO robots (name, token_hash, takes_releases) VALUES (%s, %s, %s) ON CONFLICT (name) "
            "DO UPDATE SET token_hash = excluded.token_hash, takes_releases = excluded.takes_releases",
            (arguments.name, hash_of(token), not arguments.no_releases),
        )
    # The database keeps only a hash, so this is the only time that the token is visible.
    print(token)


def triage(settings: Settings) -> int:
    """Make all groups new, in one step: other programs see the old groups until the end."""
    store = Store(settings)
    with psycopg.connect(settings.database, row_factory=dict_row) as connection:
        migrate(connection)
        # New recordings wait here, so none of them lands in an old group.
        connection.execute("LOCK TABLE recordings IN SHARE ROW EXCLUSIVE MODE")
        connection.execute("UPDATE recordings SET group_id = NULL")
        connection.execute("DELETE FROM groups")
        rows = connection.execute(
            "SELECT * FROM recordings WHERE state = 'stored' ORDER BY created, id"
        ).fetchall()
        for row in rows:
            with tempfile.TemporaryDirectory() as folder:
                file = Path(folder) / "recording.mcap"
                store.fetch(key_of(row), file)
                sort_in(
                    connection, row["id"], inspect(file, row["size"], row["sha256"]), bool(row["rebuild_of"])
                )
    return len(rows)
