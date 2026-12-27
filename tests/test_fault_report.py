import importlib.util
from pathlib import Path
from typing import Any

import pytest

FILE = Path(__file__).parent.parent / "experiments" / "sensor_faults" / "report.py"
spec = importlib.util.spec_from_file_location("sensor_faults_report", FILE)
assert spec and spec.loader
faults = importlib.util.module_from_spec(spec)
spec.loader.exec_module(faults)


def results(runs: int = 10) -> dict[str, dict[str, Any]]:
    """Each run ends as the plan says."""
    good = {}
    for case, fails in faults.FAILS.items():
        end = {"result": "aborted" if fails else "succeeded", "failed_step": None, "place": None}
        found = [] if case == "clear" else [{}]
        for run in range(1, runs + 1):
            good[f"{case}-{run}"] = {
                "original": end, "rebuilt": end, "same": True, "boxes": 0,
                "true_faults": found, "found_faults": found, "errors": {"start": 0.1} if found else {},
            }  # fmt: skip
    return good


def test_all_runs_as_planned_pass() -> None:
    assert faults.report(results(), 10)[1]


def test_missing_runs_and_no_runs_do_not_pass() -> None:
    assert not faults.report(results(7), 10)[1]
    with pytest.raises(ValueError, match="no runs"):
        faults.report({}, 0)


def test_too_many_wrong_sizes_fail() -> None:
    some = results()
    for run in (1, 2):
        some[f"late-{run}"] = some[f"late-{run}"] | {"errors": {"start": 0.1, "delay": 0.2}}
    text, passed = faults.report(some, 10)
    assert not passed
    assert "| late | 10 of 10 | 8 of 10 | 10 of 10 | FAIL |" in text
