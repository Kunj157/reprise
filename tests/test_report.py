import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parents[1] / "experiments" / "blocked_door"))
from report import CASES, report


def good_results() -> list[dict[str, Any]]:
    end = {"result": "succeeded", "failed_step": None, "place": None}
    results = []
    for case in CASES:
        for run in range(1, 11):
            result = {"case": case, "run": run, "original": end, "rebuilt": end, "obstacles": 1}
            result |= {"original_as_expected": True, "rebuilt_as_wanted": True}
            if case != "clear":
                result |= {"face_error": 0.02, "width_error": 0.1}
            if case == "closed":
                result["cleared_reached_goal"] = True
            results.append(result)
    return results


def test_all_good_runs_pass() -> None:
    assert report(good_results())[1]


def test_a_missing_run_counts_as_a_bad_run() -> None:
    results = good_results()
    assert not report([result for result in results if (result["case"], result["run"]) != ("closed", 3)])[1]


def test_two_bad_rebuilds_are_allowed_and_three_are_not() -> None:
    results = good_results()
    narrow = [result for result in results if result["case"] == "narrow"]
    narrow[0]["rebuilt_as_wanted"] = narrow[1]["rebuilt_as_wanted"] = False
    assert report(results)[1]
    narrow[2]["rebuilt_as_wanted"] = False
    text, passed = report(results)
    assert not passed
    assert "| narrow: rebuilt drive ends in the same way | 7 of 10 | at least 8 | FAIL |" in text


def test_a_box_that_was_not_found_fails_the_position_check() -> None:
    results = good_results()
    results[0]["face_error"] = None
    assert not report(results)[1]
    results[0]["face_error"] = 0.11
    assert not report(results)[1]
