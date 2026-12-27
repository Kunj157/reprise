import { look, makeCamera, makeRenderer, orbit, THREE, World } from "./stage.js";

const PAUSE_AT_END = 2.5; // seconds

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

const views = {};
const turned = { angle: Math.PI + 0.75, up: 0.8 };

function draw(side) {
  const view = views[side], drive = data[side], canvas = view.canvas;
  const width = canvas.clientWidth, height = canvas.clientHeight;
  if (view.width !== width || view.height !== height) {
    view.renderer.setSize(width, height, false);
    Object.assign(view, { width, height });
  }
  const world = (view.worlds[wanted] ??= new World([drive]));
  world.update(time);
  world.aim(3, 0);
  view.camera.aspect = width / height;
  look(view.camera, orbit(3, 0, 0, 10.8, turned.angle, turned.up), new THREE.Vector3(3, 0, -0.35));
  view.camera.updateProjectionMatrix();
  view.renderer.render(world.scene, view.camera);

  const label = element(`end-${side}`), ended = time >= drive.seconds;
  label.classList.toggle("failed", ended && drive.result !== "succeeded");
  label.textContent = !ended ? "Driving" : drive.result === "succeeded" ? `Goal, ${drive.seconds.toFixed(1)} s` : `Gave up, ${drive.seconds.toFixed(1)} s`;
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
  if (playing && data && seen) {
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

// Both views turn together, so they stay comparable.
function turn(across, along) {
  turned.angle -= across;
  turned.up = Math.min(Math.max(turned.up + along, 0.25), 1.5);
  if (!playing) show();
}
let seen = false;
function start() {
  for (const side of sides) {
    const canvas = element(side);
    views[side] = { canvas, renderer: makeRenderer(canvas, Math.min(devicePixelRatio, 1.5)), camera: makeCamera(34), worlds: {} };
    canvas.addEventListener("pointerdown", (event) => canvas.setPointerCapture(event.pointerId));
    canvas.addEventListener("pointermove", (event) => {
      if (canvas.hasPointerCapture(event.pointerId)) turn(event.movementX * 0.008, event.pointerType === "mouse" ? event.movementY * 0.006 : 0);
    });
  }
  setPlaying(playing);
  choose("closed");
  requestAnimationFrame(tick);
}
results();
new IntersectionObserver(([entry], watcher) => {
  if (!entry.isIntersecting) return;
  watcher.disconnect();
  try { start(); } catch (error) {
    element("replay").classList.add("no-view");
    element("story").textContent = "This browser cannot show 3D. The film shows a similar drive.";
    console.warn(error);
  }
}, { rootMargin: "400px" }).observe(element("replay"));
new IntersectionObserver(([entry]) => { seen = entry.isIntersecting; }).observe(document.querySelector(".twins"));
