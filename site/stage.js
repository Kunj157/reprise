// The 3D view of a drive. The page and the film use the same code and the same recordings.
import * as THREE from "./vendor/three.js";

export { THREE };
export const NIGHT = 0x131412, CLAY = 0xcfccc2, LASER = 0xff4b2b;
const SCANNER_Z = { jackal: 0.284, waffle: 0.18 };
const EYE = { x: 0.224, y: 0.06, z: 0.244, tilt: 0.205 }; // camera of the real robot
const PICTURE = { wide: 640 / 268.65, high: 360 / 268.65 }; // size of the picture at a distance of 1 m
export const EYE_FOV = (2 * Math.atan(PICTURE.high / 2) * 180) / Math.PI;

export const mix = (a, b, part) => a + (b - a) * part;
export const clamp = (value, low = 0, high = 1) => Math.min(Math.max(value, low), high);
export const ease = (part) => { const p = clamp(part); return p * p * (3 - 2 * p); };
const turn = (a, b, part) => a + Math.atan2(Math.sin(b - a), Math.cos(b - a)) * part;

export function poseAt(frames, time) {
  let index = frames.findLastIndex((frame) => frame.t <= time);
  if (index < 0) return { index: 0, pose: frames[0].pose };
  const now = frames[index], next = frames[index + 1];
  if (!next) return { index, pose: now.pose };
  const part = (time - now.t) / (next.t - now.t), [a, b] = [now.pose, next.pose];
  return { index, pose: [mix(a[0], b[0], part), mix(a[1], b[1], part), turn(a[2], b[2], part)] };
}

export function makeRenderer(canvas, ratio) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(ratio);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.toneMapping = THREE.NeutralToneMapping;
  return renderer;
}

const matte = (color, more) => new THREE.MeshStandardMaterial({ color, roughness: 0.9, metalness: 0, ...more });
const glow = (color, more) => new THREE.MeshBasicMaterial({ color, toneMapped: false, ...more });

function part(group, geometry, material, x, y, z) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.position.set(x, y, z);
  mesh.castShadow = true;
  group.add(mesh);
  return mesh;
}

const tube = (radius, height) => new THREE.CylinderGeometry(radius, radius, height, 40).rotateX(Math.PI / 2);
const wheel = (radius, width) => new THREE.CylinderGeometry(radius, radius, width, 32);

function jackal() {
  const robot = new THREE.Group(), dark = matte(0x2a2b28, { roughness: 0.6 }), yellow = matte(0xe0a81c, { roughness: 0.5 });
  part(robot, new THREE.BoxGeometry(0.42, 0.3, 0.13), dark, 0, 0, 0.125);
  part(robot, new THREE.BoxGeometry(0.4, 0.31, 0.03), yellow, 0, 0, 0.185);
  for (const x of [-0.131, 0.131]) for (const y of [-0.188, 0.188]) part(robot, wheel(0.098, 0.05), matte(0x161715), x, y, 0.098);
  part(robot, tube(0.035, 0.07), dark, -0.12, 0, 0.255);
  part(robot, tube(0.031, 0.02), glow(LASER), -0.12, 0, 0.284);
  part(robot, new THREE.BoxGeometry(0.03, 0.175, 0.03), dark, 0.21, 0, 0.245);
  return robot;
}

function waffle(color) {
  const robot = new THREE.Group(), dark = matte(0x2a2b28, { roughness: 0.6 }), plate = matte(color, { roughness: 0.5 });
  for (const z of [0.035, 0.08, 0.125]) part(robot, tube(0.15, 0.012), plate, 0, 0, z);
  part(robot, tube(0.12, 0.08), dark, 0, 0, 0.08);
  for (const y of [-0.15, 0.15]) part(robot, wheel(0.035, 0.022), matte(0x161715), 0, y, 0.035);
  part(robot, tube(0.04, 0.035), dark, -0.03, 0, 0.15);
  part(robot, tube(0.036, 0.016), glow(LASER), -0.03, 0, 0.176);
  part(robot, new THREE.BoxGeometry(0.07, 0.03, 0.014), glow(LASER), 0.11, 0, 0.134);
  return robot;
}

