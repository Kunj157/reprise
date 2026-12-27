# Plan from 0.3 to 1.0

Each part is one release. A part is done only when its check runs on GitHub and is green.

| Version | Part | Done when |
|---|---|---|
| 0.4.0 | Gate with a third result, "not enough evidence" | A sequential test decides after each drive. Unit tests cover pass, block, undecided and a broken simulation. The stored scenario still passes with the good release |
| 0.5.0 | Backend: FastAPI, PostgreSQL, S3 storage | An upload that stops in the middle continues. Damaged files and simulator topics are refused. Tests run against a real PostgreSQL and a real S3 server |
| 0.6.0 | Upload from the recorder (C++) | A test cuts the network during an upload, and the file arrives complete, one time |
| 0.7.0 | Two more failure types: localization jump and late sensor | Rebuild and minimizer repeat them from the recording alone. A plan with fixed limits is merged before the final runs, as for the first proof |
| 0.8.0 | Triage | Rules name the type of a failure. Similar failures form one group. Real recordings with a known cause check each rule, and a type without a recording gets no rule |
| 0.9.0 | Error rates of the gate | Many good and faulty releases, each with a known answer. The report gives both rates with their uncertainty |
| 0.10.0 | Web app: React, TypeScript, Rerun viewer | It shows groups, recordings, and original beside rebuild, with data from the backend. A browser test runs on GitHub. The public page shows a stored copy of the data |
| 1.0.0 | Staged rollout on a simulated fleet | A faulty release goes back by itself, a good one reaches all robots |

All parts are done. The [changelog](../CHANGELOG.md) has the details of each version.

The results: [three kinds of failure](sensor-faults.md), [error rates of the gate](gate-errors.md) and [the rollout on eight simulated robots](https://github.com/Kunj157/reprise/actions/runs/52096018566).

These points stay open after 1.0:

- Nothing here ran on a real robot. Real data tested only the walls and the search for objects.
- There is one robot model, one floor plan and one stored scenario.
- The gate does not find every fault that shows only in some drives.
- The server believes the results that its robots report, and it needs a proxy with TLS.

## Gate

A sequential probability ratio test compares two robots, a good one and a bad one, and stops as soon as the drives fit clearly to one of them. Both kinds of error have a limit of 5 %.

[A measurement](https://github.com/Kunj157/reprise/actions/runs/52083528884) on 2026-12-27 drove the stored scenario 30 times with each release. The good one reached the goal 30 times, the faulty one never. So a good release reaches it in at least 90 % of its drives (one-sided bound, 95 % confidence). The rule uses 95 % for a good release.

The rate of a bad release is a choice: 50 %. A fault that shows more often than that is caught. The faulty release of the measurement is far below it.

The rule stops after 10 drives. All possible orders of goals and failures give its exact results:

| The release reaches the goal in | Passes | Blocked | Not enough evidence |
|---|---|---|---|
| 100 % of its drives | 100 % | 0 % | 0 % |
| 95 % | 93 % | 2 % | 5 % |
| 80 % | 46 % | 30 % | 24 % |
| 50 % | 4 % | 91 % | 5 % |
| 0 % | 0 % | 100 % | 0 % |

So a fault that shows in one of five drives still passes about every second time.

If the drives do not decide, or if the simulation breaks, the result is "not enough evidence". It does not let the release out.

## Tools that exist already

- Uploads in parts: the multipart upload of S3 with signed links. Reprise does not get its own protocol.
- Network faults in tests: Toxiproxy.
- Sensor and position faults: small ROS 2 nodes between the simulator and the robot, because the scenario runner has no action for them.

## Rules that stay

- No hardware and no paid service.
- The rebuild sees only what a real robot logs.
- Limits are fixed before the final runs. Runs that fail stay in the report.
- Simulated fleet and simulated robots are named as simulated.
