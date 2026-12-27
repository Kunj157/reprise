# Reprise

Reprise turns a robot failure into a simulation test that blocks bad releases.

1. A robot fails, and its recording is saved.
2. Reprise builds the same situation in simulation from the recording.
3. It proves that the same failure occurs.
4. It cuts the scenario to the smallest form that still fails.
5. That scenario stays as a test for every later version.

[![A real robot drives through a corridor, inside the walls that Reprise made from its map](site/media/poster.jpg)](https://kunj157.github.io/reprise/)

**[Open the page](https://kunj157.github.io/reprise/)** for the film of 84 seconds and the 3D replay of the drives. The real footage comes from the [Semantic2D dataset](https://zenodo.org/records/18350696) (Xie, Pan, Zhang, Pan and Dames, CC BY 4.0). That robot never ran Reprise.

All robots in this project are simulated. A result here does not prove that the method works on a real robot. [The plan](docs/first-proof.md) has the limits, all runs and what went wrong.

## What works

| Command | What it does |
|---|---|
| `reprise end RECORDING` | Says how a drive ended: the result, the first step that failed and the place |
| `reprise triage RECORDING` | Names the kind of a failure and the facts behind it |
| `reprise rebuild RECORDING FOLDER` | Makes a world and a scenario from the recording alone |
| `reprise minimize RECORDING SCENARIO --work FOLDER` | Cuts the rebuilt drive as long as the robot still fails in the same step |
| `reprise gate SCENARIOS SETTINGS --work FOLDER` | Drives each stored scenario until the result is clear: the release passes, is blocked, or there is not enough evidence |

A recording is a rosbag2 folder with MCAP files from a robot with Nav2. It holds the laser scans, the odometry, the transforms, the map, the behavior tree log, the goal and its result. The Nav2 settings lie next to it as `nav2.yaml`.

In [a measurement with 40 releases](docs/gate-errors.md), the gate made no wrong decision about a clearly good or a clearly faulty release. If a fault shows only in some drives, the answer depends on chance.

Limits of the rebuild today: one flat floor, a 2D laser scanner, obstacles with the shape of a box, and obstacles that do not move after they appear.

Two faults of the robot itself also come back in the rebuild: laser scans that arrive late, and a localization that jumps to a wrong place. [The plan and the results](docs/sensor-faults.md) show how exact this is.

## Record on the robot

`recorder` is a ROS 2 node in C++. It keeps the last moments in memory and writes a file only when a goal of Nav2 fails. Nav2 needs no change.

```bash
# In this repository, on a computer with ROS 2 Jazzy
colcon build --base-paths recorder
source install/setup.bash
ros2 run reprise_recorder recorder --ros-args -p folder:=/data/failures -p settings_file:=/path/to/nav2.yaml
```

- The result of a goal comes from the status of the action, and the goal comes from the end of the planned path. If Nav2 finds no path at all, the goal stays unknown and `reprise rebuild` refuses the recording.
- The map and the fixed transforms are sent only once, so the recorder always keeps them.
- A new goal that replaces an old one is not a failure.
- `max_megabytes` limits the memory (200), and `min_free_megabytes` protects the disk (1000). `seconds_before` sets how much it keeps from before the goal (5).
- `results` says which ends it saves. The default is only `aborted`.

GitHub lets it run next to a full recording of the same drive and compares both. `experiments/whole_chain/run.sh runs/chain` sends one failure all the way: the recorder saves it, `minimize` cuts it, and the gate passes the good release and blocks the faulty one.

## Collect recordings

`reprise-server` takes the recordings of many robots. It keeps the files in an S3 storage and the facts about them in PostgreSQL.

```bash
cp deploy/.env.example deploy/.env   # then set your own values in it
docker compose -f deploy/compose.yaml up -d --build --wait
docker compose -f deploy/compose.yaml exec server reprise-server add-robot anna   # prints the token of this robot
```

The server listens on `127.0.0.1:8451`, and `/docs` describes its interface. A robot announces a file with its SHA-256 sum and gets signed links for the parts that are missing. If the network breaks, it asks again and sends only the rest. The same file from the same robot is stored one time.

`uploader` holds the program that does this on the robot. It is a C++ program without ROS and runs next to the recorder, so a network problem cannot disturb the recorder.

```bash
docker build -t reprise-uploader uploader
docker run -d --restart unless-stopped --network host -u "$(id -u):$(id -g)" -e REPRISE_ROBOT_TOKEN -v "$PWD/recordings:/recordings" \
  reprise-uploader /recordings --server http://127.0.0.1:8451 --release 1.2.0
```

It writes the answer of the server to `upload.json` next to each recording. It does not delete recordings.

The server names the kind of each failure and puts similar ones into one group: the same kind, the same failed step, the same map, and places at most 1 m apart. `GET /groups` lists them, the largest first.

| Kind | Rule |
|---|---|
| Late sensor | The laser scans came at least 0.3 s later than usual, before the first failed step |
| Localization jump | The position changed suddenly by 0.5 m or 0.5 rad, before the first failed step |
| Blocked way | There was no path, and the scans show a box near the way that is not on the map |
| Unknown | No rule explains the failure |

GitHub checks the rules with [17 recordings](https://github.com/Kunj157/reprise/releases/tag/recordings-1) of simulated drives with a known cause. After a change of the rules, `reprise-server triage` sorts all stored recordings again.

The web app at `http://127.0.0.1:8451/app/` shows the groups, their drives, and a 3D replay of a recording beside its rebuilt drive. It asks for the read token. [The public page has a stored copy](https://kunj157.github.io/reprise/app/) with simulated drives.

To send a rebuilt drive, write the ID of the original recording into a file `rebuild_of` in the folder of the rebuilt recording. The ID is in `upload.json`. `reprise view RECORDING FILE.rrd --rebuilt RECORDING` writes the same replay for the [Rerun viewer](https://rerun.io) without a server.

## Bring a release to the robots in stages

`reprise gate --report FILE` writes the decision of the gate. The server starts a rollout only for a release that passed.

```bash
curl -X POST http://127.0.0.1:8451/rollouts -H "Authorization: Bearer $REPRISE_RELEASE_TOKEN" -H "Content-Type: application/json" \
  -d "$(jq -n --rawfile settings robot/nav2.yaml --slurpfile gate runs/gate.json '{release: "2.4.0", settings: $settings, gate: $gate[0]}')"
```

1. The first stage has 1 % of the robots, then 25 %, then all. Each stage has at least one robot. `stages` changes this.
2. A robot asks `GET /robot/release` before each drive and reports the end of the drive with `POST /robot/drives`.
3. The same rule as in the gate looks at the drives of the stage. If the evidence is good and each robot of the stage drove, the next stage begins.
4. If the evidence is bad, or if 10 drives do not decide, the server takes the release back. All robots get the release from before.

The first rollout has no release before it. If the server takes it back, it answers 404, and each robot must return to the settings that it had on its own. The server believes the results that its robots report. It accepts only the settings that the gate tested.

A robot that is switched off holds its stage. `POST /rollouts/ID/stop` takes a release back by hand. For a computer that only sends rebuilt drives, use `add-robot NAME --no-releases`.

`experiments/fleet/run.sh runs/fleet` shows this with eight simulated robots. Each drive runs in the simulator. A good release reaches all of them. A faulty release passes a gate that knows only a free way, fails on the first robot and comes back. [This is the run on GitHub](https://github.com/Kunj157/reprise/actions/runs/52096018566).

The server speaks plain HTTP. Put a proxy with TLS in front of it before robots use it over an open network.

## Try it

You need Docker, [uv](https://docs.astral.sh/uv/) and about 6 GB of free disk space. A drive needs about one minute.

```bash
# The current release of the robot must pass all stored scenarios.
uv run reprise gate scenarios robot/nav2.yaml --work runs/gate

# Make a release with a fault: the robot believes that it is 0.2 m wider. The gate blocks it.
sed 's/robot_radius: 0.22/robot_radius: 0.32/' robot/nav2.yaml > runs/faulty.yaml
uv run reprise gate scenarios runs/faulty.yaml --work runs/gate-faulty
```

One original drive, its rebuild and the comparison:

```bash
experiments/blocked_door/pair.sh "$(cat sim/image.txt)" closed north 0.0 0.8 runs/pair
```

To record the faulty release and cut the failure to a scenario again, run `experiments/release_gate/record_failure.sh runs/scenario runs/work`. It needs about 15 minutes.

## How it is built

- `src/reprise`: the Python code. It reads recordings without ROS.
- `docker`, `sim`: the image with ROS 2 Jazzy, Nav2 and Gazebo Harmonic, and the scripts for one drive. `sim/image.txt` names the exact image of all results.
- `src/reprise/server`, `deploy`: the server and the files that start it. `deploy/test.sh` tests it with a real database and a real storage.
- `web`: the web app in React and TypeScript with the Rerun viewer. `scripts/demo.sh` tests it in a browser with a real server.
- `uploader`: the program that sends recordings from the robot to the server.
- `recorder`: the ROS 2 node for the robot, and its tests that run without ROS.
- `experiments/fleet`: the rollout on eight simulated robots.
- `experiments/blocked_door`: the forty pairs of the proof, their positions and the report.
- `robot`: the settings of the release that the gate checks. `scenarios`: the stored failures.
- `site`: the page.

The rebuild of the proof runs in a container without a network that sees only the recording. Each drive gets a Docker network of its own, because ROS 2 programs find each other between containers and then mix their data.

```bash
uv run pytest
uv run ruff check .
uv run mypy
```
