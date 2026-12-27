import xml.etree.ElementTree as ElementTree
from pathlib import Path

import numpy as np

from reprise.drive import Box, Drive, Obstacle, write, write_map
from reprise.geometry import Pose
from reprise.recording import ROBOT_TOPICS, Grid

WALLS = [Box(Pose(1.0, 2.0), 3.0, 0.1), Box(Pose(0.0, 0.0), 0.1, 4.0)]
BOX = Box(Pose(2.0, 0.5, 0.3), 0.4, 0.6)


def test_the_world_has_each_wall(tmp_path: Path) -> None:
    write(Drive(WALLS, Pose(0, 0), Pose(1, 1)), tmp_path)
    world = ElementTree.parse(tmp_path / "world.sdf")
    sizes = [size.text for size in world.findall(".//model[@name='walls']//collision//size")]
    assert sizes == ["3.0000 0.1000 1.0", "0.1000 4.0000 1.0"]


def test_an_obstacle_waits_for_the_robot_or_is_there_from_the_start(tmp_path: Path) -> None:
    write(
        Drive(WALLS, Pose(0, 0), Pose(3, 1), [Obstacle(BOX, Pose(0.8, 0.1)), Obstacle(BOX, None)]), tmp_path
    )
    scenario = (tmp_path / "drive.osc").read_text()
    assert scenario.count("tf_close_to") == 1
    assert "x: 0.800m, y: 0.100m" in scenario
    assert "obstacle_1.spawn(" in scenario
    turned = ElementTree.parse(tmp_path / "obstacle_1.sdf").findtext(".//collision/pose")
    assert turned == "0.0000 0.0000 0.4 0 0 0.3000"


def test_the_scenario_records_exactly_the_topics_of_a_real_robot(tmp_path: Path) -> None:
    write(Drive(WALLS, Pose(0, 0), Pose(3, 1)), tmp_path)
    scenario = (tmp_path / "drive.osc").read_text()
    recorded = scenario.split("bag_record([")[1].split("]")[0]
    assert {topic.strip(" '") for topic in recorded.split(",")} == ROBOT_TOPICS


def test_the_map_file_starts_with_the_highest_row(tmp_path: Path) -> None:
    write_map(Grid(np.array([[100, 0], [-1, 0]], dtype=np.int8), 0.05, -1.0, -2.0), tmp_path)
    assert (tmp_path / "map.pgm").read_bytes().endswith(bytes([205, 254, 0, 254]))
    assert "origin: [-1.0000, -2.0000, 0]" in (tmp_path / "map.yaml").read_text()
