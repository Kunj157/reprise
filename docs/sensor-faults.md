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

The final runs are in progress.

## Known limits of the method

- If no late scan arrives before the recording ends, the true delay is longer than the recording can show. The rebuild then uses the length of the silence.
- The localization corrects itself all the time. So a jump of less than 0.5 m and 0.5 rad does not count as a fault.
- After a jump, the laser points no longer fit the map. The rebuild looks for boxes only in the scans before it.
