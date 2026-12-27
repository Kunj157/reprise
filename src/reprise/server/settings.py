"""The settings of the server. They come from environment variables."""

import os
from dataclasses import dataclass

MEGABYTE = 1024 * 1024


@dataclass(frozen=True)
class Settings:
    database: str
    store: str
    """Address of the S3 storage for the server."""
    store_public: str
    """Address of the same storage for the robots. The links that they get point there."""
    store_key: str
    store_secret: str
    bucket: str
    read_token: str
    """People and tools that look at recordings send this token. Robots have their own."""
    max_bytes: int = 500 * MEGABYTE
    part_bytes: int = 8 * MEGABYTE
    """S3 takes no part below 5 MB, apart from the last one."""
    link_seconds: int = 3600
    release_token: str | None = None
    """Who starts and stops rollouts sends this token. Without it, the server has no rollouts."""
    web: str | None = None
    """Folder with the built web app."""


def from_environment() -> Settings:
    def need(name: str) -> str:
        value = os.environ.get(name, "")
        if not value:
            raise SystemExit(f"{name} is not set.")
        return value

    store = need("REPRISE_STORE")
    return Settings(
        database=need("REPRISE_DATABASE"),
        store=store,
        store_public=os.environ.get("REPRISE_STORE_PUBLIC") or store,
        store_key=need("REPRISE_STORE_KEY"),
        store_secret=need("REPRISE_STORE_SECRET"),
        bucket=os.environ.get("REPRISE_BUCKET") or "recordings",
        read_token=need("REPRISE_READ_TOKEN"),
        release_token=os.environ.get("REPRISE_RELEASE_TOKEN") or None,
        web=os.environ.get("REPRISE_WEB") or None,
    )
