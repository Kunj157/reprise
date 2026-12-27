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

The final runs are in progress.
