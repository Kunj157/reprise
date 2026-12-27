// The live view at the top, the picture of the chair and the parts of the film.
import { ease, look, makeCamera, makeRenderer, mix, orbit, THREE, World } from "./stage.js";

const element = (id) => document.getElementById(id);
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const real = await (await fetch("data/real.json")).json();

async function hero() {
  const canvas = element("hero"), video = Object.assign(document.createElement("video"), { src: "media/drive.mp4", muted: true, loop: true, playsInline: true });
  let ratio = Math.min(devicePixelRatio, 1.5);
  const renderer = makeRenderer(canvas, ratio), camera = makeCamera(38), { door } = real;
  await video.play();
  const footage = new THREE.VideoTexture(video);
  footage.colorSpace = THREE.SRGBColorSpace;
  const world = new World([door], { robot: "jackal", footage, cloud: true, fog: [7, 17], height: 0.75 });
  world.depth = 1.05;
  let angle = null, visible = true, last = 0, slow = 0, middle = null;
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    if (visible) video.play(); else video.pause();
  }).observe(canvas);

  const size = () => {
    const { clientWidth: width, clientHeight: height } = canvas, wide = width > 900;
    renderer.setPixelRatio(ratio);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    // The text stands on the left, so the robot moves to the right.
    if (wide) camera.setViewOffset(width, height, -width * 0.2, height * 0.02, width, height);
    else camera.setViewOffset(width, height, 0, height * 0.2, width, height);
    camera.updateProjectionMatrix();
  };
  addEventListener("resize", size);
  size();

  const draw = (stamp) => {
    requestAnimationFrame(draw);
    if (!visible) return;
    const passed = (stamp - last) / 1000;
    last = stamp;
    slow = passed > 0.045 && passed < 0.5 ? slow + 1 : Math.max(slow - 1, 0);
    if (slow > 40 && ratio > 0.7) { ratio *= 0.75; slow = 0; size(); }
    const time = Math.min(video.currentTime, door.seconds - 0.05);
    world.update(time);
    const [x, y, yaw] = world.drives[0].pose, follow = Math.min(passed * 1.6, 1);
    const ahead = new THREE.Vector3(x + 0.7 * Math.cos(yaw), y + 0.7 * Math.sin(yaw), 0.25);
    if (angle === null || middle.distanceTo(ahead) > 3) { angle = yaw; middle = ahead; }
    angle += Math.atan2(Math.sin(yaw - angle), Math.cos(yaw - angle)) * follow;
    middle = middle.clone().lerp(ahead, Math.min(passed * 4, 1));
    look(camera, orbit(middle.x, middle.y, 0.2, camera.aspect > 1 ? 5.4 : 7.5, angle + Math.PI - 0.42 + Math.sin(stamp / 9000) * 0.14, 0.62), middle);
    world.aim(x, y);
    renderer.render(world.scene, camera);
    canvas.classList.add("on");
  };
  requestAnimationFrame(draw);
}

function chair() {
  const canvas = element("chair"), pen = canvas.getContext("2d");
  const draw = (t) => {
    const width = (canvas.width = canvas.clientWidth * devicePixelRatio), height = (canvas.height = canvas.clientHeight * devicePixelRatio);
    const thick = Math.max(width / 640, 1.5), swept = ease(t / 1.2);
    pen.fillStyle = "#ff4b2b";
    for (const [x, y] of real.chair.laser) if (x < swept) { pen.beginPath(); pen.arc(x * width, y * height, thick * 1.1, 0, 7); pen.fill(); }
    const grow = ease((t - 1.1) / 0.7);
    if (!grow) return;
    const low = real.chair.box.slice(0, 4), high = real.chair.box.slice(4).map(([x, y], i) => [mix(low[i][0], x, grow), mix(low[i][1], y, grow)]);
    pen.strokeStyle = "#f1efe8";
    pen.lineWidth = thick * 1.3;
    const line = (points) => { pen.beginPath(); for (const [x, y] of points) pen.lineTo(x * width, y * height); pen.stroke(); };
    line([...low, low[0]]);
    line([...high, high[0]]);
    low.forEach((point, i) => line([point, high[i]]));
  };
  const run = () => {
    if (still) return draw(9);
    const begin = performance.now(), step = (now) => { const t = (now - begin) / 1000; draw(t); if (t < 2) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  };
  new IntersectionObserver(([entry], watcher) => { if (entry.isIntersecting) { watcher.disconnect(); run(); } }, { threshold: 0.5 }).observe(canvas);
  addEventListener("resize", () => draw(9));
}

const movie = element("movie"), parts = [...document.querySelectorAll("[data-at]")];
const jump = (at) => { movie.currentTime = at; movie.play(); };
document.querySelector(".chapters").addEventListener("click", (event) => event.target.dataset.at && jump(Number(event.target.dataset.at)));
element("watch").addEventListener("click", () => movie.play());
movie.addEventListener("timeupdate", () => {
  const now = parts.findLast((part) => Number(part.dataset.at) <= movie.currentTime + 0.05);
  for (const part of parts) part.setAttribute("aria-current", part === now);
});

chair();
if (!still) hero().catch((error) => console.warn("The picture stays, because the live view did not start:", error));
