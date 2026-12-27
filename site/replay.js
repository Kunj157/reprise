const LEFT = -1.3, TOP = 2.3, WIDTH = 8.6; // metres that a floor plan shows
const ROBOT = 0.22; // radius in metres
const PAUSE_AT_END = 2.5; // seconds
const color = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const INK = color("--ink"), LASER = color("--laser"), MUTED = color("--muted");

const STORY = {
  closed: "A box fills the door. The robot finds no path, tries its recovery actions and gives up. In the rebuild, the search fails one second later.",
  narrow: "The robot is 0.44 m wide, and the gap is one centimetre more. For the robot that is too little.",
  wide: "The same box, 0.20 m shorter. The robot drives past it in both worlds. In the rebuild, one path search fails on the way.",
  clear: "No box. The rebuild must not invent one.",
};

const element = (id) => document.getElementById(id);
const sides = ["original", "rebuilt"];
const slider = element("time"), play = element("play");
const loaded = {};
let data = null, time = 0, playing = !matchMedia("(prefers-reduced-motion: reduce)").matches, last = 0;

const length = () => Math.max(...sides.map((side) => data[side].seconds));

function draw(side) {
  const canvas = element(side), drive = data[side], pen = canvas.getContext("2d");
  const ratio = devicePixelRatio || 1, width = Math.round(canvas.clientWidth * ratio), height = Math.round(canvas.clientHeight * ratio);
  if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height });
  const scale = width / WIDTH;
  pen.setTransform(1, 0, 0, 1, 0, 0);
  pen.clearRect(0, 0, width, height);
  pen.setTransform(scale, 0, 0, -scale, -LEFT * scale, TOP * scale);

  const now = Math.min(time, drive.seconds);
  let index = drive.frames.findLastIndex((frame) => frame.t <= now);
  if (index < 0) index = 0;
  const frame = drive.frames[index], next = drive.frames[index + 1];

  pen.fillStyle = INK;
  for (const wall of drive.walls) box(pen, wall, "fill");
  if (drive.box && now >= drive.box_seen) {
    pen.globalAlpha = 0.12;
    pen.fillStyle = LASER;
    box(pen, drive.box, "fill");
    pen.globalAlpha = 1;
    pen.strokeStyle = LASER;
    pen.lineWidth = 0.025;
    box(pen, drive.box, "stroke");
  }

  pen.fillStyle = LASER;
  for (let i = 0; i < frame.scan.length; i += 2) {
    pen.beginPath();
    pen.arc(frame.scan[i] / 100, frame.scan[i + 1] / 100, 0.024, 0, 7);
    pen.fill();
  }

  pen.strokeStyle = MUTED;
  pen.lineWidth = 0.02;
  pen.beginPath();
  for (const past of drive.frames.slice(0, index + 1)) pen.lineTo(past.pose[0], past.pose[1]);
  pen.stroke();

  const [x, y] = drive.goal;
  pen.strokeStyle = INK;
  pen.beginPath();
  pen.arc(x, y, 0.1, 0, 7);
  pen.moveTo(x + 0.03, y);
  pen.arc(x, y, 0.03, 0, 7);
  pen.stroke();

  if (drive.failure && now >= drive.failure.t) {
    const [fx, fy] = drive.failure.place;
    pen.strokeStyle = LASER;
    pen.lineWidth = 0.05;
    pen.beginPath();
    pen.moveTo(fx - 0.13, fy - 0.13); pen.lineTo(fx + 0.13, fy + 0.13);
    pen.moveTo(fx + 0.13, fy - 0.13); pen.lineTo(fx - 0.13, fy + 0.13);
    pen.stroke();
  }

  const part = next ? (now - frame.t) / (next.t - frame.t) : 0;
  const to = next ? next.pose : frame.pose;
  const turn = Math.atan2(Math.sin(to[2] - frame.pose[2]), Math.cos(to[2] - frame.pose[2]));
  const robot = [frame.pose[0] + part * (to[0] - frame.pose[0]), frame.pose[1] + part * (to[1] - frame.pose[1]), frame.pose[2] + part * turn];
  pen.strokeStyle = INK;
  pen.lineWidth = 0.035;
  pen.beginPath();
  pen.arc(robot[0], robot[1], ROBOT, 0, 7);
  pen.moveTo(robot[0], robot[1]);
  pen.lineTo(robot[0] + ROBOT * Math.cos(robot[2]), robot[1] + ROBOT * Math.sin(robot[2]));
  pen.stroke();

  const label = element(`end-${side}`), ended = time >= drive.seconds;
  label.classList.toggle("failed", ended && drive.result !== "succeeded");
  label.textContent = !ended ? "Driving" : drive.result === "succeeded" ? `Goal, ${drive.seconds.toFixed(1)} s` : `Gave up, ${drive.seconds.toFixed(1)} s`;
}

