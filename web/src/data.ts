/** The answers of the server. The public page has a stored copy of them in `data/`. */

export type Place = [x: number, y: number, yaw: number];

export interface Group {
  id: number;
  kind: string;
  failed_step: string | null;
  x: number | null;
  y: number | null;
  failures: number;
  robots: number;
  releases: string[];
  first: string;
  last: string;
  reason: string;
}

export interface Recording {
  id: string;
  robot: string;
  name: string;
  release: string;
  created: string;
  result: string;
  failed_step: string | null;
  place: Place | null;
  seconds: number | null;
  kind: string;
  reason: string;
  group_id: number | null;
}

export interface Rebuilt {
  id: string;
  result: string;
  failed_step: string | null;
  place: Place | null;
  /** The rebuilt drive ended like the recorded one. */
  same: boolean;
}

export interface Details extends Recording {
  rebuilt: Rebuilt | null;
}

export interface Stage {
  percent: number;
  /** All robots that have the release in this stage. */
  robots: string[];
  goals: number;
  drives: { robot: string; result: string; failed_step: string | null; created: string }[];
}

export interface Rollout {
  id: number;
  release: string;
  previous: string | null;
  /** The number of the stage that runs, or the last one that ran. The first one is 0. */
  stage: number;
  stages: Stage[];
  state: "running" | "done" | "rolled back";
  reason: string | null;
  created: string;
}

/** The public page is built with this setting. It has no server. */
export const STORED = import.meta.env.VITE_STORED === "1";

export class WrongToken extends Error {}

const TOKEN = "reprise-read-token";
export const token = {
  get: () => sessionStorage.getItem(TOKEN) ?? "",
  set: (value: string) => sessionStorage.setItem(TOKEN, value),
  clear: () => sessionStorage.removeItem(TOKEN),
};

async function answer(path: string, stored: string, signal?: AbortSignal): Promise<Response> {
  const request = STORED
    ? fetch(`data/${stored}`, { signal })
    : fetch(path, { signal, headers: { Authorization: `Bearer ${token.get()}` } });
  const response = await request;
  if (response.status === 401 || response.status === 403) throw new WrongToken();
  if (!response.ok) {
    const text = await response.json().then((body) => String(body.detail), () => "");
    throw new Error(text || `The server answered ${response.status}.`);
  }
  return response;
}

export const groups = async (signal: AbortSignal): Promise<Group[]> =>
  (await answer("/groups", "groups.json", signal)).json();

/** The newest 200 drives. */
export const recordings = async (signal: AbortSignal): Promise<Recording[]> =>
  (await answer("/recordings?limit=200", "recordings.json", signal)).json();

export const rollouts = async (signal: AbortSignal): Promise<Rollout[]> =>
  (await answer("/rollouts", "rollouts.json", signal)).json();

export const details = async (id: string, signal: AbortSignal): Promise<Details> =>
  (await answer(`/recordings/${id}`, `${id}.json`, signal)).json();

export const view = async (id: string, signal: AbortSignal): Promise<Uint8Array> =>
  new Uint8Array(await (await answer(`/recordings/${id}/view`, `${id}.rrd`, signal)).arrayBuffer());
