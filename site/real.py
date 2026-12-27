"""Make the real drive of the page from one recording of the Semantic2D dataset (CC BY 4.0).

The recording is rosbags/2024-04-11-14-37-14.zip of https://zenodo.org/records/18350696.
Run: uv run --with rosbags --with opencv-python-headless python site/real.py BAG [FRAMES_FOLDER]

The walls and the boxes come from the unchanged code of Reprise. No person is in the pictures that are used.
"""

import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from rosbags.highlevel import AnyReader

from reprise.geometry import Pose, yaw_of
from reprise.rebuild import OCCUPIED, obstacles, walls
from reprise.recording import Grid, Recording, Scan

SITE = Path(__file__).parent
DOOR = (243.2, 262.6)  # seconds of the recording: through the double door
CHAIR = (221.0, 241.0)  # the part in which Reprise looks for boxes
CHAIR_PICTURE = 236.4
EVERY = 4  # keep each fourth scan: 10 per second
FPS = 15
SCANNER = Pose(-0.12, 0.0)  # from /tf_static
SCANNER_HEIGHT = 0.284
CAMERA = (0.224, 0.06, 0.244)  # from /tf_static
CAMERA_TILT = 0.205  # radians upwards, measured in the pictures; /tf_static does not hold it
FOCUS, MIDDLE = 268.65, (315.285, 177.22)  # pixels, from camera_info


def pose_of(transform: Any) -> Pose:
    turn = transform.rotation
    return Pose(transform.translation.x, transform.translation.y, yaw_of(turn.x, turn.y, turn.z, turn.w))


def seconds(stamp: Any) -> float:
    return float(stamp.sec + stamp.nanosec / 1e9)


def load(bag: Path) -> tuple[Recording, list[tuple[float, bytes]]]:
    recording, pictures, number = Recording(scanner_on_robot=SCANNER), [], 0
    with AnyReader([bag]) as reader:
        zero = reader.start_time / 1e9
        camera = "/zed_node/rgb_raw/image_raw_color/compressed"
        wanted = [c for c in reader.connections if c.topic in ("/tf", "/scan", "/map", camera)]
        stop = reader.start_time + int((DOOR[1] + 2) * 1e9)
        for connection, time, raw in reader.messages(wanted, stop=stop):
            message = reader.deserialize(raw, connection.msgtype)
            if connection.topic == "/map":
                recording.grid = coarse(message)
            elif connection.topic == "/scan":
                number += 1
                if number % EVERY == 0:
                    ranges = np.asarray(message.ranges, dtype=np.float64)
                    first, step = message.angle_min, message.angle_increment
                    recording.scans.append(
                        Scan(seconds(message.header.stamp) - zero, ranges, first, step, message.range_max)
                    )
            elif connection.topic == "/tf":
                for item in message.transforms:
                    frames = item.header.frame_id, item.child_frame_id
                    if frames == ("map", "odom"):
                        recording.odom_in_map.add(time / 1e9 - zero, pose_of(item.transform))
                    elif frames == ("odom", "base_link"):
                        recording.robot_in_odom.add(
                            seconds(item.header.stamp) - zero, pose_of(item.transform)
                        )
            else:
                taken = seconds(message.header.stamp) - zero
                if CHAIR[0] < taken < DOOR[1] + 1:
                    pictures.append((taken, bytes(message.data)))
    return recording, pictures


def coarse(message: Any) -> Grid:
    """Return the map with cells of 5 cm, the usual size in Nav2. The recording has cells of 2.5 cm."""
    info = message.info
    cells = np.asarray(message.data, dtype=np.int8).reshape(info.height, info.width)
    four = np.stack([cells[i::2, j::2] for i in (0, 1) for j in (0, 1)])
    known = np.where((four == 0).any(axis=0), 0, -1)
    cells = np.where((four >= OCCUPIED).any(axis=0), 100, known).astype(np.int8)
    return Grid(cells, info.resolution * 2, info.origin.position.x, info.origin.position.y)


