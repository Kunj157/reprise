"""How often does the gate decide wrong? report.py RELEASES.json FOLDER

FOLDER has the files NUMBER-1.json, NUMBER-2.json and NUMBER-3.json for each release, with the end of each
drive in its order.

The drives of a release form three blocks. The gate sees one block and decides. The other two blocks say what
the release really is. Each block takes its turn, so each release gives three decisions.
"""

import json
import sys
from collections import Counter
from pathlib import Path

from scipy.stats import beta

from reprise.evidence import Decision, Rule

BLOCKS = 3
BLOCK = 10
GOOD = 0.95  # share of goals from which a release counts as good
BAD = 0.5  # and up to which it counts as faulty
LIMIT = 0.10
CONFIDENCE = 0.95


def decide(rule: Rule, goals: list[bool]) -> tuple[Decision, int]:
    """Let the gate see one drive after the other, as in a real check."""
    for number in range(1, rule.most + 1):
        reached = sum(goals[:number])
        decision = rule.decide(reached, number - reached)
        if decision is not Decision.UNDECIDED:
            return decision, number
    return Decision.UNDECIDED, rule.most


def class_of(goals: list[bool]) -> str:
    share = sum(goals) / len(goals)
    return "good" if share >= GOOD else "faulty" if share <= BAD else "between"


def highest(wrong: int, total: int) -> float:
    """Return the exact upper bound of Clopper and Pearson for a rate."""
    return 1.0 if wrong == total else float(beta.ppf(CONFIDENCE, wrong + 1, total - wrong))


def report(releases: list[dict[str, float]], ends: dict[int, list[bool]]) -> tuple[str, bool]:
    rule = Rule()
    decisions: dict[str, Counter[Decision]] = {name: Counter() for name in ("good", "between", "faulty")}
    wrong_in: dict[str, set[int]] = {"good": set(), "faulty": set()}
    seen_in: dict[str, set[int]] = {"good": set(), "faulty": set()}
    drives = Counter[str]()
    rows, missing = [], []
    for release in releases:
        number = int(release["release"])
        goals = ends.get(number, [])
        if len(goals) != BLOCKS * BLOCK:
            missing.append(number)
            continue
        found = []
        for block in range(BLOCKS):
            shown = goals[block * BLOCK : (block + 1) * BLOCK]
            rest = goals[: block * BLOCK] + goals[(block + 1) * BLOCK :]
            truth, (decision, needed) = class_of(rest), decide(rule, shown)
            decisions[truth][decision] += 1
            drives[truth] += needed
            found.append(f"{truth}: {decision}")
            if truth != "between":
                seen_in[truth].add(number)
                if decision is (Decision.BLOCKED if truth == "good" else Decision.PASS):
                    wrong_in[truth].add(number)
        values = ", ".join(f"{name} {value}" for name, value in release.items() if name != "release")
        rows.append(f"| {number} | {values} | {sum(goals)} of {len(goals)} | {'; '.join(found)} |")

    lines = ["| Release is | Decisions | Pass | Blocked | Not enough evidence | Drives for one decision |"]
    lines += ["|---|---|---|---|---|---|"]
    for truth, counts in decisions.items():
        total = counts.total()
        parts = [counts[one] for one in (Decision.PASS, Decision.BLOCKED, Decision.UNDECIDED)]
        mean = f"{drives[truth] / total:.1f}" if total else ""
        lines.append(f"| {truth} | {total} | {' | '.join(map(str, parts))} | {mean} |")
    passed = not missing
    lines += ["", "| Error | Decisions | Rate | Releases with this error | Upper bound | Limit | |"]
    lines += ["|---|---|---|---|---|---|---|"]
    for name, truth, bad in (
        ("A good release is blocked", "good", Decision.BLOCKED),
        ("A faulty release passes", "faulty", Decision.PASS),
    ):
        wrong, total = decisions[truth][bad], decisions[truth].total()
        rate = wrong / total if total else 1.0
        fits = rate <= LIMIT
        passed = passed and fits
        # Three decisions about one release are not independent. So the bound counts releases, not decisions.
        bound = highest(len(wrong_in[truth]), len(seen_in[truth])) if seen_in[truth] else 1.0
        lines.append(
            f"| {name} | {wrong} of {total} | {rate:.1%} | {len(wrong_in[truth])} of {len(seen_in[truth])} "
            f"| {bound:.1%} | {LIMIT:.0%} | {'pass' if fits else 'FAIL'} |"
        )
    if missing:
        lines += ["", f"Releases without all drives: {', '.join(map(str, missing))}"]
    lines += ["", "| Release | Settings | Goals | Three decisions |", "|---|---|---|---|", *rows]
    return "\n".join(lines) + "\n", passed


def read(folder: Path, release: int) -> list[bool]:
    """Return if each drive reached the goal, or nothing if a block is missing or not complete."""
    goals = []
    for block in range(1, BLOCKS + 1):
        file = folder / f"{release}-{block}.json"
        drives = json.loads(file.read_text()) if file.exists() else []
        if len(drives) != BLOCK:
            return []
        goals += [drive["result"] == "succeeded" for drive in drives]
    return goals


def main() -> int:
    releases = json.loads(Path(sys.argv[1]).read_text())
    ends = {int(release["release"]): read(Path(sys.argv[2]), int(release["release"])) for release in releases}
    text, passed = report(releases, ends)
    print(text)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
