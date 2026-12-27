import { useEffect } from "react";
import type { Rollout, Stage } from "./data";
import { day, ending, plural } from "./text";

const STATES = { running: "Running", done: "On all robots", "rolled back": "Taken back" };

export function Rollouts({ rollouts }: { rollouts: Rollout[] }) {
  useEffect(() => {
    document.title = "Rollouts · Reprise";
  }, []);
  return (
    <>
      <header>
        <h1>Rollouts</h1>
        <p>A release goes to more robots only after enough drives reached the goal</p>
      </header>
      {rollouts.map((one) => (
        <One key={one.id} rollout={one} />
      ))}
    </>
  );
}

function One({ rollout }: { rollout: Rollout }) {
  const back = rollout.state === "rolled back";
  return (
    <section className="rollout" aria-labelledby={`rollout-${rollout.id}`}>
      <div className="title">
        <h2 id={`rollout-${rollout.id}`}>Release {rollout.release}</h2>
        <strong className={back ? "failed" : undefined}>{STATES[rollout.state]}</strong>
        <time dateTime={rollout.created}>{day(rollout.created)}</time>
      </div>
      <p>{back ? `${rollout.reason}. ${rollout.previous ? `The robots drive with ${rollout.previous} again.` : ""}` : told(rollout)}</p>
      <ol>
        {rollout.stages.map((stage, number) => (
          <StageOf key={stage.percent} stage={stage} number={number} reached={number <= rollout.stage} />
        ))}
      </ol>
    </section>
  );
}

function StageOf({ stage, number, reached }: { stage: Stage; number: number; reached: boolean }) {
  return (
    <li className={reached ? undefined : "waiting"}>
      <h3>
        Stage {number + 1} <span>{plural(stage.robots.length, "robot")}</span>
      </h3>
      <ul>
        {(reached ? stage.robots : []).map((robot) => {
          const drives = stage.drives.filter((one) => one.robot === robot);
          return (
            <li key={robot}>
              <span>{robot}</span>
              <span className="marks" role="img" aria-label={marks(drives)}>
                {drives.map((one, index) => (
                  <i key={index} className={one.result} title={ending({ ...one, place: null })} />
                ))}
              </span>
            </li>
          );
        })}
      </ul>
      <p>{reached ? `${stage.goals} of ${plural(stage.drives.length, "drive")} reached the goal` : "Not reached"}</p>
    </li>
  );
}

const marks = (drives: Stage["drives"]) => {
  const goals = drives.filter((one) => one.result === "succeeded").length;
  return `${goals} of ${plural(drives.length, "drive")} reached the goal`;
};

const told = (rollout: Rollout) => {
  const { length } = rollout.stages.flatMap((stage) => stage.drives);
  return rollout.state === "done" ? `${plural(length, "drive")} were enough for all stages` : `${plural(length, "drive")} so far`;
};