function box(pen, [x, y, yaw, along, across], how) {
  pen.save();
  pen.translate(x, y);
  pen.rotate(yaw);
  pen[`${how}Rect`](-along / 2, -across / 2, along, across);
  pen.restore();
}

function show() {
  if (!data) return;
  sides.forEach(draw);
  slider.value = Math.min(time, length());
  slider.setAttribute("aria-valuetext", `${time.toFixed(1)} seconds`);
  element("clock").textContent = `${Math.min(time, length()).toFixed(1)} of ${length().toFixed(1)} s`;
}

function setPlaying(value) {
  playing = value;
  play.classList.toggle("playing", value);
  play.setAttribute("aria-label", value ? "Pause" : "Play");
}

function tick(stamp) {
  const passed = Math.min((stamp - last) / 1000, 0.1);
  last = stamp;
  if (playing && data) {
    time += passed;
    if (time > length() + PAUSE_AT_END) time = 0;
    show();
  }
  requestAnimationFrame(tick);
}

let wanted = "closed";
async function choose(name) {
  wanted = name;
  for (const button of document.querySelectorAll("[data-case]")) button.setAttribute("aria-pressed", button.dataset.case === name);
  element("story").textContent = STORY[name];
  loaded[name] ??= await (await fetch(`data/${name}.json`)).json();
  if (wanted !== name) return; // a later click was faster
  data = loaded[name];
  time = playing ? 0 : length();
  slider.max = length();
  show();
}

document.querySelector(".cases").addEventListener("click", (event) => event.target.dataset.case && choose(event.target.dataset.case));
play.addEventListener("click", () => {
  if (!playing && data && time >= length()) time = 0;
  setPlaying(!playing);
});
slider.addEventListener("input", () => { setPlaying(false); time = Number(slider.value); show(); });
addEventListener("resize", show);

async function results() {
  const proof = await (await fetch("data/proof.json")).json();
  const [head, body] = document.querySelectorAll("#proof-table thead, #proof-table tbody");
  const titles = head.insertRow();
  const title = (content) => {
    const cell = document.createElement("th");
    cell.append(content);
    titles.append(cell);
  };
  title("Check");
  for (const { run, link } of proof.runs) title(Object.assign(document.createElement("a"), { href: link, textContent: `Run ${run}` }));
  title("Limit");
  proof.runs[0].checks.forEach((check, number) => {
    const row = body.insertRow();
    row.insertCell().textContent = check.name;
    for (const { checks } of proof.runs) {
      const cell = row.insertCell(), { result, passed } = checks[number];
      cell.classList.toggle("failed", !passed);
      cell.textContent = passed ? result : `${result}, failed`;
    }
    row.insertCell().textContent = check.limit;
  });
  const gate = await (await fetch("data/gate.json")).json();
  for (const text of gate.text) {
    const line = document.createElement("p");
    line.textContent = text;
    element("gate-text").append(line);
  }
  const links = document.createElement("p");
  links.className = "links";
  for (const { text, url } of gate.links) links.append(Object.assign(document.createElement("a"), { href: url, textContent: text }));
  element("gate-text").append(links);
}

setPlaying(playing);
choose("closed");
results();
requestAnimationFrame(tick);
