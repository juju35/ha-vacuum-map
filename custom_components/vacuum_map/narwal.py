"""Maps of the Narwal custom integration (sjmotew/NarwalIntegration, domain `narwal`).

Narwal already receives and decodes the map of the robot over the local network; this module only reads the state of its
coordinator: no extra traffic. Duck typed (no import of the integration), from `entry.runtime_data.client.state`:
- `map_data` (`MapData`): `compressed_map` (zlib of a protobuf field of packed varints, one a pixel: room id × 256 +
  pixel type; 0x20 and 0x28 floor and obstacle of no room; 0x10 in the type a wall), `width`, `height`, `resolution`
  (mm a pixel, 60), `origin_x`, `origin_y`, `dock_x`, `dock_y` (pixels of the map), `rooms`, `obstacles` (furniture);
- `map_display_data` (`MapDisplayData`): the robot (`robot_x`, `robot_y`, `robot_heading` in degrees) and the path of
  the current clean (`trajectory_points()`, `trajectory_breaks`), in pixels of the map plus its origin.
The type 0x10 marks the border of a room, which may run across its doorways: the doors the map lists (field 11 of
`map_data.raw`: two ends each) are opened in it, when they fall on such borders (see `door_ends`).
Row 0 is the bottom one, a position is that of the centre of its pixel. The coordinator calls its listeners at each
message of the robot (about every 1.5 s while it cleans).
"""

from __future__ import annotations

import math
import struct
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event

from .geometry import FLOOR, OUTSIDE, WALL
from .pixel_map import (
    MAX_BYTES,
    BuiltMap,
    MapStore,
    built_map,
    fits,
    image_line,
    image_point,
    live_part,
    number_rooms,
    payload,
    pixel_grid,
)

NARWAL = "narwal"
# The rotation of its map camera (option of its entry): degrees, clockwise
MAP_ROTATION = "map_rotation"
# Not the floor of no room (0x20), which has no wall bit nor room either
NO_ROOM_OBSTACLE = 0x28
WALL_TYPE = 0x10
MAX_DOORS = 200
# How far from the line of a door its opening goes, in pixels
DOOR_REACH = 2
MAX_DOOR_MM = 4000
Point = tuple[float, float]


@dataclass(frozen=True)
class NarwalPixels:
    """What the rooms and walls are drawn from. Compared as a whole: two equal ones give the same map."""

    data: bytes
    width: int
    height: int
    resolution: float
    names: tuple[tuple[int, str], ...]
    origin: Point = (0.0, 0.0)
    # The two ends of each door, as the robot sends them
    doors: tuple[tuple[Point, Point], ...] = ()


