// The film of Reprise. render(time) draws one moment; the same time always gives the same picture.
import { clamp, ease, EYE_FOV, lens, look, makeCamera, makeRenderer, mix, orbit, THREE, World } from "../site/stage.js";

const load = async (name) => (await fetch(`../site/data/${name}.json`)).json();
const [real, chain] = await Promise.all(["real", "chain"].map(load));
const frames = new URLSearchParams(location.search).get("frames") ?? "frames";
const element = (id) => document.getElementById(id);
const canvas = element("view"), still = element("still"), layer = element("layer"), tags = element("tags");
const renderer = makeRenderer(canvas, 1);
renderer.setSize(1920, 1080, false);
renderer.setScissorTest(true);
const camera = makeCamera();
const vector = (x, y, z) => new THREE.Vector3(x, y, z);

const picture = (url) => new Promise((done, fail) => { const image = new Image(); image.onload = () => done(image); image.onerror = fail; image.src = url; });
const footage = new THREE.Texture();
footage.colorSpace = THREE.SRGBColorSpace;
footage.generateMipmaps = false;
footage.minFilter = 1006;
const chairPicture = await picture("../site/media/chair.jpg");

const { walls } = chain, lazy = new Map();
const world = (name, make) => lazy.get(name) ?? (lazy.set(name, make()), lazy.get(name));
const WORLDS = {
  door: () => new World([real.door], { robot: "jackal", footage, cloud: true, fog: [7, 17], height: 2.7 }),
  original: () => new World([chain.original], { ring: 0.32 }),
  rebuilt: () => new World([chain.rebuilt], { ring: 0.32 }),
  cut: () => new World([chain.rebuilt], { ring: 0.32 }),
  good: () => new World(chain.good.map((drive) => ({ ...drive, walls })), { ring: 0.22, ghosts: true }),
  faulty: () => new World(chain.faulty.map((drive) => ({ ...drive, walls })), { ring: 0.32, ghosts: true }),
};
const get = (name) => world(name, WORLDS[name]);

function draw(world, { x = 0, width = 1920 } = {}) {
  renderer.setViewport(x, 0, width, 1080);
  renderer.setScissor(x, 0, width, 1080);
  camera.aspect = width / 1080;
  camera.updateProjectionMatrix();
  renderer.render(world.scene, camera);
}

const tag = (x, name, text, opacity = 1) => `<div class="tag" style="left:${x}px;opacity:${opacity}"><i></i><b>${name}</b><span>${text}</span></div>`;
const CREDIT = "Real drive: Semantic2D dataset by Xie, Pan, Zhang, Pan and Dames, CC BY 4.0, cropped, laser drawn on top";

const SHOTS = [
  { from: 0, to: 8, credit: CREDIT, words: [[0.6, 4, "A real robot drives through a real building"], [4.3, 7.8, "Its laser sees one thin slice of the world"]],
    async draw(t) { await doorShot(1 + t * 1.3, 0, ease((t - 3.6) / 0.6)); return tag(96, "Real recording", "camera and laser of the robot"); } },
  { from: 8, to: 17, credit: CREDIT, words: [[0.4, 4.4, "Its own map is enough to build the place again"], [4.8, 8.8, "Reprise raises the walls from that map"]],
    async draw(t) { await doorShot(11.4 + t * 0.85, t, 1); return tag(96, "Real recording", "rebuilt in 3D by Reprise"); } },
  { from: 17, to: 24, credit: CREDIT, words: [[0.4, 3, "Then it looks for what the map does not show"], [3.3, 6.8, "This chair", "Found from the laser alone, by the unchanged code of Reprise"]],
    async draw(t) { chairShot(t); return tag(96, "Real recording", "20 seconds of the same drive"); } },
  { from: 24, to: 37, words: [[0.4, 4, "Somebody enters a wrong robot size", "Radius 0.32 m instead of 0.22 m"], [4.3, 8, "The robot refuses a gap that is wide enough", "The gap is 0.65 m. The robot is 0.44 m wide"], [8.3, 12.8, "It gives up, and the recorder saves the drive", "A ROS 2 node in C++ that writes a file only when a goal fails"]], draw: failShot },
  { from: 37, to: 49, words: [[0.4, 4.4, "Rebuilt from the recording alone", "The rebuild never sees the original world"], [4.7, 8, "It fails at the same step"], [8.3, 11.8, "And it gives up again", "The rebuilt box is 5 cm narrower than the original"]], draw: twinShot },
  { from: 49, to: 58.5, words: [[0.4, 9.2, "Cut down to what matters", "A cut stays only if the robot still fails"]], draw: cutShot },
  { from: 58.5, to: 70, words: [[0.4, 5.7, "Every new release must drive it"]], draw: gateShot },
  { from: 70, to: 77, words: [], draw: proofShot },
  { from: 77, to: 84, words: [], draw: endShot },
];
export const LENGTH = 84;

