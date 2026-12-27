from reprise.evidence import Decision, Rule
from reprise.rollout import assess, order, reached

RULE = Rule()
ROBOTS = [f"robot-{number}" for number in range(8)]


def test_each_stage_has_at_least_one_robot_and_keeps_the_ones_before() -> None:
    first, second, last = (reached(ROBOTS, percent) for percent in (1, 25, 100))
    assert (len(first), len(second), len(last)) == (1, 2, 8)
    assert first == second[:1]
    assert last == ROBOTS


def test_the_order_is_stable_for_a_release_and_new_for_the_next() -> None:
    assert order(ROBOTS, "2.0") == order(ROBOTS[::-1], "2.0")
    assert sorted(order(ROBOTS, "2.0")) == ROBOTS
    assert len({order(ROBOTS, f"2.{number}")[0] for number in range(20)}) > 3


def test_a_good_stage_needs_evidence_and_each_robot() -> None:
    assert assess([("a", True)] * 4, ["a"], RULE) is Decision.UNDECIDED
    assert assess([("a", True)] * 5, ["a"], RULE) is Decision.PASS
    assert assess([("a", True)] * 5, ["a", "b"], RULE) is Decision.UNDECIDED
    assert assess([("a", True)] * 5 + [("b", True)], ["a", "b"], RULE) is Decision.PASS


def test_a_failure_after_good_evidence_holds_the_stage() -> None:
    drives = [("a", True)] * 5 + [("a", False), ("b", True)]
    assert assess(drives, ["a", "b"], RULE) is Decision.UNDECIDED
    assert assess(drives + [("b", True)] * 8, ["a", "b"], RULE) is Decision.PASS


def test_failures_stop_a_stage() -> None:
    assert assess([("a", False)] * 2, ["a"], RULE) is Decision.BLOCKED
    # Also after enough evidence, while the stage waits for a robot.
    assert assess([("a", True)] * 5 + [("b", False)] * 2, ["a", "b", "c"], RULE) is Decision.BLOCKED


def test_a_release_that_nobody_can_judge_goes_back() -> None:
    drives = [("a", number % 5 != 0) for number in range(10)]
    assert RULE.decide(8, 2) is Decision.UNDECIDED
    assert assess(drives, ["a"], RULE) is Decision.BLOCKED
