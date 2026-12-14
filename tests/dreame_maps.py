"""Fake Dreame Vacuum maps, shaped like Tasshack/dreame-vacuum's decoded MapData (dreame/types.py, dreame/map.py)."""

from __future__ import annotations

from enum import Enum, StrEnum
from types import SimpleNamespace

# MapPixelType of dreame-vacuum, and its room walls (100 + segment id)
OUTSIDE = 0
WALL = 255
FLOOR = 254
NEW_SEGMENT = 253


class PathType(StrEnum):
    """dreame-vacuum's PathType."""

    LINE = "L"
    SWEEP = "S"
    SWEEP_AND_MOP = "W"
    MOP = "M"


class ObstacleType(Enum):
    """A few of dreame-vacuum's ObstacleType values."""

    SOCK = 130
    BLOCKED_ROOM = 255


class PixelType:
    """What is read of the numpy array `MapData.pixel_type`: indexed [x, y] (y up), uint8, C order."""

    def __init__(self, columns: list[list[int]]) -> None:
        self.columns = columns  # columns[x][y]
        self.shape = (len(columns), len(columns[0]))

    def tobytes(self) -> bytes:
        return bytes(value for column in self.columns for value in column)


def pixels(rows: list[list[int]]) -> PixelType:
    """The pixel_type of rows given top-down, as on screen (dreame-vacuum stores y up)."""
    height, width = len(rows), len(rows[0])
    return PixelType([[rows[height - 1 - y][x] for y in range(height)] for x in range(width)])


def apartment() -> list[list[int]]:
    """Two rooms side by side (segments 1 and 2) with their walls, a door between them, floor outside a room."""
    width, height = 22, 12
    rows = [[OUTSIDE] * width for _ in range(height)]
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            rows[y][x] = 1 if x < 11 else 2
    for x in range(width):
        rows[0][x] = rows[height - 1][x] = WALL
    for y in range(height):
        rows[y][0] = WALL
        rows[y][width - 1] = 100 + 2  # a wall pixel of room 2 (version 1 maps)
        if not 4 <= y <= 6:
            rows[y][11] = WALL
    rows[2][2] = FLOOR  # a speck of floor in room 1: filled like a Roborock map's
    return rows


def point(x: float, y: float, a: float | None = None) -> SimpleNamespace:
    return SimpleNamespace(x=x, y=y, a=a)


def path(x: float, y: float, kind: PathType) -> SimpleNamespace:
    return SimpleNamespace(x=x, y=y, a=None, path_type=kind)


def segment(name: str, kind: int = 0, icon: str = "mdi:home-outline") -> SimpleNamespace:
    """A Segment: `name` is its custom name, else its type's name, else « Room N »; `icon` that of its type."""
    return SimpleNamespace(name=name, type=kind, icon=icon)


def map_data(map_index: int | None = 1, **changes) -> SimpleNamespace:
    """A decoded MapData: 50 mm a pixel, the map's bottom-left corner at (-500, -300) mm."""
    data = SimpleNamespace(
        map_index=map_index,
        map_name="Ground floor",
        custom_name="Ground floor",
        saved_map=False,
        empty_map=False,
        pixel_type=pixels(apartment()),
        dimensions=SimpleNamespace(left=-500, top=-300, width=22, height=12, grid_size=50),
        segments={1: segment("Living Room", 1, "mdi:sofa"), 2: segment("Room 2")},
        robot_position=point(100, 200, 90),
        charger_position=point(-300, -100, 0),
        rotation=0,
        docked=False,
        combined_pixel_type=None,
        combined_dimensions=None,
        optimized_charger_position=None,
        robot_segment=1,
        path=[
            path(0, 0, PathType.SWEEP),
            path(100, 0, PathType.LINE),
            path(100, 200, PathType.LINE),
            path(200, 200, PathType.SWEEP_AND_MOP),
            path(300, 200, PathType.LINE),
        ],
        no_go_areas=[SimpleNamespace(x0=0, y0=0, x1=100, y1=0, x2=100, y2=100, x3=0, y3=100, angle=None)],
        no_mopping_areas=None,
        virtual_walls=[SimpleNamespace(x0=0, y0=0, x1=0, y1=200)],
        # As decoded: Dreame Vacuum gives every obstacle the segment id of the room it lies in
        # (DreameVacuumMapDecoder.set_obstacle_segment), a blocked room its room's centre
        obstacles={
            1: SimpleNamespace(x=50, y=50, type=ObstacleType.SOCK, segment_id=1),
            2: SimpleNamespace(x=300, y=0, type=ObstacleType.BLOCKED_ROOM, segment_id=2),
        },
    )
    for name, value in changes.items():
        setattr(data, name, value)
    return data


class FakeDreameCoordinator:
    """What Vacuum Map reads from a Dreame Vacuum coordinator: `device.status` and `device.get_map`."""

    def __init__(self) -> None:
        self.listeners: list = []
        current = map_data()
        saved = map_data(1, saved_map=True, robot_position=None, path=None)
        upstairs = map_data(2, saved_map=True, robot_position=None, path=None, map_name="First floor")
        self.saved = {101: saved, 102: upstairs}
        self.device = SimpleNamespace(
            status=SimpleNamespace(current_map=current, map_data_list=self.saved, located=True),
            get_map=lambda index: next((m for m in self.saved.values() if m.map_index == index), None),
        )

    @property
    def current(self) -> SimpleNamespace:
        return self.device.status.current_map

    def async_add_listener(self, listener):
        self.listeners.append(listener)
        return lambda: self.listeners.remove(listener)

    def notify(self) -> None:
        for listener in list(self.listeners):
            listener()
