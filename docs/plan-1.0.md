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

## Gate

A sequential probability ratio test compares two robots, a good one and a bad one, and stops as soon as the drives fit clearly to one of them. Both kinds of error have a limit of 5 %.

The two rates come from a measurement, not from a guess: 30 drives of the stored scenario with the good release and 30 with the faulty one. A table of all possible results gives the true error rates of the rule.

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
