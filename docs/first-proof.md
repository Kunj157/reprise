# Plan for the first proof

## Question

Can Reprise repeat a navigation failure in simulation when it sees only the recording?

If the answer is no, the rest of the project has no base. This proof comes before the recorder, the backend and the web app.

## The failure

A robot drives from room A to room B through one door. During the drive, a box that is not on the map appears in the door. When the gap is too small, Nav2 finds no path, tries its recovery actions and gives up.

The laser scanner sees the box. A low box that the scanner cannot see is a harder case and comes later.

## Runs

Each set has 10 runs. Each rebuilt run comes from a different original recording.

| Case | Original world | Rebuilt world |
|---|---|---|
| Closed: the box fills the door | The goal fails | The goal fails in the same way |
| Narrow: the gap is a little too small | The goal fails | The goal fails in the same way |
| Wide: the gap is just large enough | The robot reaches the goal | The robot reaches the goal |
| Clear: no box | The robot reaches the goal | No box appears, and the robot reaches the goal |

One more set takes the rebuilt closed worlds and removes the box. The robot must reach the goal. This shows that the box causes the failure, and not a fault in the rebuilt walls.

The closed case alone proves little, because almost any box in the door stops the robot. The narrow and wide cases show if the rebuild is exact enough. Trial runs in the original world set the two gaps: as close together as possible, and at most 0.2 m apart.

Trial runs on 2026-12-27, four in the original world for each gap, two with the box on each side of the door:

| Gap | Drives that reached the goal |
|---|---|
| 0.40 m | 0 of 4 |
| 0.45 m | 0 of 4 |
| 0.50 m | 1 of 4 |
| 0.55 m | 3 of 4 |
| 0.60 m | 4 of 4, one after a failed path search |
| 0.65 m | 4 of 4 |
| 0.70 m | 4 of 4 |

So the narrow gap is 0.45 m and the wide gap is 0.65 m. The robot is 0.44 m wide for Nav2.

## Rules for an honest result

- The rebuild gets the recording and nothing else. It runs in a container that has no access to the original world.
- The recording holds only what a real robot can log: `/scan`, `/odom`, `/tf`, `/tf_static`, `/map`, `/cmd_vel`, `/behavior_tree_log`, the goal, its result and the Nav2 parameters.
- Simulator topics, such as true positions, never go into the recording. A test checks the topic list.
- The map comes from a mapping drive with `slam_toolbox`, as on a real robot. It is not an export of the original world.
- A separate program compares the result with the true positions, after the rebuild ends.
- The final test uses box positions that were not used during development.
- The limits below are fixed before the first run. A change of a limit needs its own pull request with the reason.

## When two failures are the same

All of these must match:

1. The final status of the goal.
2. The step that failed first: the path search or the path following. It comes from `/behavior_tree_log`. The error code of Nav2 is not enough, because an older controller error can hide a planner error.
3. The place of the robot at this first failure, within 0.5 m. It comes from the transform between `map` and `base_link`.

## Limits

| Check | Limit |
|---|---|
| Original runs with the expected result | at least 9 of 10 in each case |
| Rebuilt closed and narrow runs that repeat the failure | at least 8 of 10 in each case |
| Rebuilt wide and clear runs that reach the goal | at least 8 of 10 in each case |
| Rebuilt closed worlds without the box that reach the goal | at least 9 of 10 |
| Position error of the visible face of the box | at most 0.10 m |
| Error of its visible width | at most 0.10 m |

How the runs count:

- A run that is missing or that has a simulation error is a bad run.
- If the original drive does not end as expected, its rebuilt drive counts as bad too.
- In the clear case, the rebuild must find no box.
- If the rebuild finds no box or more than one box in the other cases, both size checks fail.

The positions of the box in the final test are in [positions.json](../experiments/blocked_door/positions.json). `report.py` in the same folder applies the limits.

