// Draw the film: node film/render.mjs OUTPUT.mp4 FRAMES_FOLDER [FROM TO]   or   --stills FOLDER FRAMES_FOLDER T T T ...
// FRAMES_FOLDER holds the camera pictures that site/real.py writes. It needs playwright-core and ffmpeg.
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile, writeFile } from "node:fs/promises";
import { extname, join, resolve } from "node:path";
import { chromium } from "playwright-core";

const FPS = 30, TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".jpg": "image/jpeg", ".woff2": "font/woff2" };
const stills = process.argv[2] === "--stills", [output, pictures, ...rest] = process.argv.slice(stills ? 3 : 2);
const root = resolve(import.meta.dirname, "..");
const server = createServer(async (request, answer) => {
  const path = new URL(request.url, "http://x").pathname;
  try {
    const file = path.startsWith("/frames/") ? join(resolve(pictures), path.slice(8)) : join(root, path);
    const body = await readFile(file);
    answer.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" }).end(body);
  } catch { answer.writeHead(404).end(); }
}).listen(0, "127.0.0.1");
await new Promise((done) => server.once("listening", done));

const browser = await chromium.launch({ executablePath: process.env.CHROME, args: (process.env.CHROME_ARGS ?? "--enable-unsafe-swiftshader").split(" ") });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
page.on("console", (message) => message.type() === "error" && console.error(message.text()));
page.on("pageerror", (error) => { console.error(error); process.exitCode = 1; });
await page.goto(`http://127.0.0.1:${server.address().port}/film/index.html?frames=/frames`);
await page.waitForFunction("window.ready", null, { timeout: 60000 });
const shoot = async (time) => { await page.evaluate((t) => window.render(t), time); return page.screenshot({ type: "jpeg", quality: 95 }); };

const begin = Date.now();
if (stills) for (const time of rest) await writeFile(join(output, `${time.padStart(5, "0")}.jpg`), await shoot(Number(time)));
else {
  const [from, to] = [Number(rest[0] ?? 0), Number(rest[1] ?? 84)];
  const video = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", FPS, "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", output], { stdio: ["pipe", "inherit", "inherit"] });
  for (let frame = Math.round(from * FPS); frame < Math.round(to * FPS); frame++)
    if (!video.stdin.write(await shoot(frame / FPS))) await new Promise((done) => video.stdin.once("drain", done));
  video.stdin.end();
  await new Promise((done) => video.once("close", done));
}
console.log(`${(Date.now() - begin) / 1000} s`);
await browser.close();
server.close();
