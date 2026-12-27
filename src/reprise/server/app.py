"""The HTTP interface of the server."""

import hashlib
import hmac
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from psycopg import Connection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from reprise.geometry import Pose
from reprise.recording import RecordingError, read
from reprise.server import rollouts
from reprise.server.database import migrate
from reprise.server.groups import sort_in
from reprise.server.inspect import BadTransfer, Refused, inspect
from reprise.server.settings import Settings
from reprise.server.store import Store
from reprise.signature import DriveEnd
from reprise.view import VERSION as VIEW
from reprise.view import write

Row = dict[str, Any]
SHOWN = (
    "id, robot, name, release, size, sha256, state, refusal, created, checked, "
    "result, failed_step, place, goal, seconds, kind, reason, spot, map, group_id, rebuild_of"
)


class NewRecording(BaseModel):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")
    release: str = Field(min_length=1, max_length=200)
    """Version of the robot software that made this drive."""
    settings: str = Field(max_length=1_000_000)
    """Text of the Nav2 settings of the robot."""
    size: int = Field(gt=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    rebuild_of: UUID | None = None
    """The recording that this simulated drive repeats."""


def hash_of(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def key_of(row: Row) -> str:
    return f"{row['id']}.mcap"


def create_app(settings: Settings) -> FastAPI:
    store = Store(settings)
    pool: ConnectionPool[Connection[DictRow]] = ConnectionPool(
        settings.database, kwargs={"row_factory": dict_row}, open=False, min_size=1, max_size=10
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        with pool:
            with pool.connection() as connection:
                migrate(connection)
            store.prepare()
            yield

    app = FastAPI(title="Reprise", lifespan=lifespan)
    bearer = HTTPBearer()
    Token = Annotated[HTTPAuthorizationCredentials, Depends(bearer)]

    def robot(token: Token) -> str:
        with pool.connection() as connection:
            row = connection.execute(
                "SELECT name FROM robots WHERE token_hash = %s", (hash_of(token.credentials),)
            ).fetchone()
        if not row:
            raise HTTPException(401, "This token belongs to no robot.")
        return str(row["name"])

    def reader(token: Token) -> None:
        if not hmac.compare_digest(token.credentials.encode(), settings.read_token.encode()):
            raise HTTPException(401, "This token cannot read recordings.")

    def manager(token: Token) -> None:
        # Without a token for releases, nobody can start a rollout.
        known = settings.release_token
        if not known or not hmac.compare_digest(token.credentials.encode(), known.encode()):
            raise HTTPException(401, "This token cannot start or stop a rollout.")

    Robot = Annotated[str, Depends(robot)]
    app.include_router(rollouts.router(pool, reader, manager, robot))

    def state_of(row: Row) -> Row:
        """Say what the robot still has to send."""
        answer: Row = {"id": row["id"], "state": row["state"], "refusal": row["refusal"], "missing": []}
        if row["state"] != "uploading":
            return answer
        arrived = store.parts(key_of(row), row["upload"])
        for number, size in _sizes(row).items() if arrived is not None else ():
            if arrived is None or arrived.get(number, ("", -1))[1] != size:
                link = store.part_link(key_of(row), row["upload"], number)
                first = (number - 1) * row["part_size"]
                answer["missing"].append({"number": number, "first_byte": first, "size": size, "link": link})
        return answer

    @app.get("/health")
    def health() -> dict[str, str]:
        with pool.connection() as connection:
            connection.execute("SELECT 1")
        store.ready()
        return {"state": "ok"}

    @app.post("/uploads", status_code=201)
    def begin(new: NewRecording, name: Robot, response: Response) -> Row:
        """Announce a file. The same file gives the same upload, so a robot can always ask again."""
        if new.size > settings.max_bytes:
            raise HTTPException(413, f"A recording can have at most {settings.max_bytes} bytes.")
        find = "SELECT * FROM recordings WHERE robot = %s AND sha256 = %s"
        with pool.connection() as connection:
            row = connection.execute(find, (name, new.sha256)).fetchone()
            if not row:
                if (
                    new.rebuild_of
                    and not connection.execute(
                        "SELECT 1 FROM recordings WHERE id = %s AND state = 'stored' AND rebuild_of IS NULL",
                        (new.rebuild_of,),
                    ).fetchone()
                ):
                    raise HTTPException(422, "The server has no such original recording.")
                identity = uuid4()
                upload = store.begin(f"{identity}.mcap")
                row = connection.execute(
                    """INSERT INTO recordings
                    (id, robot, name, release, settings, sha256, size, part_size, upload, rebuild_of)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING RETURNING *""",
                    (
                        identity, name, new.name, new.release, new.settings,
                        new.sha256, new.size, settings.part_bytes, upload, new.rebuild_of,
                    ),
                ).fetchone()  # fmt: skip
                if row:
                    return state_of(row)
                # The same robot asked twice at the same time, and the other request was faster.
                store.drop(f"{identity}.mcap", upload)
                row = connection.execute(find, (name, new.sha256)).fetchone()
            assert row is not None
            if row["state"] == "uploading" and _lost(store, row):
                row = _restart(connection, store, row)
        response.status_code = 200
        return state_of(row)

    @app.get("/uploads/{identity}")
    def progress(identity: UUID, name: Robot) -> Row:
        with pool.connection() as connection:
            row = connection.execute(
                "SELECT * FROM recordings WHERE id = %s AND robot = %s", (identity, name)
            ).fetchone()
        if not row:
            raise HTTPException(404, "This robot has no such upload.")
        return state_of(row)

    @app.post("/uploads/{identity}/complete")
    def complete(identity: UUID, name: Robot) -> Row:
        """Join the parts and check the file. A second call gives the same answer."""
        with pool.connection() as connection:
            # The lock lets a second call wait until the first one has its result.
            row = connection.execute(
                "SELECT * FROM recordings WHERE id = %s AND robot = %s FOR UPDATE", (identity, name)
            ).fetchone()
            if not row:
                raise HTTPException(404, "This robot has no such upload.")
            if row["state"] != "uploading":
                return state_of(row)
            _join(store, row)
            with tempfile.TemporaryDirectory() as folder:
                file = Path(folder) / "recording.mcap"
                store.fetch(key_of(row), file)
                try:
                    facts = inspect(file, row["size"], row["sha256"])
                except BadTransfer:
                    return state_of(_restart(connection, store, row))
                except Refused as refused:
                    new = connection.execute(
                        "UPDATE recordings SET state = 'refused', refusal = %s, checked = now() "
                        "WHERE id = %s RETURNING *",
                        (str(refused), identity),
                    ).fetchone()
                    assert new is not None
                    # The result must be safe before the file goes.
                    connection.commit()
                    store.delete(key_of(row))
                    return state_of(new)
            end, goal = facts.end, facts.goal
            new = connection.execute(
                """UPDATE recordings SET state = 'stored', checked = now(), result = %s, failed_step = %s,
                place = %s, goal = %s, seconds = %s WHERE id = %s RETURNING *""",
                (
                    end.result,
                    end.failed_step,
                    [end.place.x, end.place.y, end.place.yaw] if end.place else None,
                    [goal.x, goal.y, goal.yaw] if goal else None,
                    facts.seconds,
                    identity,
                ),
            ).fetchone()
            assert new is not None
            sort_in(connection, identity, facts, new["rebuild_of"] is not None)
            return state_of(new)

    @app.get("/recordings", dependencies=[Depends(reader)])
    def recordings(
        robot: str | None = None,
        release: str | None = None,
        group: int | None = None,
        state: str = "stored",
        limit: Annotated[int, Query(ge=1, le=200)] = 50,
        skip: Annotated[int, Query(ge=0)] = 0,
    ) -> list[Row]:
        with pool.connection() as connection:
            return connection.execute(
                f"SELECT {SHOWN} FROM recordings WHERE state = %(state)s AND rebuild_of IS NULL "
                "AND (%(robot)s::text IS NULL OR robot = %(robot)s) "
                "AND (%(release)s::text IS NULL OR release = %(release)s) "
                "AND (%(group)s::int IS NULL OR group_id = %(group)s) "
                "ORDER BY created DESC, id LIMIT %(limit)s OFFSET %(skip)s",
                {
                    "state": state,
                    "robot": robot,
                    "release": release,
                    "group": group,
                    "limit": limit,
                    "skip": skip,
                },
            ).fetchall()

    @app.get("/groups", dependencies=[Depends(reader)])
    def groups() -> list[Row]:
        """All groups of similar failures, the one with the most failures first."""
        with pool.connection() as connection:
            return connection.execute(
                """SELECT groups.id, groups.kind, groups.failed_step, groups.map, groups.x, groups.y,
                    count(*) AS failures, count(DISTINCT robot) AS robots,
                    array_agg(DISTINCT release) AS releases,
                    min(recordings.created) AS first, max(recordings.created) AS last,
                    (array_agg(reason ORDER BY recordings.created DESC))[1] AS reason
                FROM groups JOIN recordings ON group_id = groups.id
                GROUP BY groups.id ORDER BY failures DESC, last DESC, groups.id"""
            ).fetchall()

    @app.get("/recordings/{identity}", dependencies=[Depends(reader)])
    def recording(identity: UUID) -> Row:
        with pool.connection() as connection:
            row = connection.execute(
                f"SELECT {SHOWN}, settings FROM recordings WHERE id = %s", (identity,)
            ).fetchone()
            if not row:
                raise HTTPException(404, "There is no such recording.")
            rebuilt = connection.execute(
                "SELECT id, result, failed_step, place, created FROM recordings "
                "WHERE rebuild_of = %s AND state = 'stored' ORDER BY created DESC, id LIMIT 1",
                (identity,),
            ).fetchone()
        if rebuilt:
            rebuilt["same"] = _end(row).same_as(_end(rebuilt))
        return row | {"rebuilt": rebuilt}

    @app.get("/recordings/{identity}/file", dependencies=[Depends(reader)])
    def file(identity: UUID) -> RedirectResponse:
        row = recording(identity)
        if row["state"] != "stored":
            raise HTTPException(409, f"This recording is {row['state']}.")
        return RedirectResponse(store.link(key_of(row), row["name"]), 307)

    @app.get("/recordings/{identity}/view", dependencies=[Depends(reader)])
    def view(identity: UUID) -> Response:
        """A file for the Rerun viewer. The first request makes it, and the storage keeps it."""
        row = recording(identity)
        if row["state"] != "stored":
            raise HTTPException(409, f"This recording is {row['state']}.")
        rebuilt = row["rebuilt"]
        key = f"{identity}-{rebuilt['id'] if rebuilt else 'alone'}-{VIEW}.rrd"
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "view.rrd"
            if store.exists(key):
                store.fetch(key, file)
            else:
                drives = []
                for one in (row, rebuilt) if rebuilt else (row,):
                    store.fetch(key_of(one), Path(folder) / key_of(one))
                    drives.append(read(Path(folder) / key_of(one)))
                try:
                    write(file, *drives)
                except RecordingError as error:
                    raise HTTPException(422, f"This recording has no view: {error}") from error
                store.save(key, file)
            return Response(file.read_bytes(), media_type="application/octet-stream")

    if settings.web:
        app.mount("/app", StaticFiles(directory=settings.web, html=True), name="app")
    return app


def _end(row: Row) -> DriveEnd:
    return DriveEnd(row["result"], row["failed_step"], Pose(*row["place"]) if row["place"] else None)


def _sizes(row: Row) -> dict[int, int]:
    size, part = row["size"], row["part_size"]
    return {number + 1: min(part, size - first) for number, first in enumerate(range(0, size, part))}


def _lost(store: Store, row: Row) -> bool:
    return store.parts(key_of(row), row["upload"]) is None and not store.exists(key_of(row))


def _restart(connection: Connection[DictRow], store: Store, row: Row) -> Row:
    """Begin the same upload again, without any part."""
    store.delete(key_of(row))
    new = connection.execute(
        "UPDATE recordings SET upload = %s WHERE id = %s AND state = 'uploading' RETURNING *",
        (store.begin(key_of(row)), row["id"]),
    ).fetchone()
    assert new is not None
    return new


def _join(store: Store, row: Row) -> None:
    parts = store.parts(key_of(row), row["upload"])
    if parts is None:
        # The server stopped after it joined the parts and before it saved the result.
        if store.exists(key_of(row)):
            return
        raise HTTPException(410, "The storage lost this upload. Announce the file again.")
    if {number: size for number, (_, size) in parts.items()} != _sizes(row):
        raise HTTPException(409, "Parts of the file are missing.")
    store.join(key_of(row), row["upload"], parts)
