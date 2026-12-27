# How often does the gate decide wrong?

The gate has a rule that aims for errors of 5 %. That number comes from a formula. This experiment measures it with releases that nobody has labelled before.

## Releases

A release is a set of Nav2 settings. [draw_releases.py](../experiments/gate_errors/draw_releases.py) draws 40 of them with the seed 2028:

| Setting | From | To |
|---|---|---|
| `robot_radius` | 0.20 m | 0.32 m |
| `inflation_radius` | 0.45 m | 0.90 m |
| `cost_scaling_factor` | 2 | 6 |
| `vx_max` | 0.30 m/s | 0.50 m/s |

A pilot with the seed 5 set the ranges. It had 12 releases with 6 drives each. The releases with a radius up to 0.256 m reached every goal. The first failed drives came at 0.274 m.

All releases drive the stored scenario `wide-door`, where the gap is a little larger than the robot.

## What a release really is

Each release drives 30 times, in three blocks of 10. The gate sees one block, one drive after the other, and decides. The other 20 drives say what the release really is:

| Goals in the other 20 drives | The release is |
|---|---|
| 19 or 20 | good |
| 10 or fewer | faulty |
| 11 to 18 | between |

Each block takes its turn, so each release gives three decisions. The gate never sees the drives that judge it.

20 drives do not show the true rate exactly. A release that reaches 90 % of its goals can count as good here. So the measured errors also contain errors of the label.

## Limits

They are fixed before the final runs.

| Error | Limit |
|---|---|
| A good release is blocked | at most 10 % of the decisions |
| A faulty release passes | at most 10 % of the decisions |

"Not enough evidence" is no error, but the report counts it. For a release between good and faulty, no decision is wrong. The report shows what the gate says.

Three decisions about one release depend on each other. So the upper bound (95 % confidence) counts releases, not decisions. With about 20 releases of a kind, the bound cannot be lower than about 14 %, even without any error.

If a simulation breaks or GitHub loses a result, only that block runs again. A complete block never runs again. A release without all 30 drives makes the report fail.

## Limits of this experiment

- It is one scenario and one simulated robot.
- The releases differ only in four settings. Other faults can show less often.
- The drives of one release run on different computers of GitHub. Their speed can change a result, as in a real use of the gate.

## Results