def _coordinate(value: Any) -> float | None:
    """A coordinate of a decoded protobuf message: a float, the bits of one, or an integer (signed)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, int):
        if value >= 1 << 63:
            value -= 1 << 64
        elif 1_000_000 < value < 1 << 32:
            value = struct.unpack("<f", struct.pack("<I", value))[0]
    return float(value) if math.isfinite(value) else None


def _nested_points(value: Any) -> list[Point]:
    """The points (fields 1 and 2) inside a decoded message."""
    if isinstance(value, list):
        return [point for item in value for point in _nested_points(item)]
    if not isinstance(value, dict):
        return []
    x, y = _coordinate(value.get("1")), _coordinate(value.get("2"))
    if x is not None and y is not None:
        return [(x, y)]
    return [point for item in value.values() for point in _nested_points(item)]


def read_doors(map_data: Any) -> tuple[tuple[Point, Point], ...]:
    """The doors of a map: each a pair of rooms and two ends."""
    raw = getattr(map_data, "raw", None)
    items = raw.get("11") if isinstance(raw, dict) else None
    doors = []
    for item in items if isinstance(items, list) else [items]:
        # The rooms of a door are fields 1 and 2 as well: only what is inside its fields is a point
        points = _nested_points(list(item.values())) if isinstance(item, dict) else []
        if len(points) == 2:
            doors.append((points[0], points[1]))
    return tuple(doors[:MAX_DOORS])


def read_pixels(map_data: Any) -> NarwalPixels | None:
    try:
        names = [(int(room.room_id), str(room.display_name or "").strip()) for room in list(map_data.rooms or [])]
        pixels = NarwalPixels(
            data=bytes(map_data.compressed_map or b""),
            width=int(map_data.width),
            height=int(map_data.height),
            resolution=float(map_data.resolution or 60),
            names=tuple(sorted(names)),
            origin=(_number(getattr(map_data, "origin_x", 0)) or 0.0, _number(getattr(map_data, "origin_y", 0)) or 0.0),
            doors=read_doors(map_data),
        )
    except (AttributeError, TypeError, ValueError):
        return None
    return pixels if pixels.data and fits(pixels.width, pixels.height, pixels.resolution) else None


def _varints(data: bytes) -> list[int]:
    """The values of a protobuf field of packed varints, its header (tag 1, length) skipped."""
    start = 0
    if data[:1] == b"\x0a":
        start = 1
        while start < len(data) and data[start] & 0x80:
            start += 1
        start += 1
    values = []
    value = shift = 0
    for byte in memoryview(data)[start:]:
        value |= (byte & 0x7F) << shift
        if byte & 0x80:
            shift += 7
        else:
            values.append(value)
            value = shift = 0
    return values


def door_ends(pixels: NarwalPixels, border: Callable[[int, int], bool]) -> list[tuple[Point, Point]]:
    """The ends of the doors in pixels of the map. The unit they are sent in is not documented (that of the dock,
    decimetres or centimetres): it is the one that puts nearly all of them on the borders of rooms; else none is
    used."""

    def on_border(point: Point) -> bool:
        x, y = round(point[0]), round(point[1])
        return any(border(x + dx, y + dy) for dx in range(-2, 3) for dy in range(-2, 3))

    best: list[tuple[Point, Point]] = []
    most = 0.0
    for factor in (1.0, 100 / pixels.resolution, 10 / pixels.resolution):
        ends = [
            tuple((x * factor - pixels.origin[0], y * factor - pixels.origin[1]) for x, y in door)
            for door in pixels.doors
        ]
        share = sum(on_border(point) for door in ends for point in door) / max(1, 2 * len(ends))
        if share > most:
            best, most = ends, share  # type: ignore[assignment]
    return best if most >= 0.8 else []


def open_doors(pixels: NarwalPixels, values: list[int]) -> dict[int, int]:
    """The room of the pixels that a door opens in the borders and obstacles, by their place in the map."""
    width, height = pixels.width, pixels.height

    def border(x: int, y: int) -> bool:
        return 0 <= x < width and 0 <= y < height and bool(values[y * width + x] & WALL_TYPE)

    def room(x: int, y: int) -> int:
        return values[y * width + x] >> 8 if 0 <= x < width and 0 <= y < height else 0

    opened = {}
    for (x1, y1), (x2, y2) in door_ends(pixels, border):
        length = math.dist((x1, y1), (x2, y2))
        if not 1 <= length * pixels.resolution <= MAX_DOOR_MM:
            continue
        across = ((y1 - y2) / length, (x2 - x1) / length)
        for step in range(math.ceil(length * 2) + 1):
            at = min(1.0, step / (length * 2))
            x, y = x1 + (x2 - x1) * at, y1 + (y2 - y1) * at
            for side in (1, -1):
                spots = [
                    (round(x + across[0] * side * d / 2), round(y + across[1] * side * d / 2))
                    for d in range(DOOR_REACH * 2 + 1)
                ]
                # What is of no room takes the one on its side of the door
                near = next((number for spot in reversed(spots) if (number := room(*spot))), 0)
                for column, row in spots:
                    if 0 <= column < width and 0 <= row < height and (number := room(column, row) or near):
                        opened[row * width + column] = number
    return opened


def build(pixels: NarwalPixels, previous: BuiltMap | None = None) -> BuiltMap | None:
    """The map of a Narwal robot (executor)."""
    try:
        # Any of zlib, gzip; as large as the largest map at most
        values = _varints(zlib.decompressobj(47).decompress(pixels.data, MAX_BYTES))
    except zlib.error:
        return None
    count = pixels.width * pixels.height
    values = (values + [0] * (count - len(values)))[:count]
    kinds = set(values)
    rooms = number_rooms(value >> 8 for value in kinds if value >> 8)
    label_of = {number: label for label, number in rooms.items()}

    def label(value: int) -> int:
        if value == 0:
            return OUTSIDE
        if value == NO_ROOM_OBSTACLE or value & WALL_TYPE:
            return WALL
        return label_of.get(value >> 8, FLOOR)

    table = {value: label(value) for value in kinds}
    width = pixels.width
    drawn = [table[value] for value in values]
    if pixels.doors:
        for index, number in open_doors(pixels, values).items():
            drawn[index] = label_of[number]
    # Rows top-down; Narwal's y goes up
    labels = [label for row in range(count - width, -1, -width) for label in drawn[row : row + width]]
    grid = pixel_grid(labels, width, pixels.height, pixels.resolution)
    return built_map(grid, previous, rooms, {number: name for number, name in pixels.names if name})


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and math.isfinite(value) else None


def read_path(display: Any, place: Callable[[Any, Any], tuple[float, float] | None]) -> list[list[tuple[float, float]]]:
    """The path of the clean, cut where the robot was lifted or lost (executor)."""
    points = display.trajectory_points()
    breaks = set(getattr(display, "trajectory_breaks", None) or ())
    lines: list[list[tuple[float, float]]] = [[]]
    for index, (x, y) in enumerate(points):
        if index in breaks:
            lines.append([])
        if (point := place(x, y)) is not None:
            lines[-1].append(point)
    return [line for line in lines if len(line) > 1]


class NarwalReader:
    """The map of a Narwal robot."""

    platform = NARWAL

    def __init__(self, entity_id: str, coordinator: Any, options: Any) -> None:
        self.entity_id = entity_id
        self.coordinator = coordinator
        rotation = options.get(MAP_ROTATION)
        self.rotation = rotation if rotation in (0, 90, 180, 270) else 0
        self._path: tuple[Any, list[list[float]]] = (None, [])

    @property
    def _state(self) -> Any:
        return getattr(getattr(self.coordinator, "client", None), "state", None)

    @classmethod
    def find(cls, hass: HomeAssistant, entity_id: str) -> NarwalReader | None:
        entry = er.async_get(hass).async_get(entity_id)
        if entry is None or entry.platform != NARWAL or entry.domain != "vacuum" or entry.config_entry_id is None:
            return None
        config_entry = hass.config_entries.async_get_entry(entry.config_entry_id)
        if config_entry is None or config_entry.state is not ConfigEntryState.LOADED:
            return None
        coordinator = getattr(config_entry, "runtime_data", None)
        if getattr(coordinator, "client", None) is None:
            return None
        return cls(entity_id, coordinator, config_entry.options)

    def follow(self, hass: HomeAssistant, on_update: Callable[[], None]) -> Callable[[], None]:
        @callback
        def changed(_: Event) -> None:
            on_update()

        remove_coordinator = self.coordinator.async_add_listener(on_update)
        # Docked: told by the vacuum, after which the robot may send nothing for a while
        remove_state = async_track_state_change_event(hass, [self.entity_id], changed)

        @callback
        def remove() -> None:
            remove_coordinator()
            remove_state()

        return remove

    def source(self) -> NarwalPixels | None:
        return read_pixels(getattr(self._state, "map_data", None))

    def raw_doors(self) -> Any:
        raw = getattr(getattr(self._state, "map_data", None), "raw", None)
        return raw.get("11") if isinstance(raw, dict) else None

    async def async_read(self, hass: HomeAssistant, store: MapStore) -> tuple[dict[str, Any], dict[str, Any]] | None:
        state = self._state
        map_data, display = getattr(state, "map_data", None), getattr(state, "map_display_data", None)
        if (source := self.source()) is None:
            return None
        if (built := await store.async_get(hass, f"{NARWAL}:{self.entity_id}", source, build)) is None:
            return None
        grid, height = built.grid, map_data.height
        origin = source.origin

        def on_map(x: Any, y: Any) -> tuple[float, float] | None:
            """A position in pixels of the map, from its top left corner."""
            if (gx := _number(x)) is None or (gy := _number(y)) is None:
                return None
            return gx + 0.5, height - 0.5 - gy

        def place(x: Any, y: Any) -> tuple[float, float] | None:
            """The same for what counts the map's origin in."""
            if (gx := _number(x)) is None or (gy := _number(y)) is None:
                return None
            return on_map(gx - origin[0], gy - origin[1])

        charger = robot = None
        dock = on_map(getattr(map_data, "dock_x", None), getattr(map_data, "dock_y", None))
        if dock is not None:
            x, y = image_point(grid, *dock)
            charger = {"x": x, "y": y}
        docked = (vacuum := hass.states.get(self.entity_id)) is not None and vacuum.state == "docked"
        if docked and charger:
            robot = dict(charger)
        else:
            at = (getattr(display, "robot_x", None), getattr(display, "robot_y", None))
            point = place(*at) if at != (0, 0) else None  # (0, 0): not known
            if point is not None and 0 <= point[0] <= map_data.width and 0 <= point[1] <= height:
                x, y = image_point(grid, *point)
                robot = {"x": x, "y": y}
                if (heading := _number(getattr(display, "robot_heading", None))) is not None:
                    robot["a"] = round(heading, 1)
        return payload(built, self.rotation), live_part(
            built,
            robot,
            charger=charger,
            path=await self._async_path(hass, built, display, origin, place),
            obstacles=self._furniture(built, map_data, place),
        )

    async def _async_path(
        self, hass: HomeAssistant, built: BuiltMap, display: Any, origin: tuple[float, float], place: Any
    ) -> list[list[float]]:
        """The path, decoded again only when the robot sent a new one."""
        signature = getattr(display, "trajectory_signature", None)
        if not signature or not callable(getattr(display, "trajectory_points", None)):
            return []
        key = (signature, getattr(display, "trajectory_breaks", None), origin, built.grid.width, built.grid.height)
        if self._path[0] != key:
            lines = await hass.async_add_executor_job(read_path, display, place)
            self._path = (key, [image_line(built.grid, line) for line in lines])
        return self._path[1]

    @staticmethod
    def _furniture(built: BuiltMap, map_data: Any, place: Any) -> list[dict[str, Any]]:
        out = []
        for item in list(getattr(map_data, "obstacles", None) or []):
            point = place(getattr(item, "center_x", None), getattr(item, "center_y", None))
            if point is None or not getattr(item, "type_id", 0):
                continue
            x, y = image_point(built.grid, *point)
            out.append({"x": x, "y": y, "type": str(getattr(item, "display_name", "") or "") or None})
        return out
