import { useEffect } from "react";
import { WrongToken, details } from "./data";
import { ending } from "./text";
import { useLoaded } from "./use";
import { Viewer } from "./Viewer";

/** One recorded drive, beside its rebuilt one if there is one. */
export function Drive({ id, refuse }: { id: string; refuse: () => void }) {
  const loaded = useLoaded(id, (signal) => details(id, signal));
  const refused = loaded.state === "failed" && loaded.error instanceof WrongToken;
  useEffect(() => {
    if (refused) refuse();
  });
  if (loaded.state === "loading") return <div className="stage quiet" role="status">Loading the drive</div>;
  if (loaded.state === "failed")
    return (
      <div className="stage quiet" role="alert">
        The drive does not load: {loaded.error.message}
      </div>
    );
  const drive = loaded.value;
  const { rebuilt } = drive;
  return (
    <section aria-label="Replay">
      <p className="reason">{drive.reason}</p>
      <figure>
        <figcaption className={rebuilt ? "both" : undefined}>
          <End title="Recorded drive" text={ending(drive)} failed={drive.result !== "succeeded"} />
          {rebuilt && (
            <End title="Rebuilt from the recording" text={ending(rebuilt)} failed={rebuilt.result !== "succeeded"} />
          )}
        </figcaption>
        <Viewer id={id} both={rebuilt !== null} />
      </figure>
      <p className="verdict">
        {!rebuilt
          ? "Nobody has rebuilt this drive yet"
          : !rebuilt.same
            ? "The rebuilt drive ends in another way, so it cannot become a test"
            : drive.result === "succeeded"
              ? "The rebuilt drive also reaches the goal"
              : "The rebuilt drive ends in the same way, so this failure can become a test"}
      </p>
    </section>
  );
}

function End({ title, text, failed }: { title: string; text: string; failed: boolean }) {
  return (
    <span className="end">
      <strong>{title}</strong>
      <span className={failed ? "failed" : undefined}>{text}</span>
    </span>
  );
}
