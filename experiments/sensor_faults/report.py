"""Put all results together and check them against the limits of the plan: report.py FOLDER RUNS"""

import json
import sys
from pathlib import Path
from typing import Any

FAILS = {"late": True, "shift": True, "turn": True, "slow": False, "clear": False}
ORIGINAL_LIMIT = 0.9  # share of the runs in each case
REBUILT_LIMIT = 0.8
FOUND_LIMIT = 0.9
ERRORS = {"start": (0.30, "m"), "delay": (0.10, "s"), "way": (0.30, "m"), "turn": (0.15, "rad")}


def judge(case: str, result: dict[str, Any]) -> dict[str, bool]:
    """A run counts as good only if its original did what the case says."""
    original = result["original"]
    expected = bool(original) and (original["result"] == ("aborted" if FAILS[case] else "succeeded"))
    if case == "clear":
        found = not result["found_faults"]
    else:
        errors = result["errors"]
        found = bool(errors) and all(value <= ERRORS[name][0] for name, value in errors.items())
    same = bool(result["same"])
    if case == "shift":
        # Chance decides which step of Nav2 fails first after such a jump. The plan has the reason.
        same = bool(result["rebuilt"]) and result["rebuilt"]["result"] == "aborted"
    return {"original": expected, "found": found, "rebuilt": expected and same}


def report(results: dict[str, dict[str, Any]], runs: int) -> tuple[str, bool]:
    """Runs that are missing count as bad, because `runs` is fixed."""
    if runs < 1:
        raise ValueError("A report about no runs would always pass.")
    judged = {name: judge(name.rsplit("-", 1)[0], result) for name, result in results.items()}
    lines = ["| Case | Original as expected | Fault found | Rebuilt drive ends in the same way | |"]
    lines += ["|---|---|---|---|---|"]
    passed = True
    for case in FAILS:
        good = [one for name, one in judged.items() if name.rsplit("-", 1)[0] == case]
        counts = [sum(one[key] for one in good) for key in ("original", "found", "rebuilt")]
        limits = (ORIGINAL_LIMIT, FOUND_LIMIT, REBUILT_LIMIT)
        fits = all(count >= limit * runs for count, limit in zip(counts, limits, strict=True))
        passed = passed and fits
        lines.append(
            f"| {case} | {' | '.join(f'{n} of {runs}' for n in counts)} | {'pass' if fits else 'FAIL'} |"
        )
    lines += ["", "| Run | Original | Rebuilt | Boxes | Errors |", "|---|---|---|---|---|"]
    for name, result in sorted(results.items()):
        errors = ", ".join(f"{key} {value:.2f} {ERRORS[key][1]}" for key, value in result["errors"].items())
        if not result["errors"] and (result["true_faults"] or result["found_faults"]):
            errors = f"found {len(result['found_faults'])} faults"
        ends = f"{_end(result['original'])} | {_end(result['rebuilt'])}"
        lines.append(f"| {name} | {ends} | {result['boxes']} | {errors} |")
    return "\n".join(lines) + "\n", passed


def _end(end: dict[str, Any] | None) -> str:
    if end is None:
        return "simulation error"
    if end["place"] is None:
        return str(end["result"])
    place = f"({end['place']['x']:.2f}, {end['place']['y']:.2f})"
    return f"{end['result']}, {end['failed_step'] or 'no failed step'} at {place}"


def main() -> int:
    folder, runs = Path(sys.argv[1]), int(sys.argv[2])
    results = {file.parent.name: json.loads(file.read_text()) for file in folder.glob("*/result.json")}
    text, passed = report(results, runs)
    print(text)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
