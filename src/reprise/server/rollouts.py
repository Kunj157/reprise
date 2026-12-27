"""Rollouts: people start them, robots ask for their release and report each drive."""

import hashlib
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from psycopg import Connection
from psycopg.errors import UniqueViolation
from psycopg.rows import DictRow
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from reprise.evidence import Decision, Rule
from reprise.rollout import assess, order, reached

Row = dict[str, Any]
RULE = Rule()


class NewRollout(BaseModel):
    release: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.+-]{0,99}$")
    settings: str = Field(min_length=1, max_length=1_000_000)
    """Text of the Nav2 settings of this release."""
    gate: dict[str, Any]
    """The report of `reprise gate --report`. Only a release that passed can go to robots."""
    stages: list[Annotated[int, Field(ge=1, le=100)]] = [1, 25, 100]
    """Share of the robots in percent. Each stage has at least one robot."""


class NewDrive(BaseModel):
    id: UUID
    """The robot invents it, so that a repeated report counts once."""
    release: str = Field(max_length=100)
    result: str = Field(pattern="^(succeeded|aborted|canceled)$")
    """A canceled drive says nothing about the release, so it does not count."""
    failed_step: str | None = Field(default=None, max_length=100)


def router(pool: ConnectionPool[Connection[DictRow]], reader: Any, manager: Any, robot: Any) -> APIRouter:
    routes = APIRouter()
    Robot = Annotated[str, Depends(robot)]

    @routes.post("/rollouts", status_code=201, dependencies=[Depends(manager)])
    def start(new: NewRollout) -> Row:
        if new.gate.get("decision") != Decision.PASS:
            raise HTTPException(422, "The gate did not let this release pass.")
        if new.gate.get("fixed_runs") is not None:
            raise HTTPException(
                422, "This report is a measurement with a fixed number of drives, not a gate."
            )
        if new.gate.get("settings_sha256") != hashlib.sha256(new.settings.encode()).hexdigest():
            raise HTTPException(422, "The gate tested other settings.")
        if new.stages != sorted(set(new.stages)) or new.stages[-1:] != [100]:
            raise HTTPException(422, "The stages must grow, and the last one must be 100.")
        with pool.connection() as connection:
            names = [
                row["name"]
                for row in connection.execute("SELECT name FROM robots WHERE takes_releases").fetchall()
            ]
            if not names:
                raise HTTPException(409, "The server knows no robot that takes releases.")
            known = connection.execute(
                """INSERT INTO releases (name, settings) VALUES (%s, %s)
                ON CONFLICT (name) DO UPDATE SET name = excluded.name RETURNING settings""",
                (new.release, new.settings),
            ).fetchone()
            assert known is not None
            if known["settings"] != new.settings:
                raise HTTPException(409, "A release with this name and other settings exists already.")
            try:
                row = connection.execute(
                    """INSERT INTO rollouts (release, previous, stages, robots)
                    VALUES (%s, %s, %s, %s) RETURNING *""",
                    (new.release, _current(connection), new.stages, order(names, new.release)),
                ).fetchone()
            except UniqueViolation as error:
                raise HTTPException(409, "Another rollout is running.") from error
            assert row is not None
            return _shown(connection, row)

    @routes.post("/rollouts/{number}/stop", dependencies=[Depends(manager)])
    def stop(number: int) -> Row:
        """A person takes the release back."""
        with pool.connection() as connection:
            row = connection.execute(
                "SELECT * FROM rollouts WHERE id = %s AND state = 'running' FOR UPDATE", (number,)
            ).fetchone()
            if not row:
                raise HTTPException(409, "This rollout is not running.")
            return _shown(connection, _end(connection, number, "rolled back", "A person stopped it"))

    @routes.get("/rollouts", dependencies=[Depends(reader)])
    def rollouts() -> list[Row]:
        with pool.connection() as connection:
            rows = connection.execute("SELECT * FROM rollouts ORDER BY id DESC LIMIT 50").fetchall()
            return [_shown(connection, row) for row in rows]

    @routes.get("/robot/release")
    def release(name: Robot) -> Row:
        """The release that this robot must run now. A robot asks before each drive."""
        with pool.connection() as connection:
            wanted = _wanted(connection, name)
            if wanted is None:
                raise HTTPException(404, "There is no release for this robot yet.")
            row = connection.execute(
                "SELECT name, settings FROM releases WHERE name = %s", (wanted,)
            ).fetchone()
        assert row is not None
        return row

    @routes.post("/robot/drives", status_code=201)
    def report(drive: NewDrive, name: Robot) -> Row:
        with pool.connection() as connection:
            # The lock puts reports into one order, so that two of them cannot both end a stage.
            rollout = connection.execute(
                "SELECT * FROM rollouts WHERE state = 'running' FOR UPDATE"
            ).fetchone()
            counts = (
                rollout is not None
                and drive.result != "canceled"
                and drive.release == rollout["release"]
                and name in reached(rollout["robots"], rollout["stages"][rollout["stage"]])
            )
            new = connection.execute(
                """INSERT INTO drives (id, robot, release, result, failed_step, rollout, stage)
                VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (id) DO NOTHING RETURNING id""",
                (
                    drive.id, name, drive.release, drive.result, drive.failed_step,
                    rollout["id"] if rollout and counts else None,
                    rollout["stage"] if rollout and counts else None,
                ),
            ).fetchone()  # fmt: skip
            if new and rollout and counts:
                _advance(connection, rollout)
            return {"release": _wanted(connection, name)}

    return routes


