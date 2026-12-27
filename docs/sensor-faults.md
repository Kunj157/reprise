# Plan for two more failure types

## Question

The first proof was about a box that is not on the map. Can Reprise also repeat a failure when the world is fine, but the data of the robot are wrong? Again, it sees only the recording.

## The faults

| Fault | What happens | What the recording shows |
|---|---|---|
| Late sensor | From a place on, each laser scan arrives later. The time in the scan stays correct | The time between the measurement and the arrival of each scan |
| Localization jump | The robot suddenly believes that it is at another place | A sudden change between `map` and `odom` |

In the original drive, a small program between the simulated scanner and Nav2 holds the scans back, or it sends a wrong position to the localization. Real causes are a busy computer, a slow network, or a place that looks like another one.

The rebuild measures the size of the fault and the place of the robot when it began. Then the same program makes the same fault in the rebuilt world.

## Runs

Each case has 10 runs with new values from `draw_cases.py`.

| Case | Fault | Original and rebuilt drive |
|---|---|---|
| Late | Scans 1.0 s to 2.0 s late | Both fail in the same way |
| Slow | Scans 0.4 s to 0.5 s late | Both reach the goal |
| Shift | Jump of 1.66 m to 1.74 m to the right and 0.3 m to 1.8 m back, to free floor near the wall | Both fail, see below |
| Turn | Jump of 1.2 rad to 1.9 rad in place | Both fail in the same way |
| Clear | None | No fault found, and both reach the goal |

The world, the map and the goal are those of the first proof. The fault begins between x = 0.8 m and x = 1.6 m, before the door.

The cases of the final runs are in [cases.json](../experiments/sensor_faults/cases.json), drawn with the seed 2027. The trial runs used the seeds 7 and 11 to 15, so no final case was seen before.

The rules for an honest result and for the same failure are those of the [first proof](first-proof.md). There is one addition: Nav2 can also give up without a failed step, for example when it does not know its position any more. Then the place of the robot at the end counts.

Trial runs on 2026-12-27 set these ranges. If the whole path is more than 1.5 m away after the jump, it lies outside the small map around the robot, and Nav2 gives up at once. But once per second Nav2 also searches a new path, and that can be faster. So chance decides which step fails first, also between two drives with the same jump.

Other jumps have no clear result. After a jump of 1.0 m to the side or into a wall, the same drive failed one time and reached the goal another time. So they are not in the test.

**The shift case has a weaker check.** Trial runs used four ranges for it. The rebuild found the kind and the size of every jump. After the far ones, each original and nearly each rebuilt drive failed. But the first failed step was the same in only 10 of 10, 5 of 10 and 3 of 10 pairs. So for this case, only the result counts, and not the step and the place. The turn case keeps the full rule.

After a jump past the wall, the robot can also report that it reached the goal, although it still stands in room A. The recording cannot show that this report is wrong.

## Limits

They are fixed before the final runs. A change needs its own pull request with the reason.

| Check | Limit |
|---|---|
| Original drives that end as expected | at least 9 of 10 in each case |
| Faults found with the correct kind and size, or no fault in the clear case | at least 9 of 10 in each case |
| Rebuilt drives that end in the same way. Shift: that also fail | at least 8 of 10 in each case |

A size is correct within 0.10 s for the delay, 0.30 m for the way of a jump and 0.15 rad for its turn. The place where the fault begins must be correct within 0.30 m.

A run that is missing or that has a simulation error is a bad run. If the original drive does not end as expected, its rebuilt drive counts as bad too.

One more check: the minimizer gets one late and one turn recording. Its result must still fail in the same way, and the fault must be smaller or simpler than before.

**Stop rule:** if the runs miss their limits after two changes to the method, the work on that fault stops, and the report says why.

## Results

