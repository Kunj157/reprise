"""Take the results of all proof runs from the plan, so that the page and the plan show the same numbers."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
RUN = re.compile(r"^### Run (\d+): .*$", re.MULTILINE)
LINK = re.compile(r"https://github\.com/Kunj157/reprise/actions/runs/\d+")


def main() -> None:
    plan = (ROOT / "docs" / "first-proof.md").read_text()
    runs = []
    for found in RUN.finditer(plan):
        part = plan[found.end() :].split("\n### ")[0].split("\n## ")[0]
        table = part[part.index("| Check |") :].split("\n\n")[0].splitlines()[2:]
        checks = []
        for line in table:
            name, result, limit, verdict = (cell.strip() for cell in line.strip("|").split("|"))
            checks.append({"name": name, "result": result, "limit": limit, "passed": verdict == "pass"})
        link = LINK.search(part)
        assert link
        runs.append({"run": int(found[1]), "link": link[0], "checks": checks})
    assert runs
    (ROOT / "site" / "data" / "proof.json").write_text(json.dumps({"runs": runs}, indent=1) + "\n")


if __name__ == "__main__":
    main()