def part(recording: Recording, start: float, end: float) -> Recording:
    """Return the scans of one part, and the map up to 9 m around the way."""
    assert recording.grid is not None
    scans = [scan for scan in recording.scans if start <= scan.time <= end]
    way = [place(recording, scan.time) for scan in scans]
    grid = recording.grid
    low = [min(p.x for p in way) - 9 - grid.x, min(p.y for p in way) - 9 - grid.y]
    high = [max(p.x for p in way) + 9 - grid.x, max(p.y for p in way) + 9 - grid.y]
    (c0, r0), (c1, r1) = (
        [max(int(value / grid.resolution), 0) for value in corner] for corner in (low, high)
    )
    cut = Grid(
        grid.cells[r0:r1, c0:c1],
        grid.resolution,
        grid.x + c0 * grid.resolution,
        grid.y + r0 * grid.resolution,
    )
    return Recording(
        grid=cut,
        scans=scans,
        odom_in_map=recording.odom_in_map,
        robot_in_odom=recording.robot_in_odom,
        scanner_on_robot=SCANNER,
    )


def place(recording: Recording, time: float) -> Pose:
    odom, robot = recording.odom_in_map.at(time), recording.robot_in_odom.between(time)
    assert odom is not None and robot is not None
    return odom.then(robot)


def points(recording: Recording, scan: Scan, step: int) -> np.ndarray:
    eye = place(recording, scan.time).then(SCANNER)
    seen = np.flatnonzero(np.isfinite(scan.ranges) & (scan.ranges < 12))[::step]
    angles = eye.yaw + scan.first_angle + seen * scan.angle_step
    return np.column_stack(
        (eye.x + scan.ranges[seen] * np.cos(angles), eye.y + scan.ranges[seen] * np.sin(angles))
    )


def in_picture(corners: np.ndarray, robot: Pose) -> list[list[float]]:
    """Return where points of the map (x, y, height) lie in the picture, from 0 to 1."""
    cos, sin = math.cos(robot.yaw), math.sin(robot.yaw)
    across = corners[:, :2] - (robot.x, robot.y)
    ahead = cos * across[:, 0] + sin * across[:, 1] - CAMERA[0]
    left = -sin * across[:, 0] + cos * across[:, 1] - CAMERA[1]
    up = corners[:, 2] - CAMERA[2]
    cos, sin = math.cos(CAMERA_TILT), math.sin(CAMERA_TILT)
    depth, up = cos * ahead + sin * up, cos * up - sin * ahead
    front = depth > 0.15
    x = MIDDLE[0] - FOCUS * left[front] / depth[front]
    y = MIDDLE[1] - FOCUS * up[front] / depth[front]
    return [
        [round(a / 640, 4), round(b / 360, 4)]
        for a, b in zip(x.tolist(), y.tolist(), strict=True)
        if -99 < a < 739
    ]


def picture_at(pictures: list[tuple[float, bytes]], time: float) -> tuple[float, bytes]:
    return max((item for item in pictures if item[0] <= time), key=lambda item: item[0])


def rounded(pose: Pose, middle: Pose) -> list[float]:
    return [round(pose.x - middle.x, 3), round(pose.y - middle.y, 3), round(pose.yaw, 4)]


