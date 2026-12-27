"""Bring the database to the newest form."""

from importlib.resources import files

from psycopg import Connection

LOCK = 7_377_473  # any number, but the same one for all servers


def migrate(connection: Connection[object]) -> list[str]:
    """Run each new file of `migrations` one time, also if two servers start together."""
    done = []
    with connection.transaction():
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
        connection.execute("CREATE TABLE IF NOT EXISTS migrations (name text PRIMARY KEY)")
        for file in sorted(
            files("reprise.server").joinpath("migrations").iterdir(), key=lambda one: one.name
        ):
            if not file.name.endswith(".sql"):
                continue
            new = connection.execute(
                "INSERT INTO migrations VALUES (%s) ON CONFLICT DO NOTHING RETURNING name", (file.name,)
            ).fetchone()
            if new:
                connection.execute(file.read_bytes())
                done.append(file.name)
    return done
