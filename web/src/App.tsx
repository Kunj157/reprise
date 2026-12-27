import { useEffect, useState } from "react";
import { type Group, type Recording, STORED, WrongToken, groups, recordings, rollouts, token } from "./data";
import { Drives } from "./Drives";
import { Drive } from "./Drive";
import { Rollouts } from "./Rollouts";
import { kindName, place, plural } from "./text";
import { useLoaded, useRoute } from "./use";

export function App() {
  const [entry, setEntry] = useState(0);
  const [open, setOpen] = useState(() => STORED || token.get() !== "");
  const [wrong, setWrong] = useState(false);
  if (!open) {
    return (
      <Entrance
        wrong={wrong}
        enter={(value) => {
          token.set(value);
          setWrong(false);
          setEntry(entry + 1);
          setOpen(true);
        }}
      />
    );
  }
  const refuse = () => {
    token.clear();
    setWrong(true);
    setOpen(false);
  };
  return <Workspace key={entry} refuse={refuse} />;
}

function Entrance({ wrong, enter }: { wrong: boolean; enter: (value: string) => void }) {
  return (
    <main className="entrance">
      <Brand />
      <form
        onSubmit={(event) => {
          event.preventDefault();
          const value = new FormData(event.currentTarget).get("token");
          if (typeof value === "string" && value.trim()) enter(value.trim());
        }}
      >
        <label htmlFor="token">Read token of the server</label>
        <input id="token" name="token" type="password" autoComplete="off" autoFocus required aria-invalid={wrong} />
        {wrong && <p role="alert">The server does not know this token</p>}
        <button className="button">Show the failures</button>
      </form>
    </main>
  );
}

function Workspace({ refuse }: { refuse: () => void }) {
  const [section, id] = useRoute();
  const all = useLoaded("all", async (signal) => {
    const [found, drives, releases] = await Promise.all([groups(signal), recordings(signal), rollouts(signal)]);
    return { groups: found, drives, releases };
  });
  const refused = all.state === "failed" && all.error instanceof WrongToken;
  useEffect(() => {
    if (refused) refuse();
  });

  if (all.state !== "ready") {
    return (
      <main className="entrance">
        <Brand />
        {all.state === "loading" ? (
          <p role="status">Loading the failures</p>
        ) : (
          <p role="alert">The failures do not load: {all.error.message}</p>
        )}
      </main>
    );
  }

  const { groups: found, drives, releases } = all.value;
  const rolling = section === "rollouts";
  const drive = section === "drives" ? drives.find((one) => one.id === id) : undefined;
  const group =
    section === "groups"
      ? found.find((one) => String(one.id) === id)
      : drive
        ? found.find((one) => one.id === drive.group_id)
        : section
          ? undefined
          : found[0];
  const everything = !group && !rolling;
  const listed = group ? drives.filter((one) => one.group_id === group.id) : drives;
  const shown = drive ?? listed[0];

  return (
    <div className="workspace">
      <aside>
        <Brand />
        <nav aria-label="Failures">
          <h2>Failures</h2>
          <ul>
            {found.map((one) => (
              <li key={one.id}>
                <a href={`#/groups/${one.id}`} aria-current={one === group ? "page" : undefined}>
                  <span>{kindName(one.kind)}</span>
                  <span className="number">{one.failures}</span>
                  <small>{where(one)}</small>
                </a>
              </li>
            ))}
            {found.length === 0 && <li className="nothing">No robot has failed yet</li>}
          </ul>
          <a className="everything" href="#/drives" aria-current={everything ? "page" : undefined}>
            <span>All drives</span>
            <span className="number">{drives.length}</span>
          </a>
          {releases.length > 0 && (
            <a href="#/rollouts" aria-current={rolling ? "page" : undefined}>
              <span>Rollouts</span>
              <span className="number">{releases.length}</span>
            </a>
          )}
        </nav>
        {STORED && (
          <p className="note">
            Stored copy of a server. One simulated robot made all drives. The robot names and the releases are
            invented. <a href="../">About Reprise</a>
          </p>
        )}
      </aside>
      <main>
        {rolling ? (
          <Rollouts rollouts={releases} />
        ) : (
          <>
            <Heading group={group} drives={listed} />
            {shown ? <Drive key={shown.id} id={shown.id} refuse={refuse} /> : <Empty />}
            {listed.length > 0 && <Drives drives={listed} shown={shown} kinds={everything} />}
          </>
        )}
      </main>
    </div>
  );
}

function Heading({ group, drives }: { group: Group | undefined; drives: Recording[] }) {
  const title = group ? kindName(group.kind) : "All drives";
  useEffect(() => {
    document.title = `${title} · Reprise`;
  }, [title]);
  if (!group) {
    const goals = drives.filter((one) => one.result === "succeeded").length;
    return (
      <header>
        <h1>{title}</h1>
        <p>
          {goals} of {plural(drives.length, "drive")} reached the goal
        </p>
      </header>
    );
  }
  return (
    <header>
      <h1>
        {title} <span className="where">{place(group.x, group.y)}</span>
      </h1>
      <p>
        {plural(group.failures, "drive")} of {plural(group.robots, "robot")} failed here with{" "}
        {plural(group.releases.length, "release")}: {group.releases.join(", ")}
      </p>
    </header>
  );
}

function Empty() {
  return (
    <div className="stage quiet">
      <p>No drive is here yet. The uploader on the robot sends each failed one</p>
    </div>
  );
}

function Brand() {
  return (
    <a className="brand" href="#/">
      <img src="./icon.svg?v=2" alt="" width="24" height="24" />
      Reprise
    </a>
  );
}

const where = (group: Group) =>
  `${group.failed_step ? `${kindName(group.failed_step)} failed` : "Nav2 gave up"} near ${place(group.x, group.y)}`;
