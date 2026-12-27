import type { WebViewer } from "@rerun-io/web-viewer";
import { useEffect, useRef, useState } from "react";
import { view } from "./data";
import { useWide } from "./use";

/** The Rerun viewer needs 20 MB on the way to the browser. A phone asks before it loads that. */
export function Viewer({ id, both }: { id: string; both: boolean }) {
  const wide = useWide();
  const [wanted, setWanted] = useState(false);
  if (!wide && !wanted) {
    return (
      <div className="stage quiet">
        <p>The 3D replay loads about 20 MB</p>
        <button className="button" onClick={() => setWanted(true)}>
          Load the replay
        </button>
      </div>
    );
  }
  return <Stage key={id} id={id} both={both} />;
}

const TIMELINE = "drive";
const SECOND = 1e9; // the viewer counts in nanoseconds

function Stage({ id, both }: { id: string; both: boolean }) {
  const place = useRef<HTMLDivElement>(null);
  const player = useRef<WebViewer>(undefined);
  const [state, setState] = useState<"loading" | "ready" | Error>("loading");
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [length, setLength] = useState(0);

  useEffect(() => {
    const stop = new AbortController();
    let viewer: WebViewer | undefined;
    const run = async () => {
      const [{ WebViewer }, file] = await Promise.all([import("@rerun-io/web-viewer"), view(id, stop.signal)]);
      if (stop.signal.aborted) return;
      viewer = new WebViewer();
      await viewer.start(null, place.current, {
        width: "100%",
        height: "100%",
        theme: "dark",
        hideWelcomeScreen: true,
        analytics: "off",
        checkForUpdatesOnStartup: false,
      });
      if (stop.signal.aborted) return viewer.stop();
      player.current = viewer;
      viewer.overridePanelState("time", "hidden");
      viewer.on("time_update", (event) => setTime(event.time / SECOND));
      const channel = viewer.openChannel("recording");
      channel.send_rrd(file);
      channel.close();
      const end = await endOf(viewer, stop.signal);
      if (end === undefined) return;
      const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
      // Without motion, the end of the drive says the most.
      await viewer.setTime({
        timeline: TIMELINE,
        durationNanos: calm ? end : 0n,
        playState: calm ? "paused" : "playing",
      });
      setLength(Number(end) / SECOND);
      setPlaying(!calm);
      setState("ready");
    };
    run().catch((error: unknown) => {
      if (!stop.signal.aborted) setState(error instanceof Error ? error : new Error(String(error)));
    });
    return () => {
      stop.abort();
      player.current = undefined;
      if (viewer?.ready) viewer.stop();
    };
  }, [id]);

  const play = (wanted: boolean) => {
    void player.current?.setTime({ timeline: TIMELINE, playState: wanted ? "playing" : "paused" });
    setPlaying(wanted);
  };
  const move = (to: number) => {
    const durationNanos = BigInt(Math.round(to * SECOND));
    void player.current?.setTime({ timeline: TIMELINE, durationNanos, playState: "paused" });
    setPlaying(false);
    setTime(to);
  };
  const ready = state === "ready";

  return (
    <>
      <div className="stage" data-state={state instanceof Error ? "failed" : state}>
        <div className="canvas" ref={place} role="group" aria-label={both ? "3D replay of both drives" : "3D replay"} />
        {state === "loading" && (
          <p className="cover" role="status">
            Loading the replay
          </p>
        )}
        {state instanceof Error && (
          <p className="cover" role="alert">
            The replay does not open: {state.message}
          </p>
        )}
      </div>
      <div className="player">
        <button
          className="play"
          aria-label={playing ? "Pause" : "Play"}
          data-playing={playing}
          disabled={!ready}
          onClick={() => play(!playing)}
        />
        <input
          type="range"
          aria-label="Time in the drive"
          min={0}
          max={length || 1}
          step={0.1}
          value={Math.min(time, length)}
          disabled={!ready}
          onChange={(event) => move(event.currentTarget.valueAsNumber)}
        />
        <output>
          {Math.min(time, length).toFixed(1)} of {length.toFixed(1)} s
        </output>
      </div>
    </>
  );
}

/** The viewer reads the file in the background. The end is known when it does not move any more. */
async function endOf(viewer: WebViewer, signal: AbortSignal): Promise<bigint | undefined> {
  let last: bigint | undefined;
  for (let round = 0; round < 100 && !signal.aborted; round++) {
    const { recordings } = await viewer.getState();
    const end = recordings[0]?.timelines.find((one) => one.name === TIMELINE)?.timeRange?.end;
    if (end !== undefined && end === last) return end;
    last = end;
    await new Promise((done) => setTimeout(done, 100));
  }
  if (signal.aborted) return undefined;
  throw new Error("the viewer found no drive in the file");
}
