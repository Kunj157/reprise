import type { Recording } from "./data";
import { day, ending, kindName } from "./text";

export function Drives({ drives, shown, kinds }: { drives: Recording[]; shown?: Recording; kinds: boolean }) {
  return (
    <section className="drives" aria-labelledby="drives">
      <h2 id="drives">Drives</h2>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Received</th>
              <th scope="col">Robot</th>
              <th scope="col">Release</th>
              {kinds && <th scope="col">Kind</th>}
              <th scope="col">End</th>
              <th scope="col" className="number">
                Duration
              </th>
            </tr>
          </thead>
          <tbody>
            {drives.map((drive) => (
              <tr key={drive.id} aria-current={drive === shown ? "true" : undefined}>
                <td>
                  <a href={`#/drives/${drive.id}`}>{day(drive.created)}</a>
                </td>
                <td>{drive.robot}</td>
                <td>{drive.release}</td>
                {kinds && <td>{kindName(drive.kind)}</td>}
                <td>{ending(drive)}</td>
                <td className="number">{drive.seconds === null ? "" : `${drive.seconds.toFixed(1)} s`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
