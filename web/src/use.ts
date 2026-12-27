import { useEffect, useState } from "react";

export type Loaded<T> = { state: "loading" } | { state: "ready"; value: T } | { state: "failed"; error: Error };

/** Load a value again when the key changes. An old answer never replaces a newer one. */
export function useLoaded<T>(key: string, load: (signal: AbortSignal) => Promise<T>): Loaded<T> {
  const [loaded, setLoaded] = useState<{ key: string; result: Loaded<T> }>();
  useEffect(() => {
    const stop = new AbortController();
    const save = (result: Loaded<T>) => {
      if (!stop.signal.aborted) setLoaded({ key, result });
    };
    load(stop.signal).then(
      (value) => save({ state: "ready", value }),
      (error: unknown) => save({ state: "failed", error: error instanceof Error ? error : new Error(String(error)) }),
    );
    return () => stop.abort();
    // `load` is a new function in each render, and the key says what it loads.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return loaded?.key === key ? loaded.result : { state: "loading" };
}

/** The address after `#/` says what the page shows, so that a link and the back button work. */
export function useRoute(): string[] {
  const read = () => location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const change = () => setRoute(read());
    addEventListener("hashchange", change);
    return () => removeEventListener("hashchange", change);
  }, []);
  return route;
}

export function useWide(): boolean {
  const query = "(min-width: 900px)";
  const [wide, setWide] = useState(() => matchMedia(query).matches);
  useEffect(() => {
    const list = matchMedia(query);
    const change = () => setWide(list.matches);
    list.addEventListener("change", change);
    return () => list.removeEventListener("change", change);
  }, []);
  return wide;
}