[The final runs](https://github.com/Kunj157/reprise/actions/runs/52095931101) on 2026-12-27 had 1200 drives. No block was missing or repeated.

| Release is | Decisions | Pass | Blocked | Not enough evidence | Drives for one decision |
|---|---|---|---|---|---|
| good | 57 | 57 | 0 | 0 | 5.0 |
| between | 9 | 1 | 5 | 3 | 6.8 |
| faulty | 54 | 0 | 54 | 0 | 2.0 |

| Error | Decisions | Rate | Releases with this error | Upper bound | Limit | |
|---|---|---|---|---|---|---|
| A good release is blocked | 0 of 57 | 0.0% | 0 of 19 | 14.6% | 10% | pass |
| A faulty release passes | 0 of 54 | 0.0% | 0 of 18 | 15.3% | 10% | pass |

The gate made no wrong decision. The bound says how much this proves: the true rate of each error can still be up to about 15 %.

This was also an easy test. 19 releases reached all 30 goals, and 18 reached none. Only three releases were between, and there the decisions change from block to block. Release 4 reached 25 of 30 goals. The gate let it pass one time, blocked it one time, and found not enough evidence one time.

So the gate is reliable for a fault that shows in nearly every drive. For a fault that shows in some drives, its answer depends on chance. The table in [the plan](plan-1.0.md#gate) gives the calculated numbers for that case.

<details>
<summary>All releases</summary>

| Release | Settings | Goals | Three decisions |
|---|---|---|---|
| 1 | robot_radius 0.243, inflation_radius 0.53, cost_scaling_factor 2.1, vx_max 0.37 | 30 of 30 | good: pass; good: pass; good: pass |
| 2 | robot_radius 0.315, inflation_radius 0.75, cost_scaling_factor 2.8, vx_max 0.42 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 3 | robot_radius 0.243, inflation_radius 0.45, cost_scaling_factor 5.6, vx_max 0.42 | 30 of 30 | good: pass; good: pass; good: pass |
| 4 | robot_radius 0.266, inflation_radius 0.82, cost_scaling_factor 5.9, vx_max 0.3 | 25 of 30 | between: pass; between: not enough evidence; between: BLOCKED |
| 5 | robot_radius 0.236, inflation_radius 0.71, cost_scaling_factor 3.2, vx_max 0.49 | 30 of 30 | good: pass; good: pass; good: pass |
| 6 | robot_radius 0.227, inflation_radius 0.64, cost_scaling_factor 4.0, vx_max 0.48 | 30 of 30 | good: pass; good: pass; good: pass |
| 7 | robot_radius 0.256, inflation_radius 0.49, cost_scaling_factor 5.0, vx_max 0.38 | 30 of 30 | good: pass; good: pass; good: pass |
| 8 | robot_radius 0.241, inflation_radius 0.74, cost_scaling_factor 3.4, vx_max 0.5 | 30 of 30 | good: pass; good: pass; good: pass |
| 9 | robot_radius 0.267, inflation_radius 0.62, cost_scaling_factor 3.1, vx_max 0.3 | 30 of 30 | good: pass; good: pass; good: pass |
| 10 | robot_radius 0.287, inflation_radius 0.76, cost_scaling_factor 4.1, vx_max 0.36 | 30 of 30 | good: pass; good: pass; good: pass |
| 11 | robot_radius 0.242, inflation_radius 0.81, cost_scaling_factor 2.7, vx_max 0.46 | 30 of 30 | good: pass; good: pass; good: pass |
| 12 | robot_radius 0.262, inflation_radius 0.75, cost_scaling_factor 4.9, vx_max 0.31 | 30 of 30 | good: pass; good: pass; good: pass |
| 13 | robot_radius 0.287, inflation_radius 0.67, cost_scaling_factor 5.7, vx_max 0.34 | 18 of 30 | between: BLOCKED; between: BLOCKED; between: not enough evidence |
| 14 | robot_radius 0.311, inflation_radius 0.57, cost_scaling_factor 3.6, vx_max 0.49 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 15 | robot_radius 0.293, inflation_radius 0.75, cost_scaling_factor 5.0, vx_max 0.41 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 16 | robot_radius 0.294, inflation_radius 0.68, cost_scaling_factor 5.5, vx_max 0.47 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 17 | robot_radius 0.215, inflation_radius 0.84, cost_scaling_factor 4.3, vx_max 0.43 | 30 of 30 | good: pass; good: pass; good: pass |
| 18 | robot_radius 0.282, inflation_radius 0.74, cost_scaling_factor 4.3, vx_max 0.41 | 30 of 30 | good: pass; good: pass; good: pass |
| 19 | robot_radius 0.228, inflation_radius 0.84, cost_scaling_factor 2.0, vx_max 0.47 | 30 of 30 | good: pass; good: pass; good: pass |
| 20 | robot_radius 0.288, inflation_radius 0.66, cost_scaling_factor 2.9, vx_max 0.31 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 21 | robot_radius 0.299, inflation_radius 0.45, cost_scaling_factor 5.6, vx_max 0.32 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 22 | robot_radius 0.297, inflation_radius 0.62, cost_scaling_factor 5.3, vx_max 0.45 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 23 | robot_radius 0.308, inflation_radius 0.77, cost_scaling_factor 5.5, vx_max 0.5 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 24 | robot_radius 0.318, inflation_radius 0.82, cost_scaling_factor 3.0, vx_max 0.34 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 25 | robot_radius 0.304, inflation_radius 0.89, cost_scaling_factor 3.8, vx_max 0.3 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 26 | robot_radius 0.235, inflation_radius 0.82, cost_scaling_factor 2.6, vx_max 0.32 | 30 of 30 | good: pass; good: pass; good: pass |
| 27 | robot_radius 0.281, inflation_radius 0.69, cost_scaling_factor 6.0, vx_max 0.41 | 21 of 30 | between: not enough evidence; between: BLOCKED; between: BLOCKED |
| 28 | robot_radius 0.291, inflation_radius 0.8, cost_scaling_factor 2.1, vx_max 0.33 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 29 | robot_radius 0.295, inflation_radius 0.61, cost_scaling_factor 2.2, vx_max 0.36 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 30 | robot_radius 0.31, inflation_radius 0.86, cost_scaling_factor 4.9, vx_max 0.37 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 31 | robot_radius 0.319, inflation_radius 0.62, cost_scaling_factor 3.0, vx_max 0.45 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 32 | robot_radius 0.237, inflation_radius 0.68, cost_scaling_factor 4.2, vx_max 0.39 | 30 of 30 | good: pass; good: pass; good: pass |
| 33 | robot_radius 0.304, inflation_radius 0.47, cost_scaling_factor 5.6, vx_max 0.32 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 34 | robot_radius 0.234, inflation_radius 0.66, cost_scaling_factor 4.4, vx_max 0.42 | 30 of 30 | good: pass; good: pass; good: pass |
| 35 | robot_radius 0.295, inflation_radius 0.86, cost_scaling_factor 5.2, vx_max 0.46 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 36 | robot_radius 0.267, inflation_radius 0.73, cost_scaling_factor 5.0, vx_max 0.35 | 30 of 30 | good: pass; good: pass; good: pass |
| 37 | robot_radius 0.241, inflation_radius 0.6, cost_scaling_factor 4.2, vx_max 0.46 | 30 of 30 | good: pass; good: pass; good: pass |
| 38 | robot_radius 0.208, inflation_radius 0.7, cost_scaling_factor 3.5, vx_max 0.45 | 30 of 30 | good: pass; good: pass; good: pass |
| 39 | robot_radius 0.292, inflation_radius 0.61, cost_scaling_factor 2.1, vx_max 0.33 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |
| 40 | robot_radius 0.309, inflation_radius 0.83, cost_scaling_factor 5.6, vx_max 0.38 | 0 of 30 | faulty: BLOCKED; faulty: BLOCKED; faulty: BLOCKED |

</details>