async function doorShot(time, pull, laser) {
  const place = get("door"), { door } = real;
  footage.image = await picture(`${frames}/${String(clamp(Math.floor(time * door.fps), 0, door.camera.length - 1)).padStart(4, "0")}.jpg`);
  footage.needsUpdate = true;
  place.update(time);
  const { eye, target } = place.lens, [x, y, yaw] = place.drives[0].pose;
  const out = ease((pull - 1.6) / 3.4), fade = pull > 0 ? 1 - 0.72 * ease(pull / 1.1) * (1 - ease((pull - 1.7) / 1.4)) : 1;
  place.setHeight(mix(2.7, 0.75, out));
  place.setScreen(mix(0.5, 0.85, out));
  place.picture.material.opacity = fade;
  place.frame.visible = out > 0;
  place.frame.material.opacity = 0.55 * out;
  place.walls.visible = pull > 0;
  place.drives[0].body.visible = place.drives[0].way.visible = out > 0.06;
  place.drives[0].hits.visible = laser > 0;
  place.drives[0].hits.material.opacity = laser;
  place.drives[0].fan.visible = place.drives[0].cloud.visible = out > 0.2;
  const angle = yaw + Math.PI - 0.75 * out - pull * 0.02;
  const far = orbit(x + 0.7 * Math.cos(yaw), y + 0.7 * Math.sin(yaw), 0.2, mix(0.6, 5.2, out), angle, mix(0.1, 0.72, out));
  const from = eye.clone().lerp(far, out), to = target.clone().lerp(vector(x + 0.7 * Math.cos(yaw), y + 0.7 * Math.sin(yaw), 0.15), out);
  look(camera, from, to, mix(EYE_FOV, 40, out));
  place.aim(x, y);
  draw(place);
}

function chairShot(t) {
  still.style.display = "block";
  Object.assign(still, { width: 1920, height: 1080 });
  const pen = still.getContext("2d"), { chair } = real, zoom = mix(1, 1.75, ease((t - 1.4) / 2.6));
  pen.setTransform(zoom, 0, 0, zoom, 0, -(zoom - 1) * 1080 * 0.66);
  pen.imageSmoothingQuality = "high";
  pen.drawImage(chairPicture, 0, 0, 1920, 1080);
  pen.fillStyle = "#ff4b2b";
  const swept = ease(t / 1.6) * 1920;
  for (const [x, y] of chair.laser) if (x * 1920 < swept) { pen.beginPath(); pen.arc(x * 1920, y * 1080, 4 / Math.sqrt(zoom), 0, 7); pen.fill(); }
  const grow = ease((t - 2.6) / 0.9);
  if (grow <= 0) return;
  const low = chair.box.slice(0, 4).map(([x, y]) => [x * 1920, y * 1080]), high = chair.box.slice(4).map(([x, y], i) => [mix(low[i][0], x * 1920, grow), mix(low[i][1], y * 1080, grow)]);
  pen.strokeStyle = "#f1efe8";
  pen.lineWidth = 4 / zoom;
  pen.lineJoin = "round";
  for (const ring of [low, high]) { pen.beginPath(); ring.forEach((p) => pen.lineTo(...p)); pen.closePath(); pen.stroke(); }
  low.forEach((p, i) => { pen.beginPath(); pen.moveTo(...p); pen.lineTo(...high[i]); pen.stroke(); });
}

