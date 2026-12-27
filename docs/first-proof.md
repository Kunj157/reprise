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

Ten runs show a clear difference, not an exact rate. The report gives every run, also the bad ones.

**Stop rule:** if the rebuilt runs miss their limits after two changes to the method, the work stops. The report then says why, and the project gets a new direction.

## Method of the rebuild

1. Read the map, the start position, the goal and the Nav2 parameters from the recording.
2. Make walls from the occupied cells of the map.
3. Move each laser scan into the map frame. Ignore points close to a wall, because a small position error moves wall points onto free cells.
4. Group the other points. A group that stays in one place becomes a box with the measured face and width. The hidden depth gets a fixed value.
5. Find where the robot was when the scan first showed the box. The box appears when the robot reaches this place, not at a fixed time.
6. Write the world and the scenario file.

Step 3 can cut off the edges of a box that touches the door frame. The tests must check that a closed door stays closed.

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

A dry run of the package installation on 2026-12-27 gave 2.9 GB on top of the 1.3 GB base image `ros:jazzy-ros-base`. The built image needs 5.1 GB of disk. The ROS package server keeps only the newest versions. So a separate workflow pushes the built image to the GitHub registry, and all runs use its digest.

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
- Open: the same measurement on a GitHub runner.
- Open: Nav2 and Gazebo do not give the same drive twice. The ten runs of each set show how large this effect is.

## Not part of this proof

The C++ recorder, the minimizer, the backend, the web app, localization failures, moving people and real robots.
