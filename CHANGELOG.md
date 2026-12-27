# Changelog

All notable changes to this project are in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.0] - 2026-12-27

### Added

- The server brings a release to the robots in stages. It looks at the drives of each stage with the rule of the gate, then goes on or takes the release back.
- Only a release that passed the gate can start. A person can stop a rollout at any time.
- The report of `reprise gate --report FILE` names the settings that the gate tested. The server accepts only these settings.
- The web app shows each rollout with its stages, robots and drives.
- `reprise-server add-robot NAME --no-releases` is for computers that only send recordings.
- An experiment with eight simulated robots: a good release reaches all of them, and a faulty one comes back by itself.

## [0.10.0] - 2026-12-27

### Added

- A web app shows the groups of failures, their drives, and a 3D replay of the recording beside its rebuilt drive. The server gives it out at `/app/`.
- The server connects a rebuilt drive with its original and says if both end in the same way.
- `reprise view` writes the replay as a file for the Rerun viewer.
- The public page has a stored copy of the web app with simulated drives. GitHub tests both in a browser before it publishes them.

## [0.9.0] - 2026-12-27

### Added

- [A measurement of the error rates of the gate](docs/gate-errors.md): 40 releases with drawn settings and 1200 drives. The gate made no wrong decision about a clearly good or a clearly faulty release.
- `reprise gate --report FILE` writes the decision and the end of each drive.

## [0.8.0] - 2026-12-27

### Added

- `reprise triage` names the kind of a failure, with the facts behind it: late sensor, localization jump, blocked way or unknown.
- The server does this for each new recording and puts similar failures into one group. `GET /groups` lists the groups, and `GET /recordings?group=ID` shows the drives of one.
- `reprise-server triage` sorts all stored recordings again after a change of the rules.
- A set of 17 recordings with a known cause. GitHub checks each rule with it.

## [0.7.0] - 2026-12-27

### Added

- Two more kinds of failure. The rebuild finds late laser scans and a sudden jump of the localization in the recording, and repeats them in simulation.
- The minimizer can leave out such a fault, move it to the start of the drive, and make it smaller.
- [A plan with fixed limits](docs/sensor-faults.md) and its results: fifty original drives and their rebuilt drives.

### Fixed

- The server no longer stops at its first start when the storage needs longer than the server.

## [0.6.0] - 2026-12-27

### Added

- `reprise-uploader`, a C++ program for the robot, sends the recordings of the recorder to the server. After a network loss or a restart, it sends only the parts that are missing.
- A test on GitHub cuts the network and kills the program during an upload. The file must arrive complete and one time.

## [0.5.0] - 2026-12-27

### Added

- `reprise-server` takes recordings from robots. Files go in parts from the robot to an S3 storage, so an upload continues after a network loss.
- The server checks each file. It refuses damaged files, files without a result, and files with topics that only a simulator has.
- For each recording, it keeps the release and the settings of the robot, the result, the first failed step and the place.
- `deploy/compose.yaml` starts the server with PostgreSQL and SeaweedFS.

## [0.4.0] - 2026-12-27

### Added

- The gate has a third result, "not enough evidence". It does not let the release out.
- `reprise gate --runs N` drives each scenario N times and only counts the goals, for measurements. `--only NAME` drives one scenario.
- The plan for the way to version 1.0.

### Changed

- The gate drives until the result is clear, up to 10 times, instead of 3 times. The rule and its exact error rates are in the plan.
- A broken simulation in one scenario no longer stops the other scenarios.
- GitHub runs one job for each scenario.
- The page shows the new sign in its header.

## [0.3.1] - 2026-12-27

### Changed

- The icon of the page is now the repeat sign from music. The red cross looked like an error.

## [0.3.0] - 2026-12-27

### Added

- A landing page with a live 3D view: real camera footage of a robot stands inside the walls that Reprise made from its map.
- A 3D replay of the original drives and their rebuilds that the visitor can turn.
- The search for objects on a real recording. It found a chair that the map does not show, and it missed the same chair in other parts of the drive.
- A film of 84 seconds that follows one failure to the blocked release, with the code that draws it.

## [0.2.1] - 2026-12-27

### Added

- A check of the whole chain: the recorder saves a failure, `reprise minimize` cuts it, and the gate passes the good release and blocks the faulty one.

## [0.2.0] - 2026-12-27

### Added

- `recorder`, a ROS 2 node in C++, keeps the last moments of a robot in memory and writes them to a file when a goal of Nav2 fails.

## [0.1.0] - 2026-12-27

### Added

- [A page](https://kunj157.github.io/reprise/) replays original drives next to their rebuilds and shows the results of all proof runs.
- `reprise gate` drives all stored scenarios with a release of the robot and blocks it if one drive fails. GitHub runs it for each change of the robot, the scenarios or the simulation.
- `reprise minimize` cuts a rebuilt drive as long as the robot still fails in the same step.
- The first stored scenario: a faulty release with a robot radius of 0.32 m refused a door that is wide enough.
- Rebuild: the box appears again at the moment when the robot first saw it. Before, it came too early. The first proof run found this.
- The first proof on GitHub: forty original drives, their rebuilds, and a report that checks the limits of the plan.
- `reprise rebuild` makes a simulation from a recording alone: walls from the map, and boxes from laser points on free floor.
- A simulated world with two rooms and a door. A box can appear in the door when the robot comes near. The robot drew the map itself.
- `reprise end` says how a recorded drive ended: the result, the first step that failed and the place of the robot.
- The reader refuses a recording with topics that only a simulator has.
- An image with ROS 2, Nav2, Gazebo and the scenario runner. In it, a simulated robot drives to a goal, and the drive is recorded.
- GitHub runs this drive for each change of the image or the scenario. An image from `dev` that passes goes to the registry.
- The plan for the first proof: a robot finds its way blocked, and Reprise repeats the failure from the recording alone.
