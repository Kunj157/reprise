# Reprise

Reprise turns a robot failure into a simulation test that blocks bad releases.

1. A robot fails, and its recording is saved.
2. Reprise builds the same situation in simulation from the recording.
3. It proves that the same failure occurs.
4. It cuts the scenario to the smallest form that still fails.
5. That scenario stays as a test for every later version.

Status: nothing works yet. The first goal is one proof, with a robot that finds its way blocked. See [the plan](docs/first-proof.md).

All robots in this project are simulated. A result here does not prove that the method works on a real robot.