[The final runs](https://github.com/Kunj157/reprise/actions/runs/52091269767) on 2026-12-27 met every limit at the first try. No run was missing or repeated.

| Case | Original as expected | Fault found | Rebuilt drive ends in the same way | |
|---|---|---|---|---|
| late | 10 of 10 | 10 of 10 | 10 of 10 | pass |
| shift | 10 of 10 | 10 of 10 | 10 of 10 | pass |
| turn | 10 of 10 | 10 of 10 | 10 of 10 | pass |
| slow | 10 of 10 | 10 of 10 | 10 of 10 | pass |
| clear | 10 of 10 | 10 of 10 | 10 of 10 | pass |

The largest errors were 0.02 s for the delay, 0.14 m for the way of a jump, 0.02 rad for its turn, and 0.14 m for the place where the fault begins.

For the shift case, "the same way" means only that both drives failed. With the full rule, it would be 7 of 10, below the limit of 8. In shift-3, shift-8 and shift-9, another step of Nav2 failed first.

The minimizer kept both failures. In late-1, the scans are late from the start and only 0.95 s late. In turn-1, the way of the jump is gone and the turn is half as large.

<details>
<summary>All runs</summary>

| Run | Original | Rebuilt | Boxes | Errors |
|---|---|---|---|---|
| clear-1 | succeeded | succeeded | 0 |  |
| clear-10 | succeeded | succeeded | 0 |  |
| clear-2 | succeeded | succeeded | 0 |  |
| clear-3 | succeeded | succeeded | 0 |  |
| clear-4 | succeeded | succeeded | 0 |  |
| clear-5 | succeeded | succeeded | 0 |  |
| clear-6 | succeeded | succeeded | 0 |  |
| clear-7 | succeeded | succeeded | 0 |  |
| clear-8 | succeeded | succeeded | 0 |  |
| clear-9 | succeeded | succeeded | 0 |  |
| late-1 | aborted, no failed step at (1.15, 0.02) | aborted, no failed step at (1.18, 0.04) | 0 | start 0.12 m, delay 0.00 s |
| late-10 | aborted, no failed step at (1.63, 0.03) | aborted, no failed step at (1.74, 0.04) | 0 | start 0.07 m, delay 0.01 s |
| late-2 | aborted, no failed step at (1.22, 0.04) | aborted, no failed step at (1.31, 0.04) | 0 | start 0.07 m, delay 0.01 s |
| late-3 | aborted, no failed step at (1.33, 0.03) | aborted, no failed step at (1.40, 0.05) | 0 | start 0.06 m, delay 0.00 s |
| late-4 | aborted, no failed step at (1.33, 0.04) | aborted, no failed step at (1.41, 0.05) | 0 | start 0.10 m, delay 0.00 s |
| late-5 | aborted, no failed step at (1.45, 0.04) | aborted, no failed step at (1.54, 0.02) | 0 | start 0.11 m, delay 0.00 s |
| late-6 | aborted, no failed step at (1.50, 0.04) | aborted, no failed step at (1.51, 0.02) | 0 | start 0.08 m, delay 0.02 s |
| late-7 | aborted, no failed step at (1.10, 0.03) | aborted, no failed step at (1.13, 0.03) | 0 | start 0.11 m, delay 0.01 s |
| late-8 | aborted, no failed step at (1.42, 0.04) | aborted, no failed step at (1.47, 0.02) | 0 | start 0.07 m, delay 0.02 s |
| late-9 | aborted, no failed step at (1.02, 0.02) | aborted, no failed step at (1.10, 0.02) | 0 | start 0.08 m, delay 0.01 s |
| shift-1 | aborted, no failed step at (0.32, -1.66) | aborted, no failed step at (0.31, -1.65) | 0 | start 0.08 m, way 0.06 m, turn 0.01 rad |
| shift-10 | aborted, no failed step at (0.34, -1.71) | aborted, no failed step at (0.32, -1.70) | 0 | start 0.14 m, way 0.10 m, turn 0.01 rad |
| shift-2 | aborted, no failed step at (0.26, -1.73) | aborted, no failed step at (0.24, -1.72) | 0 | start 0.08 m, way 0.06 m, turn 0.01 rad |
| shift-3 | aborted, no failed step at (0.25, -1.63) | aborted, path search at (0.48, -1.50) | 0 | start 0.08 m, way 0.05 m, turn 0.01 rad |
| shift-4 | aborted, no failed step at (0.56, -1.63) | aborted, no failed step at (0.57, -1.62) | 0 | start 0.10 m, way 0.10 m, turn 0.00 rad |
| shift-5 | aborted, no failed step at (0.42, -1.66) | aborted, no failed step at (0.38, -1.62) | 0 | start 0.05 m, way 0.01 m, turn 0.02 rad |
| shift-6 | aborted, no failed step at (0.14, -1.71) | aborted, no failed step at (0.15, -1.67) | 0 | start 0.12 m, way 0.12 m, turn 0.00 rad |
| shift-7 | aborted, no failed step at (0.22, -1.68) | aborted, no failed step at (0.25, -1.65) | 0 | start 0.03 m, way 0.02 m, turn 0.01 rad |
| shift-8 | aborted, path search at (0.71, -1.66) | aborted, no failed step at (0.56, -1.64) | 0 | start 0.12 m, way 0.14 m, turn 0.02 rad |
| shift-9 | aborted, path search at (0.82, -1.60) | aborted, no failed step at (0.46, -1.71) | 0 | start 0.07 m, way 0.04 m, turn 0.01 rad |
| slow-1 | succeeded | succeeded | 0 | start 0.10 m, delay 0.00 s |
| slow-10 | succeeded | succeeded | 0 | start 0.11 m, delay 0.00 s |
| slow-2 | succeeded | succeeded | 0 | start 0.08 m, delay 0.00 s |
| slow-3 | succeeded | succeeded | 0 | start 0.05 m, delay 0.01 s |
| slow-4 | succeeded | succeeded | 0 | start 0.05 m, delay 0.01 s |
| slow-5 | succeeded | succeeded | 0 | start 0.09 m, delay 0.01 s |
| slow-6 | succeeded | succeeded | 0 | start 0.06 m, delay 0.01 s |
| slow-7 | succeeded | succeeded | 0 | start 0.05 m, delay 0.00 s |
| slow-8 | succeeded | succeeded | 0 | start 0.05 m, delay 0.00 s |
| slow-9 | succeeded | succeeded | 0 | start 0.08 m, delay 0.00 s |
| turn-1 | aborted, path search at (0.80, 0.57) | aborted, path search at (0.78, 0.58) | 0 | start 0.07 m, way 0.05 m, turn 0.01 rad |
| turn-10 | aborted, path search at (1.09, -0.61) | aborted, path search at (1.12, -0.61) | 0 | start 0.11 m, way 0.09 m, turn 0.01 rad |
| turn-2 | aborted, path search at (0.96, -0.48) | aborted, path search at (1.02, -0.53) | 0 | start 0.14 m, way 0.13 m, turn 0.01 rad |
| turn-3 | aborted, path search at (0.77, 0.55) | aborted, path search at (0.79, 0.59) | 0 | start 0.12 m, way 0.11 m, turn 0.01 rad |
| turn-4 | aborted, path search at (1.21, -0.60) | aborted, path search at (1.16, -0.62) | 0 | start 0.05 m, way 0.05 m, turn 0.01 rad |
| turn-5 | aborted, path search at (0.85, 0.55) | aborted, path search at (0.78, 0.56) | 0 | start 0.09 m, way 0.07 m, turn 0.01 rad |
| turn-6 | aborted, path search at (0.61, -0.44) | aborted, path search at (0.62, -0.35) | 0 | start 0.09 m, way 0.08 m, turn 0.01 rad |
| turn-7 | aborted, path search at (0.96, 0.58) | aborted, path search at (0.96, 0.58) | 0 | start 0.08 m, way 0.07 m, turn 0.00 rad |
| turn-8 | aborted, path search at (1.01, -0.49) | aborted, path search at (1.02, -0.52) | 0 | start 0.11 m, way 0.10 m, turn 0.01 rad |
| turn-9 | aborted, path search at (1.08, 0.56) | aborted, path search at (1.09, 0.57) | 0 | start 0.05 m, way 0.05 m, turn 0.01 rad |

</details>

## Known limits of the method

- If no late scan arrives before the recording ends, the true delay is longer than the recording can show. The rebuild then uses the length of the silence.
- The localization corrects itself all the time. So a jump of less than 0.5 m and 0.5 rad does not count as a fault.
- After a jump, the laser points no longer fit the map. The rebuild looks for boxes only in the scans before it.