def _current(connection: Connection[DictRow]) -> str | None:
    row = connection.execute(
        "SELECT release FROM rollouts WHERE state = 'done' ORDER BY ended DESC, id DESC LIMIT 1"
    ).fetchone()
    return row["release"] if row else None


def _wanted(connection: Connection[DictRow], robot: str) -> str | None:
    row = connection.execute("SELECT * FROM rollouts WHERE state = 'running'").fetchone()
    if row and robot in reached(row["robots"], row["stages"][row["stage"]]):
        return str(row["release"])
    return _current(connection)


def _drives(connection: Connection[DictRow], rollout: int) -> list[Row]:
    return connection.execute(
        "SELECT robot, stage, result, failed_step, created FROM drives WHERE rollout = %s ORDER BY number",
        (rollout,),
    ).fetchall()


def _advance(connection: Connection[DictRow], rollout: Row) -> None:
    stage = rollout["stage"]
    drives = [
        (one["robot"], one["result"] == "succeeded")
        for one in _drives(connection, rollout["id"])
        if one["stage"] == stage
    ]
    decision = assess(drives, reached(rollout["robots"], rollout["stages"][stage]), RULE)
    if decision is Decision.BLOCKED:
        goals = sum(goal for _, goal in drives)
        reason = f"{goals} of {len(drives)} drives in stage {stage + 1} reached the goal"
        _end(connection, rollout["id"], "rolled back", reason)
    elif decision is Decision.PASS and stage + 1 == len(rollout["stages"]):
        _end(connection, rollout["id"], "done", None)
    elif decision is Decision.PASS:
        connection.execute("UPDATE rollouts SET stage = stage + 1 WHERE id = %s", (rollout["id"],))


def _end(connection: Connection[DictRow], number: int, state: str, reason: str | None) -> Row:
    row = connection.execute(
        "UPDATE rollouts SET state = %s, reason = %s, ended = now() WHERE id = %s RETURNING *",
        (state, reason, number),
    ).fetchone()
    assert row is not None
    return row


def _shown(connection: Connection[DictRow], row: Row) -> Row:
    """Add the robots and the drives of each stage."""
    drives = _drives(connection, row["id"])
    stages = []
    for number, percent in enumerate(row["stages"]):
        own = [one for one in drives if one["stage"] == number]
        stages.append(
            {
                "percent": percent,
                "robots": reached(row["robots"], percent),
                "goals": sum(one["result"] == "succeeded" for one in own),
                "drives": [
                    {key: one[key] for key in ("robot", "result", "failed_step", "created")} for one in own
                ],
            }
        )
    return row | {"stages": stages}