function failShot(t) {
  const place = get("original"), { original } = chain;
  const time = t < 5.5 ? t * 0.8 : 4.4 + (t - 5.5) * 6;
  place.update(time);
  const out = ease((t - 3) / 5), [x] = place.drives[0].pose;
  look(camera, orbit(mix(x + 0.9, 2.7, out), 0, 0.1, mix(3.6, 7.6, out), Math.PI + 0.55 + t * 0.035, mix(0.42, 0.75, out)), vector(mix(x + 0.9, 2.7, out), 0, mix(0.15, -0.5, out)), 40);
  place.aim(2, 0);
  draw(place);
  const end = original.seconds, done = Math.min(time, end), show = ease((t - 8.7) / 0.6);
  const at = (value) => `${(value / end) * 100}%`;
  layer.innerHTML = `<div class="bar"><div><u style="left:0;width:${at(done)};opacity:0.45"></u><u style="left:0;width:${at(done * show)};background:#ff4b2b"></u>${time >= original.failure.t ? `<em style="left:${at(original.failure.t)}"></em>` : ""}</div>
    <p>${time >= end ? "Goal aborted after 22.9 s" : time >= original.failure.t ? "First failed path search at 3.0 s" : `<span class="mono">${done.toFixed(1)} s</span>`}</p></div>`;
  return tag(96, "Simulation", "a release with a wrong setting");
}

function twinShot(t) {
  const time = t < 6 ? t * 0.9 : 5.4 + (t - 6) * 4.4;
  ["original", "rebuilt"].forEach((name, number) => {
    const place = get(name);
    place.update(time);
    place.aim(2, 0);
    look(camera, orbit(2.35, 0, 0, 8.6, Math.PI + 0.75 + Math.sin(t * 0.11) * 0.35, 0.78), vector(2.35, 0, -0.55), 40);
    draw(place, { x: number * 960, width: 960 });
  });
  layer.innerHTML = '<div class="split"></div>';
  return tag(96, "Original", time >= chain.original.seconds ? "gave up after 22.9 s" : "in simulation") + tag(1056, "Rebuild", time >= chain.rebuilt.seconds ? "gave up after 21.2 s" : "from its recording", ease(t / 0.6));
}

const CUTS = [["Leave out the box", false], ["Box there from the start", true], ["Start closer to the door", true], ["Box 25 cm shorter", true], ["Box another 12 cm shorter", true], ["Box 15 cm thinner", true]];
function cutShot(t) {
  const place = get("cut"), step = (number) => ease((t - 1 - number * 1.05) / 0.7);
  place.update(0);
  const { body, hits, fan, way, cross } = place.drives[0];
  const from = chain.rebuilt.frames[0].pose, to = chain.good[0].frames[0].pose, near = step(2);
  body.position.set(mix(from[0], to[0], near), mix(from[1], to[1], near), 0);
  hits.visible = fan.visible = way.visible = false;
  cross.visible = true;
  const [x0, y0, , long0, wide0] = chain.rebuilt.box, [x1, y1, , long1, wide1] = chain.good[0].box;
  const long = mix(mix(long0, long0 - 0.25, step(3)), long1, step(4)), side = (long0 - long) / (long0 - long1);
  place.box.visible = true;
  place.box.position.set(mix(x0, x1, step(5)), mix(y0, y1, side), 0);
  const gone = ease((t - 1) / 0.4) * (1 - ease((t - 1.65) / 0.35)); // without the box, the robot does not fail
  place.box.scale.set(long, mix(wide0, wide1, step(5)), Math.max(0.45 * (1 - gone), 0.001));
  look(camera, orbit(2.5, -1.3, 0, 7.6, Math.PI + 0.4 + t * 0.02, 0.9), vector(2.5, -1.3, -0.9), 40);
  place.aim(2, 0);
  draw(place);
  layer.innerHTML = t <= 1 ? "" : `<ul class="cuts">${CUTS.map(([text, kept], number) => step(number) === 0 ? "" : `<li style="opacity:${step(number)}">${text}<span class="${kept ? "" : "bad"}">${kept ? "kept" : "refused"}</span></li>`).join("")}</ul>`;
  return tag(96, "Simulation", "six cuts tried, five kept");
}

function gateShot(t) {
  const time = Math.max(t - 1, 0) * 2.9;
  ["good", "faulty"].forEach((name, number) => {
    const place = get(name);
    place.update(time);
    place.aim(2, 0);
    look(camera, orbit(3.2, 0, 0, 8.6, Math.PI + 0.7 + t * 0.012, 0.9), vector(3.2, 0, -0.6), 40);
    draw(place, { x: number * 960, width: 960 });
  });
  const first = ease((time - 14.6) / 1.2), second = ease((time - 23.2) / 1.2);
  layer.innerHTML = `<div class="split"></div>
    <div class="verdict" style="left:96px;bottom:88px;opacity:${first}">3 of 3 reach the goal<small>Release passes</small></div>
    <div class="verdict" style="left:1056px;bottom:88px;opacity:${second}"><span class="bad">0 of 3 reach the goal</span><small>Release blocked</small></div>`;
  return tag(96, "Good release", "correct robot size") + tag(1056, "Faulty release", "wrong robot size");
}

