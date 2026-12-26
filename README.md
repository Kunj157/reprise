# Reprise

Reprise turns a robot failure into a simulation test that blocks bad releases.

1. A robot fails, and its recording is saved.
2. Reprise builds the same situation in simulation from the recording.
3. It proves that the same failure occurs.
4. It cuts the scenario to the smallest form that still fails.
5. That scenario stays as a test for every later version.

Status: a simulated robot drives to a goal and records the drive. Nothing else works yet. The first goal is one proof, with a robot that finds its way blocked. See [the plan](docs/first-proof.md).

All robots in this project are simulated. A result here does not prove that the method works on a real robot.

## Run the drive

You need Docker and about 6 GB of free disk space.

```bash
docker build -t reprise-sim docker
sim/run.sh reprise-sim sim/normal_drive.osc runs/normal
```

The folder `runs/normal` then holds the recording, the log and the measurement. Use a new folder for each run.

Each run gets a Docker network of its own. On a shared network, two runs at the same time see each other's robots, and their data mixes.