Ten runs show a clear difference, not an exact rate. The report gives every run, also the bad ones.

**Stop rule:** if the rebuilt runs miss their limits after two changes to the method, the work stops. The report then says why, and the project gets a new direction.

## Method of the rebuild

1. Read the map, the start position, the goal and the Nav2 parameters from the recording.
2. Make walls from the occupied cells of the map. A real map has holes in its walls, so each cell at the edge of the free floor becomes a wall too.
3. Move each laser scan a little, so that its points lie on the walls of the map. The position that the robot knew during the drive can be wrong by some centimetres and degrees. Leave out scans from fast turns.
4. Ignore points close to a wall, points farther than 4 m, and cells that fewer than 5 scans hit.
5. Group the other points. Fit a rectangle to each group. The hidden depth gets a fixed value of 0.3 m.
6. If a box ends just before a wall, continue it to the wall. Step 4 removed its points there.
7. Find where the robot was when the scan first showed the box. The box appears when the robot comes near this place, not at a fixed time. The simulator needs 0.4 s until the scanner sees a new box, so the rebuild starts it that much earlier.
8. Write the world and the scenario file.

## Tools

| Need | Choice |
|---|---|
| Robot software | ROS 2 Jazzy and Nav2 1.3, as Ubuntu packages |
| Simulator | Gazebo Harmonic without a window, TurtleBot 3 model from `nav2_minimal_tb3_sim` |
| Runner | [scenario-execution](https://github.com/cps-test-lab/scenario-execution) 1.10, which starts Nav2, places objects and records |
| Goal | A small Reprise node that sends the goal and publishes the goal and its result |
| Recording | MCAP through rosbag2, with the Nav2 parameters as a file next to it |
| Reprise code | Python 3.12, NumPy, pytest |

The Reprise node is necessary because rosbag2 in Jazzy cannot record actions, and the runner drops the result of a failed goal.

A dry run of the package installation on 2026-12-27 gave 2.9 GB on top of the 1.3 GB base image `ros:jazzy-ros-base`. The built image needs 5.1 GB of disk. The ROS package server keeps only the newest versions. So a separate workflow pushes the built image to the GitHub registry. All runs use the digest in `sim/image.txt`, and each result names the image.

## Pull requests

Each one goes into `dev`.

1. `feature/image`: the image, its workflow, and one normal drive to a goal in CI. It also measures the time and memory of one run.
2. `feature/signature`: read a recording and say how the drive ended. Tests use small recordings made by hand.
3. `feature/blocked-door`: the original world, its map, the goal node, the four cases and the topic check.
4. `feature/rebuild`: make the world and the scenario from the recording. Unit tests cover the walls, the box and a drive without a box.
5. `feature/proof`: all runs, the limits and the report.

The runs go in parallel jobs on GitHub. A laptop runs one or two at a time. Each run has a Docker network of its own, because ROS 2 programs find each other between containers and then mix their data.

## Checked and open

- Checked: Gazebo Harmonic gives correct laser ranges without a graphics card. A face at 1.75 m read 1.750 m, with one sensor and one box.
- Checked: a laptop with 8 processor cores can simulate the full robot with its depth camera. One drive took 37 seconds, at 0.9 of real time, and at about 1.0 after the start. The memory peak was 1.0 GB with the file cache. Two drives at the same time ran at 0.87 and 0.88.
- Checked: a GitHub runner simulates the same drive in 67 to 77 seconds, at 0.99 of real time.
- Changed: the robot has no depth camera now. The recording does not use it, and it made the simulation slow.
- Changed: Nav2 waits 500 ms for an answer inside its own process. With the default of 20 ms, a busy computer gave up a goal in a free way.
- Open: Nav2 and Gazebo do not give the same drive twice. The ten runs of each set show how large this effect is.

## Result

### Run 1: failed

[Run 52035311048](https://github.com/Kunj157/reprise/actions/runs/52035311048) on 2026-12-27, 40 pairs. One limit was missed: only 7 of 10 rebuilt closed drives repeated the failure, and the limit is 8.

| Check | Result | Limit | |
|---|---|---|---|
| closed: original as expected | 10 of 10 | at least 9 | pass |
| narrow: original as expected | 10 of 10 | at least 9 | pass |
| wide: original as expected | 10 of 10 | at least 9 | pass |
| clear: original as expected | 10 of 10 | at least 9 | pass |
| closed: rebuilt drive ends in the same way | 7 of 10 | at least 8 | FAIL |
| narrow: rebuilt drive ends in the same way | 9 of 10 | at least 8 | pass |
| wide: rebuilt drive ends in the same way | 10 of 10 | at least 8 | pass |
| clear: rebuilt drive ends in the same way | 10 of 10 | at least 8 | pass |
| closed: free way without the box | 10 of 10 | at least 9 | pass |
| box: position of the visible face | 30 of 30, worst 0.025 m | all, 0.10 m | pass |
| box: visible width | 30 of 30, worst 0.050 m | all, 0.10 m | pass |

All 10 rebuilt closed drives ended with a failed path search. In pairs 2, 4 and 8 it came about one second before the search that failed in the original drive. Nav2 searches once per second, and the robot moves about 0.5 m in that time. So the place was 0.50 to 0.54 m away, and the limit is 0.5 m.

<details><summary>All 40 pairs</summary>

| Case | Run | Original | Rebuilt | Boxes | Face error | Width error | Without the box |
|---|---|---|---|---|---|---|---|
| closed | 1 | aborted, path search at (1.17, 0.02) | aborted, path search at (1.14, 0.01) | 1 | 0.019 | 0.038 | goal |
| closed | 2 | aborted, path search at (1.18, 0.01) | aborted, path search at (0.68, 0.02) | 1 | 0.019 | 0.041 | goal |
| closed | 3 | aborted, path search at (1.16, 0.04) | aborted, path search at (1.18, 0.02) | 1 | 0.019 | 0.032 | goal |
| closed | 4 | aborted, path search at (1.69, 0.02) | aborted, path search at (1.16, 0.00) | 1 | 0.02 | 0.04 | goal |
| closed | 5 | aborted, path search at (1.20, 0.01) | aborted, path search at (1.15, 0.02) | 1 | 0.02 | 0.041 | goal |
| closed | 6 | aborted, path search at (1.20, 0.02) | aborted, path search at (1.14, 0.06) | 1 | 0.02 | 0.037 | goal |
| closed | 7 | aborted, path search at (1.11, 0.06) | aborted, path search at (1.16, 0.05) | 1 | 0.019 | 0.03 | goal |
| closed | 8 | aborted, path search at (1.65, -0.01) | aborted, path search at (1.15, 0.02) | 1 | 0.019 | 0.041 | goal |
| closed | 9 | aborted, path search at (1.16, 0.02) | aborted, path search at (1.63, 0.02) | 1 | 0.019 | 0.038 | goal |
| closed | 10 | aborted, path search at (1.66, 0.02) | aborted, path search at (1.63, 0.03) | 1 | 0.021 | 0.037 | goal |
| narrow | 1 | aborted, path search at (0.71, 0.01) | aborted, path search at (0.70, 0.02) | 1 | 0.017 | 0.006 |  |
| narrow | 2 | aborted, path search at (1.18, 0.02) | aborted, path search at (0.68, 0.02) | 1 | 0.02 | 0.04 |  |
| narrow | 3 | aborted, path search at (1.20, 0.03) | aborted, path search at (1.62, 0.02) | 1 | 0.014 | 0.002 |  |
| narrow | 4 | aborted, path search at (1.15, 0.00) | aborted, path search at (1.47, 0.05) | 1 | 0.019 | 0.044 |  |
| narrow | 5 | aborted, path search at (1.66, 0.02) | aborted, path search at (1.62, 0.02) | 1 | 0.02 | 0.004 |  |
| narrow | 6 | aborted, path search at (1.14, 0.06) | aborted, path search at (1.09, 0.07) | 1 | 0.019 | 0.043 |  |
| narrow | 7 | aborted, path search at (0.70, 0.01) | aborted, path search at (1.14, 0.03) | 1 | 0.018 | 0.014 |  |
| narrow | 8 | aborted, path search at (1.14, 0.01) | aborted, path search at (1.65, -0.00) | 1 | 0.017 | 0.045 |  |
| narrow | 9 | aborted, path search at (1.65, 0.01) | aborted, path search at (1.18, 0.02) | 1 | 0.019 | 0.008 |  |
| narrow | 10 | aborted, path search at (1.52, 0.06) | aborted, path search at (1.86, 0.03) | 1 | 0.018 | 0.05 |  |
| wide | 1 | succeeded | succeeded | 1 | 0.023 | 0.001 |  |
| wide | 2 | succeeded | succeeded | 1 | 0.018 | 0.005 |  |
| wide | 3 | succeeded | succeeded | 1 | 0.022 | 0.005 |  |
| wide | 4 | succeeded | succeeded | 1 | 0.025 | 0.008 |  |
| wide | 5 | succeeded | succeeded | 1 | 0.02 | 0.006 |  |
| wide | 6 | succeeded | succeeded | 1 | 0.023 | 0.01 |  |
| wide | 7 | succeeded | succeeded | 1 | 0.015 | 0.004 |  |
| wide | 8 | succeeded | succeeded | 1 | 0.024 | 0.012 |  |
| wide | 9 | succeeded | succeeded | 1 | 0.022 | 0.002 |  |
| wide | 10 | succeeded | succeeded, path following at (2.25, 0.25) | 1 | 0.02 | 0.002 |  |
| clear | 1 | succeeded | succeeded | 0 |  |  |  |
| clear | 2 | succeeded | succeeded | 0 |  |  |  |
| clear | 3 | succeeded | succeeded | 0 |  |  |  |
| clear | 4 | succeeded | succeeded | 0 |  |  |  |
| clear | 5 | succeeded | succeeded | 0 |  |  |  |
| clear | 6 | succeeded | succeeded | 0 |  |  |  |
| clear | 7 | succeeded | succeeded | 0 |  |  |  |
| clear | 8 | succeeded | succeeded | 0 |  |  |  |
| clear | 9 | succeeded | succeeded | 0 |  |  |  |
| clear | 10 | succeeded | succeeded | 0 |  |  |  |

</details>

### Change 1 of 2: the moment when the box appears

The recordings of run 1 showed a fault in step 7 of the rebuild. The scenario starts the box when the robot is within 0.3 m of a place. The rebuild used the place of the first sighting, so it always started the box 0.3 m early. The time that the simulator needs to add the box, 0.4 s, hid only a part of this.

- In run 1 the rebuilt box was visible too early in all 10 closed pairs, by 0.12 to 0.28 s.
- Now the rebuild starts the box 0.4 s before the first sighting. This time is the median of 84 drives, 42 originals and their rebuilds, with a spread of 0.08 s.
- Computed for the 30 recorded drives with a box, the new start makes the box visible within 0.05 s of the right moment.

The positions of run 1 helped to find this fault, so they are development data now. Run 2 uses ten new positions from `draw_positions.py` with the seed 2, in the same ranges. They were drawn before any drive with the new trigger had ended. The limits did not change.

### How well an original drive repeats itself

A push of a text started the pairs of run 1 a second time with the old code ([run 52036302203](https://github.com/Kunj157/reprise/actions/runs/52036302203)). That was not planned. This time all limits passed. The new trigger also drove these positions once, as a rehearsal ([run 52036501703](https://github.com/Kunj157/reprise/actions/runs/52036501703)), and passed. Neither of them counts as a proof, because the positions were not new.

Together there are three original drives for each position. So it is possible to compare the original with itself:

| Same end | Closed | Narrow |
|---|---|---|
| Original drive and another original drive of the same world | 23 of 30 | 26 of 30 |
| Original drive and its rebuilt drive, old trigger | 16 of 20 | 19 of 20 |
| Original drive and its rebuilt drive, new trigger | 8 of 10 | 9 of 10 |

- The rebuilt drives agree with their originals about as often as the originals agree with each other.
- All differences are in the place of the failure. The result and the failed step were always the same. Nav2 searches for a path once per second, and one search earlier or later moves the place by about 0.5 m.
- The limit of 8 of 10 is close to this spread. A perfect rebuild can miss it by chance. The new trigger corrects a real fault, but these numbers do not show that it raises the score.

This was written before run 2 started. The limits stay as they are for run 2. Run 2 happens once, and its result counts.

### Run 2: passed

[Run 52037295284](https://github.com/Kunj157/reprise/actions/runs/52037295284) on 2026-12-27, 40 pairs at new positions, with the new trigger and the same limits. All limits were met.

| Check | Result | Limit | |
|---|---|---|---|
| closed: original as expected | 10 of 10 | at least 9 | pass |
| narrow: original as expected | 10 of 10 | at least 9 | pass |
| wide: original as expected | 10 of 10 | at least 9 | pass |
| clear: original as expected | 10 of 10 | at least 9 | pass |
| closed: rebuilt drive ends in the same way | 9 of 10 | at least 8 | pass |
| narrow: rebuilt drive ends in the same way | 9 of 10 | at least 8 | pass |
| wide: rebuilt drive ends in the same way | 10 of 10 | at least 8 | pass |
| clear: rebuilt drive ends in the same way | 10 of 10 | at least 8 | pass |
| closed: free way without the box | 10 of 10 | at least 9 | pass |
| box: position of the visible face | 30 of 30, worst 0.026 m | all, 0.10 m | pass |
| box: visible width | 30 of 30, worst 0.048 m | all, 0.10 m | pass |

What these numbers do not hide:

- In 6 of the 18 closed and narrow pairs that count as the same, the places are 0.3 to 0.5 m apart. That is one path search of Nav2. The limit of 0.5 m allows it only just.
- In 2 of 10 wide pairs, the rebuilt drive reached the goal after one failed step on the way. Their original drives had no failed step.
- The spread of the simulator is as large as described above. A third run could miss a limit by chance.

<details><summary>All 40 pairs</summary>

| Case | Run | Original | Rebuilt | Boxes | Face error | Width error | Without the box |
|---|---|---|---|---|---|---|---|
| closed | 1 | aborted, path search at (1.20, 0.04) | aborted, path search at (1.62, 0.05) | 1 | 0.019 | 0.042 | goal |
| closed | 2 | aborted, path search at (1.20, -0.00) | aborted, path search at (1.13, 0.03) | 1 | 0.022 | 0.041 | goal |
| closed | 3 | aborted, path search at (1.16, 0.02) | aborted, path search at (1.11, 0.05) | 1 | 0.021 | 0.035 | goal |
| closed | 4 | aborted, path search at (1.18, 0.02) | aborted, path search at (1.20, 0.03) | 1 | 0.019 | 0.042 | goal |
| closed | 5 | aborted, path search at (1.65, 0.02) | aborted, path search at (1.62, -0.00) | 1 | 0.02 | 0.041 | goal |
| closed | 6 | aborted, path search at (0.70, 0.01) | aborted, path search at (1.16, 0.01) | 1 | 0.02 | 0.039 | goal |
| closed | 7 | aborted, path search at (1.20, 0.02) | aborted, path search at (1.16, 0.00) | 1 | 0.021 | 0.042 | goal |
| closed | 8 | aborted, path search at (1.17, 0.02) | aborted, path search at (1.61, 0.02) | 1 | 0.02 | 0.042 | goal |
| closed | 9 | aborted, path search at (1.66, 0.04) | aborted, path search at (1.13, 0.02) | 1 | 0.022 | 0.042 | goal |
| closed | 10 | aborted, path search at (1.17, 0.02) | aborted, path search at (1.18, 0.03) | 1 | 0.021 | 0.039 | goal |
| narrow | 1 | aborted, path search at (1.63, 0.02) | aborted, path search at (1.62, -0.00) | 1 | 0.018 | 0.011 |  |
| narrow | 2 | aborted, path search at (1.17, 0.02) | aborted, path search at (1.13, 0.01) | 1 | 0.02 | 0.03 |  |
| narrow | 3 | aborted, path search at (1.67, 0.02) | aborted, path search at (1.61, 0.01) | 1 | 0.018 | 0.007 |  |
| narrow | 4 | aborted, path search at (1.19, 0.01) | aborted, path search at (1.51, 0.23) | 1 | 0.02 | 0.048 |  |
| narrow | 5 | aborted, path search at (1.62, 0.05) | aborted, path search at (1.13, 0.04) | 1 | 0.018 | 0.008 |  |
| narrow | 6 | aborted, path search at (1.51, 0.09) | aborted, path search at (1.48, 0.03) | 1 | 0.022 | 0.045 |  |
| narrow | 7 | aborted, path search at (1.21, 0.01) | aborted, path search at (1.15, 0.02) | 1 | 0.016 | 0.011 |  |
| narrow | 8 | aborted, path search at (1.20, 0.03) | aborted, path search at (1.63, 0.00) | 1 | 0.02 | 0.046 |  |
| narrow | 9 | aborted, path search at (1.64, 0.01) | aborted, path search at (1.14, 0.02) | 1 | 0.018 | 0.018 |  |
| narrow | 10 | aborted, path search at (1.17, 0.04) | aborted, path search at (1.18, 0.01) | 1 | 0.019 | 0.046 |  |
| wide | 1 | succeeded | succeeded, path search at (3.11, -0.14) | 1 | 0.016 | 0.005 |  |
| wide | 2 | succeeded | succeeded | 1 | 0.022 | 0.005 |  |
| wide | 3 | succeeded | succeeded | 1 | 0.022 | 0.005 |  |
| wide | 4 | succeeded | succeeded | 1 | 0.026 | 0.01 |  |
| wide | 5 | succeeded | succeeded, path following at (2.27, -0.04) | 1 | 0.017 | 0.012 |  |
| wide | 6 | succeeded | succeeded | 1 | 0.019 | 0.003 |  |
| wide | 7 | succeeded | succeeded | 1 | 0.017 | 0.005 |  |
| wide | 8 | succeeded | succeeded | 1 | 0.022 | 0.012 |  |
| wide | 9 | succeeded | succeeded | 1 | 0.016 | 0.008 |  |
| wide | 10 | succeeded | succeeded | 1 | 0.026 | 0.012 |  |
| clear | 1 | succeeded | succeeded | 0 |  |  |  |
| clear | 2 | succeeded | succeeded | 0 |  |  |  |
| clear | 3 | succeeded | succeeded | 0 |  |  |  |
| clear | 4 | succeeded | succeeded | 0 |  |  |  |
| clear | 5 | succeeded | succeeded | 0 |  |  |  |
| clear | 6 | succeeded | succeeded | 0 |  |  |  |
| clear | 7 | succeeded | succeeded | 0 |  |  |  |
| clear | 8 | succeeded | succeeded | 0 |  |  |  |
| clear | 9 | succeeded | succeeded | 0 |  |  |  |
| clear | 10 | succeeded | succeeded | 0 |  |  |  |

</details>

## Not part of this proof

The C++ recorder, the minimizer, the backend, the web app, localization failures, moving people and real robots.