const RUNS = [["Run 1", 7, "7 of 10, limit missed"], ["Run 2", 9, "9 of 10, passed"]];
function proofShot(t) {
  blank();
  layer.innerHTML = `<div class="proof"><h1 style="margin-bottom:20px">The first proof failed. We show it</h1><p style="font-size:32px;line-height:44px;color:#bdbab0;margin-bottom:52px">Door closed, ten drives per run. A rebuild counts if it ends in the same way. Limit: at least 8</p>
    ${RUNS.map(([name, good, text], row) => `<div class="run" style="opacity:${ease((t - 0.4 - row * 1.3) / 0.5)}"><h2>${name}</h2><ol>${Array.from({ length: 10 }, (_, i) => `<li class="${t > 0.7 + row * 1.3 + i * 0.07 ? (i < good ? "on" : "off") : ""}"></li>`).join("")}</ol><p class="${row ? "" : "bad"}">${text}</p></div>`).join("")}
    <p style="opacity:${ease((t - 3.4) / 0.6)};font-size:32px;line-height:44px;color:#bdbab0;margin-top:44px;border-top:1px solid rgb(241 239 232 / 0.16);padding-top:44px">Between the runs, one fault was repaired and the box got new places. The limits stayed</p></div>`;
  return "";
}

function endShot(t) {
  blank();
  const place = get("good");
  place.update(4 + t * 1.4);
  look(camera, orbit(3, 0, 0, 9.4, Math.PI + 0.9 + t * 0.05, 0.75), vector(3, 0, 0), 40);
  draw(place, { x: 760, width: 1160 });
  layer.innerHTML = `<div class="veil"></div><div class="end" style="opacity:${ease(t / 0.7)}"><svg viewBox="0 0 16 16"><path d="M3 3l10 10M13 3L3 13" stroke="#ff4b2b" stroke-width="2.5"/></svg><strong>Reprise</strong>
    <p>A robot fails once. The recording tests every later release</p><a>github.com/Kunj157/reprise</a></div>`;
  element("credit").innerHTML = "The tests ran in simulation. No robot has used Reprise yet<br>Footage: Semantic2D dataset by Xie, Pan, Zhang, Pan and Dames, CC BY 4.0";
  return "";
}

function blank() {
  renderer.setClearColor(0x131412);
  renderer.setViewport(0, 0, 1920, 1080);
  renderer.setScissor(0, 0, 1920, 1080);
  renderer.clear();
}

export async function render(time) {
  const shot = SHOTS.findLast((item) => item.from <= time), t = time - shot.from, long = shot.to - shot.from;
  still.style.display = "none";
  layer.innerHTML = "";
  element("credit").textContent = shot.credit ?? "";
  tags.innerHTML = await shot.draw(t);
  const now = shot.words.find(([from, to]) => t >= from && t < to), show = now ? Math.min(ease((t - now[0]) / 0.45), ease((now[1] - t) / 0.3)) : 0;
  element("title").textContent = now?.[2] ?? "";
  element("line").textContent = now?.[3] ?? "";
  element("words").style.opacity = show;
  element("words").style.transform = `translateY(${(1 - (now ? ease((t - now[0]) / 0.45) : 0)) * 12}px)`;
  element("shade").style.opacity = shot.words.length ? 1 : 0;
  // Short fades to black join the big parts; the other cuts are hard.
  const joins = { 0: [1, 0], 17: [0.25, 0], 24: [0.35, 0], 70: [0.3, 0], 77: [0.3, 0] };
  let light = joins[shot.from] ? ease(t / joins[shot.from][0]) : 1;
  if (joins[shot.to] || shot.to === LENGTH) light = Math.min(light, ease((long - t) / 0.35));
  document.body.style.filter = light < 1 ? `brightness(${light})` : "";
}

await document.fonts.ready;
await Promise.all(["400 20px Plex", "500 20px Plex", "20px PlexMono"].map((font) => document.fonts.load(font)));
window.render = render;
window.ready = true;
