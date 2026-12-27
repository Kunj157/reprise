"""Put all results together and check them against the limits of the plan."""

import argparse
import json
from pathlib import Path
from typing import Any

RUNS = 10
ORIGINAL_LIMIT = 9
REBUILT_LIMIT = 8
CLEARED_LIMIT = 9
SIZE_LIMIT = 0.10  # metres
CASES = ("closed", "narrow", "wide", "clear")


def report(results: list[dict[str, Any]]) -> tuple[str, bool]:
    checks: list[tuple[str, str, str, bool]] = []

    def count(name: str, case: str, key: str, limit: int) -> None:
        good = sum(bool(result.get(key)) for result in results if result["case"] == case)
        checks.append((name, f"{good} of {RUNS}", f"at least {limit}", good >= limit))

    for case in CASES:
        count(f"{case}: original as expected", case, "original_as_expected", ORIGINAL_LIMIT)
    for case in CASES:
        count(f"{case}: rebuilt drive ends in the same way", case, "rebuilt_as_wanted", REBUILT_LIMIT)
    count("closed: free way without the box", "closed", "cleared_reached_goal", CLEARED_LIMIT)
    for key, name in (("face_error", "position of the visible face"), ("width_error", "visible width")):
        errors = [result[key] for result in results if key in result]
        good = sum(error is not None and error <= SIZE_LIMIT for error in errors)
        worst = max((error for error in errors if error is not None), default=float("nan"))
        checks.append(
            (f"box: {name}", f"{good} of {3 * RUNS}, worst {worst:.3f} m", "all, 0.10 m", good == 3 * RUNS)
        )

    passed = all(check[-1] for check in checks)
    lines = ["| Check | Result | Limit | |", "|---|---|---|---|"]
    lines += [
        f"| {name} | {value} | {limit} | {'pass' if ok else 'FAIL'} |" for name, value, limit, ok in checks
    ]
    lines += ["", "| Case | Run | Original | Rebuilt | Boxes | Face error | Width error | Without the box |"]
    lines += ["|---|---|---|---|---|---|---|---|"]
    for result in sorted(results, key=lambda one: (CASES.index(one["case"]), one["run"])):
        cleared = result.get("cleared_reached_goal")
        lines.append(
            f"| {result['case']} | {result['run']} | {_end(result['original'])} | {_end(result['rebuilt'])} "
            f"| {result['obstacles']} | {result.get('face_error', '')} | {result.get('width_error', '')} "
            f"| {'' if cleared is None else 'goal' if cleared else 'no goal'} |"
        )
    return "\n".join(lines) + "\n", passed


def _end(end: dict[str, Any] | None) -> str:
    if end is None:
        return "simulation error"
    if end["failed_step"] is None:
        return str(end["result"])
    place = end["place"]
    return f"{end['result']}, {end['failed_step']} at ({place['x']:.2f}, {place['y']:.2f})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="folder with one folder CASE-RUN for each pair")
    folder = parser.parse_args().folder
    results = []
    for file in folder.glob("*/result.json"):
        run = int(file.parent.name.rsplit("-", 1)[1])
        results.append(json.loads(file.read_text()) | {"run": run})
    text, passed = report(results)
    print(text)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