def door(recording: Recording, pictures: list[tuple[float, bytes]], keep: Path | None) -> dict[str, Any]:
    drive = part(recording, *DOOR)
    assert drive.grid is not None
    middle = place(recording, (DOOR[0] + DOOR[1]) / 2)
    way = np.array([[p.x, p.y] for p in (place(recording, scan.time) for scan in drive.scans)])
    near = [box for box in walls(drive.grid) if np.hypot(*(way - (box.pose.x, box.pose.y)).T).min() < 7]
    frames = []
    for scan in drive.scans:
        hits = (points(recording, scan, 4) - (middle.x, middle.y)) * 100
        frames.append(
            {
                "t": round(scan.time - DOOR[0], 3),
                "pose": rounded(place(recording, scan.time), middle),
                "scan": np.round(hits).astype(int).ravel().tolist(),
            }
        )
    count = int((DOOR[1] - DOOR[0]) * FPS)
    command = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "image2pipe",
        "-framerate",
        str(FPS),
        "-c:v",
        "mjpeg",
    ]
    command += [
        "-i",
        "-",
        "-vf",
        "scale=1280:720:flags=lanczos,unsharp=5:5:0.5",
        "-c:v",
        "libx264",
        "-crf",
        "25",
    ]
    command += ["-preset", "slow", "-g", "15", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an"]
    video = subprocess.Popen([*command, str(SITE / "media" / "drive.mp4")], stdin=subprocess.PIPE)
    assert video.stdin is not None
    cameras = []
    for number in range(count):
        taken, data = picture_at(pictures, DOOR[0] + number / FPS)
        cameras.append(rounded(place(recording, taken), middle))
        jpeg = cv2.imencode(
            ".jpg", cv2.imdecode(np.frombuffer(data, np.uint8), 1), [cv2.IMWRITE_JPEG_QUALITY, 97]
        )[1]
        video.stdin.write(jpeg.tobytes())
        if keep:
            (keep / f"{number:04}.jpg").write_bytes(jpeg.tobytes())
    video.stdin.close()
    assert video.wait() == 0
    boxes = [[*rounded(b.pose, middle)[:2], round(b.length, 3), round(b.width, 3)] for b in near]
    return {"seconds": round(count / FPS, 2), "fps": FPS, "walls": boxes, "frames": frames, "camera": cameras}


def chair(recording: Recording, pictures: list[tuple[float, bytes]]) -> dict[str, Any]:
    search = part(recording, *CHAIR)
    assert search.grid is not None
    found = obstacles(search, search.grid)
    taken, data = picture_at(pictures, CHAIR_PICTURE)
    robot = place(recording, taken)
    scan = min(recording.scans, key=lambda item: abs(item.time - taken))
    hits = points(recording, scan, 1)
    laser = in_picture(np.column_stack((hits, np.full(len(hits), SCANNER_HEIGHT))), robot)
    near = min(found, key=lambda item: item.box.pose.distance(robot) if ahead(item.box.pose, robot) else 99)
    box, cos, sin = near.box, math.cos(near.box.pose.yaw), math.sin(near.box.pose.yaw)
    corners = [
        (box.pose.x + cos * a - sin * b, box.pose.y + sin * a + cos * b, height)
        for height in (0.0, 0.8)
        for a, b in ((i * box.length / 2, j * box.width / 2) for i, j in ((1, 1), (1, -1), (-1, -1), (-1, 1)))
    ]
    image = cv2.imdecode(np.frombuffer(data, np.uint8), 1)
    big = cv2.resize(image, (1280, 720), interpolation=cv2.INTER_LANCZOS4)
    cv2.imwrite(str(SITE / "media" / "chair.jpg"), big, [cv2.IMWRITE_JPEG_QUALITY, 84])
    return {
        "found": len(found),
        "size": [round(box.length, 2), round(box.width, 2)],
        "laser": laser,
        "box": in_picture(np.array(corners), robot),
    }


def ahead(pose: Pose, robot: Pose) -> bool:
    return math.cos(robot.yaw) * (pose.x - robot.x) + math.sin(robot.yaw) * (pose.y - robot.y) > 0


def main() -> None:
    recording, pictures = load(Path(sys.argv[1]))
    keep = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    data = {"door": door(recording, pictures, keep), "chair": chair(recording, pictures)}
    (SITE / "data" / "real.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print(
        {k: len(v) for k, v in data["door"].items() if hasattr(v, "__len__")},
        data["chair"]["found"],
        data["chair"]["size"],
        data["chair"]["box"],
    )


if __name__ == "__main__":
    main()
