"""Put similar failures into one group: the same kind, the same failed step, the same map and a near place."""

from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow

from reprise.server.inspect import Facts
from reprise.triage import Kind

NEAR = 1.0  # metres
LOCK = 7_377_474  # two new failures of the same kind must not make two groups


def sort_in(connection: Connection[DictRow], recording: UUID, facts: Facts, rebuilt: bool = False) -> None:
    """Save what the triage found, and give the recording its group.

    A drive without a failure gets none. A rebuilt drive neither, because it is no new failure.
    """
    finding, step = facts.finding, facts.end.failed_step
    spot = finding.place
    x, y = (spot.x, spot.y) if spot else (None, None)
    group = None
    if finding.kind is not Kind.NONE and not rebuilt:
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
        values = {"kind": finding.kind, "step": step, "map": facts.map, "x": x, "y": y, "near": NEAR}
        same = """SELECT id FROM groups WHERE kind = %(kind)s AND map = %(map)s
            AND failed_step IS NOT DISTINCT FROM %(step)s"""
        if spot:
            same += """ AND sqrt((x - %(x)s) ^ 2 + (y - %(y)s) ^ 2) <= %(near)s
                ORDER BY (x - %(x)s) ^ 2 + (y - %(y)s) ^ 2, id LIMIT 1"""
        else:
            same += " AND x IS NULL ORDER BY id LIMIT 1"
        new = """INSERT INTO groups (kind, failed_step, map, x, y)
            VALUES (%(kind)s, %(step)s, %(map)s, %(x)s, %(y)s) RETURNING id"""
        row = connection.execute(same, values).fetchone() or connection.execute(new, values).fetchone()
        assert row is not None
        group = row["id"]
    connection.execute(
        "UPDATE recordings SET kind = %s, reason = %s, map = %s, spot = %s, group_id = %s WHERE id = %s",
        (finding.kind, finding.reason, facts.map, [x, y] if spot else None, group, recording),
    )
