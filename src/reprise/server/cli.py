"""The command `reprise-server`."""

import argparse
import re
import secrets

import psycopg

from reprise.server.app import create_app, hash_of
from reprise.server.database import migrate
from reprise.server.settings import from_environment


def main() -> None:
    parser = argparse.ArgumentParser(prog="reprise-server", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="start the server")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    robot = commands.add_parser("add-robot", help="make a token for a robot, or replace its old one")
    robot.add_argument("name")
    arguments = parser.parse_args()
    settings = from_environment()

    if arguments.command == "serve":
        import uvicorn

        uvicorn.run(create_app(settings), host=arguments.host, port=arguments.port)
        return
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", arguments.name):
        parser.error("A name has only letters, digits, dots, dashes and underscores.")
    token = secrets.token_urlsafe(32)
    with psycopg.connect(settings.database) as connection:
        migrate(connection)
        connection.execute(
            "INSERT INTO robots (name, token_hash) VALUES (%s, %s) "
            "ON CONFLICT (name) DO UPDATE SET token_hash = excluded.token_hash",
            (arguments.name, hash_of(token)),
        )
    # The database keeps only a hash, so this is the only time that the token is visible.
    print(token)
