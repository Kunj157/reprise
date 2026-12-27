"""Read the version and the release notes from CHANGELOG.md.

changelog.py version    print the newest version, fail if there is none
changelog.py notes      print the notes of the newest version
changelog.py check      fail if the changelog is not ready for a release
"""

import re
import sys
from pathlib import Path

HEADING = re.compile(r"^## \[(?P<name>[^\]]+)\](?: - (?P<date>\d{4}-\d{2}-\d{2}))?\s*$", re.M)
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


class ChangelogError(Exception):
    pass


def sections(text: str) -> list[tuple[str, str | None, str]]:
    """Return (name, date, body) for each second-level heading, newest first."""
    found = list(HEADING.finditer(text))
    ends = [m.start() for m in found[1:]] + [len(text)]
    return [(m["name"], m["date"], text[m.end() : end].strip()) for m, end in zip(found, ends, strict=True)]


def newest(text: str) -> tuple[str, str, str]:
    """Return the newest released section, and refuse a changelog that is not ready."""
    released = []
    for name, date, body in sections(text):
        if name == "Unreleased":
            if body:
                raise ChangelogError("The Unreleased section has entries. Move them to a version first.")
            continue
        if not SEMVER.match(name):
            raise ChangelogError(f"{name!r} is not a version like 1.2.3.")
        if not date:
            raise ChangelogError(f"Version {name} has no date.")
        if not body:
            raise ChangelogError(f"Version {name} has no entries.")
        released.append((name, date, body))
    if not released:
        raise ChangelogError("The changelog has no released version.")
    order = [tuple(map(int, name.split("."))) for name, _, _ in released]
    if order != sorted(set(order), reverse=True):
        raise ChangelogError("Versions must go from new to old, and each one only once.")
    return released[0]


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in {"version", "notes", "check"}:
        print(__doc__, file=sys.stderr)
        return 2
    text = (Path(__file__).parent.parent / "CHANGELOG.md").read_text(encoding="utf-8")
    try:
        version, date, body = newest(text)
    except ChangelogError as error:
        print(f"CHANGELOG.md: {error}", file=sys.stderr)
        return 1
    print({"version": version, "notes": body, "check": f"Ready: {version} ({date})"}[argv[1]])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
