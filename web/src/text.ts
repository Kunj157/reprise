export const kindName = (kind: string) => kind.charAt(0).toUpperCase() + kind.slice(1);

export const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? "" : "s"}`;

/** A place on the map, in metres. */
export const place = (x: number | null | undefined, y: number | null | undefined) =>
  x == null || y == null ? "" : `(${x.toFixed(1)}, ${y.toFixed(1)})`;

export const day = (time: string) =>
  new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(
    new Date(time),
  );

/** How a drive ended, in a few words. */
export function ending(drive: { result: string; failed_step: string | null; place: number[] | null }): string {
  if (drive.result === "succeeded") return "Goal reached";
  const step = drive.failed_step ? `${kindName(drive.failed_step)} failed` : "Nav2 gave up";
  const at = place(drive.place?.[0], drive.place?.[1]);
  return at ? `${step} at ${at}` : step;
}