const flat = (inner, outer, color, opacity) => new THREE.Mesh(new THREE.RingGeometry(inner, outer, 72), glow(color, { transparent: opacity < 1, opacity, depthWrite: false }));

// One place with one or more drives in it. `drives` are recordings with walls, frames, box, goal and failure.
export class World {
  constructor(drives, { robot = "waffle", color = 0xe9e6dc, ring = 0, cloud = false, footage = null, fog = null, height = 0.55, ghosts = false } = {}) {
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(NIGHT);
    if (fog) this.scene.fog = new THREE.Fog(NIGHT, ...fog);
    this.sun = new THREE.DirectionalLight(0xfff0dc, 3);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    this.sun.shadow.radius = 5;
    this.sun.shadow.normalBias = 0.02;
    Object.assign(this.sun.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 1, far: 24 });
    this.scene.add(this.sun, this.sun.target, new THREE.HemisphereLight(0xe6eaee, 0x77726a, 2));

    const floor = new THREE.Mesh(new THREE.PlaneGeometry(120, 120), matte(0x3d3e3a));
    floor.receiveShadow = true;
    this.scene.add(floor);
    this.walls = this.makeWalls(drives[0].walls);
    this.scene.add(this.walls);
    this.setHeight(height);

    this.drives = drives.map((data, number) => this.makeDrive(data, { robot, color, ring, cloud, ghost: ghosts && number > 0 }));
    const { goal, box } = drives[0];
    if (goal) {
      const mark = new THREE.Group();
      mark.add(flat(0.13, 0.16, 0xf1efe8, 1), flat(0, 0.05, 0xf1efe8, 1));
      mark.position.set(goal[0], goal[1], 0.012);
      this.scene.add(mark);
    }
    if (box) this.scene.add((this.box = this.makeBox(box)));
    if (footage) this.scene.add((this.screen = this.makeScreen(footage)));
    this.aim(0, 0);
  }

  aim(x, y) {
    this.sun.position.set(x - 4, y + 5, 9);
    this.sun.target.position.set(x, y, 0);
  }

  makeWalls(walls) {
    const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1).translate(0, 0, 0.5), matte(CLAY), walls.length);
    const place = new THREE.Object3D();
    walls.forEach((wall, number) => {
      const [x, y, yaw, along, across] = wall.length === 5 ? wall : [wall[0], wall[1], 0, wall[2], wall[3]];
      place.position.set(x, y, 0);
      place.rotation.z = yaw;
      place.scale.set(along, across, 1);
      place.updateMatrix();
      mesh.setMatrixAt(number, place.matrix);
    });
    mesh.castShadow = true;
    mesh.frustumCulled = false;
    return mesh;
  }

  setHeight(height) { this.walls.scale.z = Math.max(height, 0.001); }

  makeBox([x, y, yaw, along, across]) {
    const group = new THREE.Group(), shape = new THREE.BoxGeometry(1, 1, 1).translate(0, 0, 0.5);
    const body = new THREE.Mesh(shape, matte(LASER, { transparent: true, opacity: 0.92, emissive: LASER, emissiveIntensity: 0.18 }));
    body.castShadow = true;
    group.add(body, new THREE.LineSegments(new THREE.EdgesGeometry(shape), new THREE.LineBasicMaterial({ color: 0xffb8a6, toneMapped: false })));
    group.position.set(x, y, 0);
    group.rotation.z = yaw;
    group.scale.set(along, across, 0.45);
    return group;
  }

  makeScreen(texture) {
    const group = new THREE.Group();
    this.picture = new THREE.Mesh(new THREE.PlaneGeometry(PICTURE.wide, PICTURE.high), glow(0xffffff, { map: texture, transparent: true, depthTest: false, depthWrite: false }));
    this.picture.renderOrder = 1;
    const [w, h] = [PICTURE.wide / 2, PICTURE.high / 2], corners = [[-w, h, 0], [w, h, 0], [w, -h, 0], [-w, -h, 0]], eye = [0, 0, 1];
    const lines = corners.flatMap((corner, number) => [...corner, ...corners[(number + 1) % 4], ...eye, ...corner]);
    this.frame = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(lines, 3)),
      new THREE.LineBasicMaterial({ color: 0xf1efe8, transparent: true, opacity: 0.55, depthTest: false, toneMapped: false }));
    this.frame.renderOrder = 2;
    group.add(this.picture, this.frame);
    return group;
  }

  makeDrive(data, { robot, color, ring, cloud, ghost }) {
    const body = robot === "jackal" ? jackal() : waffle(color), z = SCANNER_Z[robot];
    body.traverse((item) => { item.renderOrder = 3; });
    this.scene.add(body);
    if (ring) {
      const zone = flat(ring - 0.012, ring, 0xf1efe8, 1), area = flat(0, ring, 0xf1efe8, 0.12);
      zone.position.z = area.position.z = 0.01;
      body.add(zone, area);
    }
    const most = Math.max(...data.frames.map((frame) => frame.scan.length / 2));
    const hits = new THREE.InstancedMesh(new THREE.SphereGeometry(robot === "jackal" ? 0.018 : 0.02, 8, 6), glow(LASER, { depthTest: false, transparent: true }), most);
    hits.frustumCulled = false;
    hits.renderOrder = 4;
    const fan = new THREE.Mesh(new THREE.BufferGeometry(), glow(LASER, { transparent: true, opacity: 0.05, side: THREE.DoubleSide, depthWrite: false }));
    fan.geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(most * 9), 3));
    fan.frustumCulled = false;
    fan.renderOrder = 3;
    const way = new THREE.Mesh(new THREE.BufferGeometry(), glow(0xf1efe8, { transparent: true, opacity: ghost ? 0.35 : 0.75, side: THREE.DoubleSide, depthWrite: false }));
    way.geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(data.frames.length * 18), 3));
    way.frustumCulled = false;
    this.scene.add(way);
    if (!ghost) this.scene.add(hits, fan);
    const drive = { data, body, hits, fan, way, z, shown: -1 };
    if (cloud) {
      const all = data.frames.flatMap((frame) => frame.scan), place = new Float32Array((all.length / 2) * 3);
      for (let i = 0; i < all.length; i += 2) place.set([all[i] / 100, all[i + 1] / 100, z], (i / 2) * 3);
      drive.ends = []; data.frames.reduce((sum, frame) => (drive.ends.push(sum + frame.scan.length / 2), sum + frame.scan.length / 2), 0);
      drive.cloud = new THREE.Points(new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(place, 3)),
        new THREE.PointsMaterial({ color: LASER, size: 0.012, transparent: true, opacity: 0.5, depthWrite: false, toneMapped: false }));
      drive.cloud.frustumCulled = false;
      this.scene.add(drive.cloud);
    }
    if (data.failure) {
      drive.cross = new THREE.Group();
      for (const angle of [Math.PI / 4, -Math.PI / 4]) {
        const bar = new THREE.Mesh(new THREE.PlaneGeometry(0.42, 0.07), glow(LASER, { depthWrite: false }));
        bar.rotation.z = angle;
        drive.cross.add(bar);
      }
      drive.cross.position.set(...data.failure.place, 0.016);
      this.scene.add(drive.cross);
    }
    return drive;
  }

  // Show the world at one time of the recordings. `video` is the time of the camera picture.
  update(time) {
    for (const drive of this.drives) {
      const { data } = drive, { index, pose } = poseAt(data.frames, Math.min(time, data.seconds));
      drive.pose = pose;
      drive.body.position.set(pose[0], pose[1], 0);
      drive.body.rotation.z = pose[2];
      if (drive.cross) drive.cross.visible = time >= data.failure.t;
      this.drawWay(drive, index, pose);
      if (index !== drive.shown) this.drawScan(drive, index);
    }
    const { data } = this.drives[0];
    if (this.box && data.box_seen !== undefined) this.box.visible = data.box_seen === null || time >= data.box_seen;
    if (this.screen) {
      const place = data.camera[clamp(Math.floor(time * data.fps), 0, data.camera.length - 1)];
      this.lens = lens(place);
      this.setScreen(this.depth ?? 0.8);
    }
  }

  setScreen(depth) {
    this.depth = depth;
    const { eye, target } = this.lens;
    const ahead = target.clone().sub(eye).normalize();
    this.screen.position.copy(eye).addScaledVector(ahead, depth);
    this.screen.up.set(0, 0, 1);
    this.screen.lookAt(eye);
    this.screen.scale.setScalar(depth);
  }

  drawWay(drive, index, pose) {
    const { data, way } = drive, place = way.geometry.attributes.position, half = 0.018;
    let count = 0;
    for (let i = 0; i <= index; i++) {
      const a = data.frames[i].pose, b = i === index ? pose : data.frames[i + 1].pose;
      const dx = b[0] - a[0], dy = b[1] - a[1], far = Math.hypot(dx, dy);
      if (far < 0.002) continue;
      const nx = (-dy / far) * half, ny = (dx / far) * half;
      const quad = [a[0] + nx, a[1] + ny, a[0] - nx, a[1] - ny, b[0] - nx, b[1] - ny, a[0] + nx, a[1] + ny, b[0] - nx, b[1] - ny, b[0] + nx, b[1] + ny];
      for (let k = 0; k < 6; k++) place.setXYZ(count++, quad[k * 2], quad[k * 2 + 1], 0.014);
    }
    way.geometry.setDrawRange(0, count);
    place.needsUpdate = true;
  }

  drawScan(drive, index) {
    drive.shown = index;
    const { scan, pose } = drive.data.frames[index], { hits, fan, z } = drive, step = new THREE.Matrix4(), fans = fan.geometry.attributes.position;
    const back = z === SCANNER_Z.jackal ? -0.12 : -0.03, x0 = pose[0] + back * Math.cos(pose[2]), y0 = pose[1] + back * Math.sin(pose[2]);
    let corner = 0;
    for (let i = 0; i < scan.length; i += 2) {
      const x = scan[i] / 100, y = scan[i + 1] / 100;
      hits.setMatrixAt(i / 2, step.makeTranslation(x, y, z));
      if (i + 3 < scan.length) {
        const nx = scan[i + 2] / 100, ny = scan[i + 3] / 100;
        if (Math.hypot(nx - x, ny - y) < 0.5) for (const [a, b] of [[x0, y0], [x, y], [nx, ny]]) fans.setXYZ(corner++, a, b, z);
      }
    }
    hits.count = scan.length / 2;
    hits.instanceMatrix.needsUpdate = fans.needsUpdate = true;
    fan.geometry.setDrawRange(0, corner);
    if (drive.cloud) drive.cloud.geometry.setDrawRange(0, drive.ends[index]);
  }
}

// Where the camera of the real robot is, and which way it looks.
export function lens([x, y, yaw]) {
  const cos = Math.cos(yaw), sin = Math.sin(yaw);
  const eye = new THREE.Vector3(x + cos * EYE.x - sin * EYE.y, y + sin * EYE.x + cos * EYE.y, EYE.z);
  const ahead = new THREE.Vector3(cos * Math.cos(EYE.tilt), sin * Math.cos(EYE.tilt), Math.sin(EYE.tilt));
  return { eye, target: eye.clone().add(ahead) };
}

export function makeCamera(fov = 38) {
  const camera = new THREE.PerspectiveCamera(fov, 16 / 9, 0.05, 80);
  camera.up.set(0, 0, 1);
  return camera;
}

export function look(camera, eye, target, fov = camera.fov) {
  camera.position.copy(eye);
  camera.lookAt(target);
  camera.fov = fov;
}

// A camera on a circle around a point.
export function orbit(x, y, z, far, angle, up) {
  const flatFar = far * Math.cos(up);
  return new THREE.Vector3(x + flatFar * Math.cos(angle), y + flatFar * Math.sin(angle), z + far * Math.sin(up));
}
