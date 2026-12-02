"""Maps of the Roomba+ custom integration (johnnyh1975/ha_roomba_plus): iRobot Roomba and Braava robots.

Roomba+ draws its own room map and gives, on that image entity, the outline of each room in vacuum millimetres
(`rooms`) and the three points that place those millimetres on its picture (`calibration_points`); its device tracker
gives the robot's position in the same frame (`map_x_mm` / `map_y_mm`). Nothing is read from the robot or the cloud:
the outlines are drawn on a grid of the Roborock maps' scale (1 px = 50 mm) and go through the same tracing as them, so
the card gets the same rooms, walls and live part whatever the vacuum.
"""

from __future__ import annotations

import hashlib
import math
from array import array
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event

from .geometry import MM_PER_PIXEL, OUTSIDE, WALL_BAND, Grid

ROOMBA_PLUS = "roomba_plus"

# Empty pixels kept around the rooms: the wall band and a pixel of air
MARGIN = WALL_BAND + 2
# Bounds of what is drawn, against a broken attribute: a 100 m × 100 m floor, 100 rooms of 1,000 points
MAX_SIDE = 2000
MAX_ROOMS = 100
MAX_POINTS = 1000
# The path keeps a point when the robot moved at least this far (mm), and at most this many points
PATH_STEP_MM = 30
MAX_PATH = 20000
CLEANING = "cleaning"
DOCKED = "docked"
IDLE = "idle"


@dataclass
class RoombaRef:
    """The entities of one Roomba+ robot that the map is drawn from."""

    vacuum: str
    rooms_map: str
    tracker: str | None


def _platform_entities(hass: HomeAssistant, entity_id: str) -> list[er.RegistryEntry]:
    registry = er.async_get(hass)
    entry = registry.async_get(entity_id)
    if entry is None or entry.platform != ROOMBA_PLUS or entry.device_id is None:
        return []
    return [e for e in er.async_entries_for_device(registry, entry.device_id) if e.platform == ROOMBA_PLUS]


def roomba_for_entity(hass: HomeAssistant, entity_id: str) -> RoombaRef | None:
    """The room map and tracker of the Roomba+ robot that owns a vacuum entity."""
    entries = _platform_entities(hass, entity_id)
    maps = []
    for entry in entries:
        if entry.domain != "image" or entry.disabled_by is not None:
            continue
        state = hass.states.get(entry.entity_id)
        if state is not None and isinstance(state.attributes.get("rooms"), dict):
            # Fresh installs have `rooms_map`, upgraded ones `rooms_cleaning_map`; `map` carries the same attributes
            maps.append((0 if "rooms" in entry.entity_id else 1, entry.entity_id))
    if not maps:
        return None
    trackers = [e.entity_id for e in entries if e.domain == "device_tracker" and e.disabled_by is None]
    return RoombaRef(entity_id, min(maps)[1], trackers[0] if trackers else None)


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _xy(point: Any) -> tuple[float, float] | None:
    if isinstance(point, dict):
        x, y = _number(point.get("x")), _number(point.get("y"))
    elif isinstance(point, (list, tuple)) and len(point) >= 2:
        x, y = _number(point[0]), _number(point[1])
    else:
        return None
    return (x, y) if x is not None and y is not None else None


def calibration(points: Any) -> tuple[float, ...] | None:
    """The affine transform of the first three calibration points, vacuum mm to map picture pixels:
    (a, b, c, d, e, f) with px = a·x + b·y + c and py = d·x + e·y + f."""
    if not isinstance(points, list) or len(points) < 3:
        return None
    pairs = []
    for point in points[:3]:
        if not isinstance(point, dict):
            return None
        vacuum, image = _xy(point.get("vacuum")), _xy(point.get("map"))
        if vacuum is None or image is None:
            return None
        pairs.append((vacuum, image))
    (x1, y1), (x2, y2), (x3, y3) = (p[0] for p in pairs)
    det = x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2)
    if abs(det) < 1e-9:
        return None

    def solve(v1: float, v2: float, v3: float) -> tuple[float, float, float]:
        a = (v1 * (y2 - y3) + v2 * (y3 - y1) + v3 * (y1 - y2)) / det
        b = (v1 * (x3 - x2) + v2 * (x1 - x3) + v3 * (x2 - x1)) / det
        c = (v1 * (x2 * y3 - x3 * y2) + v2 * (x3 * y1 - x1 * y3) + v3 * (x1 * y2 - x2 * y1)) / det
        return a, b, c

    a, b, c = solve(*(p[1][0] for p in pairs))
    d, e, f = solve(*(p[1][1] for p in pairs))
    if abs(a * e - b * d) < 1e-12:
        return None
    return (a, b, c, d, e, f)


def _rooms(attributes: dict[str, Any]) -> list[tuple[str, str | None, list[tuple[float, float]]]]:
    """(name, icon, outline in mm) of each room with an outline, in a stable order."""
    rooms = attributes.get("rooms")
    if not isinstance(rooms, dict):
        return []
    out = []
    for key, room in list(rooms.items())[:MAX_ROOMS]:
        if not isinstance(room, dict):
            continue
        outline = room.get("outline")
        if not isinstance(outline, list):
            continue
        points = [p for p in (_xy(v) for v in outline[:MAX_POINTS]) if p is not None]
        if len(points) >= 3:
            icon = room.get("icon")
            out.append((str(room.get("name") or key), icon if isinstance(icon, str) and icon else None, points))
    return out


def _fill(labels: list[int], width: int, height: int, ring: list[tuple[float, float]], label: int) -> None:
    """Label the pixels whose centre is inside a polygon (even-odd), row by row."""
    count = len(ring)
    ys = [p[1] for p in ring]
    first, last = max(0, int(math.floor(min(ys)))), min(height - 1, int(math.ceil(max(ys))))
    for row in range(first, last + 1):
        cy = row + 0.5
        crossings = []
        for i in range(count):
            (x1, y1), (x2, y2) = ring[i], ring[(i + 1) % count]
            if (y1 <= cy) != (y2 <= cy):
                crossings.append(x1 + (cy - y1) * (x2 - x1) / (y2 - y1))
        crossings.sort()
        base = row * width
        for start, end in zip(crossings[0::2], crossings[1::2], strict=False):
            for col in range(max(0, math.ceil(start - 0.5)), min(width - 1, math.floor(end - 0.5)) + 1):
                labels[base + col] = label


def build_grid(attributes: dict[str, Any]) -> tuple[Grid, dict[int, str], dict[int, str]] | None:
    """The labelled grid of a Roomba+ room map, and the room names and icons, by the number given to each room (1, 2…)."""
    rooms = _rooms(attributes)
    if not rooms:
        return None
    transform = calibration(attributes.get("calibration_points"))
    if transform is None:
        # No calibration: the millimetres as they are, y up like the robot's frame
        a, b, c, d, e, f = 1.0, 0.0, 0.0, 0.0, -1.0, 0.0
    else:
        a, b, c, d, e, f = transform
    # Picture pixels to grid pixels: the grid keeps 50 mm a pixel whatever the size of Roomba+'s picture
    scale = 1 / (math.sqrt(abs(a * e - b * d)) * MM_PER_PIXEL)
    a, b, c, d, e, f = (v * scale for v in (a, b, c, d, e, f))
    # Rounded so that a corner on a pixel edge stays on it (no extra row or column from float noise)
    projected = [[(round(a * x + b * y + c, 6), round(d * x + e * y + f, 6)) for x, y in outline] for _, _, outline in rooms]
    xs = [p[0] for ring in projected for p in ring]
    ys = [p[1] for ring in projected for p in ring]
    left, top = math.floor(min(xs)) - MARGIN, math.floor(min(ys)) - MARGIN
    width, height = math.ceil(max(xs)) - left + MARGIN, math.ceil(max(ys)) - top + MARGIN
    if width > MAX_SIDE or height > MAX_SIDE:
        return None
    labels = [OUTSIDE] * (width * height)
    names, icons = {}, {}
    for number, ((name, icon, _), ring) in enumerate(zip(rooms, projected, strict=True), start=1):
        _fill(labels, width, height, [(x - left, y - top) for x, y in ring], number)
        names[number] = name
        if icon:
            icons[number] = icon
    digest = hashlib.blake2b(array("b", labels).tobytes(), digest_size=8).hexdigest()
    grid = Grid(width, height, 0, 0, labels, digest, affine=(a, b, c - left, d, e, f - top), vector=True)
    return grid, names, icons


def room_at(grid: Grid, x: float, y: float) -> int | None:
    """The room under a point of the grid (pixels), if any."""
    col, row = int(math.floor(x)), int(math.floor(y))
    if 0 <= col < grid.width and 0 <= row < grid.height and (label := grid.labels[row * grid.width + col]) > 0:
        return label
    return None


def robot_mm(hass: HomeAssistant, ref: RoombaRef) -> tuple[float, float] | None:
    """Where the robot is, in the map's frame (Roomba+ 4.2.20 and later)."""
    state = hass.states.get(ref.tracker) if ref.tracker else None
    if state is None:
        return None
    x, y = _number(state.attributes.get("map_x_mm")), _number(state.attributes.get("map_y_mm"))
    return (x, y) if x is not None and y is not None else None


class RoombaFollower:
    """The path and the dock of every Roomba+ robot a card follows, kept between two cards.

    Roomba+ gives the robot's position, not its path: the path is the positions it went through since the cleaning
    started. The dock is where the robot last stood docked.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._paths: dict[str, list[float]] = {}
        self._docks: dict[str, tuple[float, float]] = {}
        self._removers: dict[str, Callable[[], None]] = {}

    def path(self, vacuum: str) -> list[float]:
        return self._paths.get(vacuum, [])

    def dock(self, vacuum: str) -> tuple[float, float] | None:
        return self._docks.get(vacuum)

    @callback
    def follow(self, ref: RoombaRef) -> None:
        if ref.vacuum in self._removers:
            return
        watched = [ref.vacuum] + ([ref.tracker] if ref.tracker else [])

        @callback
        def _changed(event: Event) -> None:
            self._note(ref, event)

        self._removers[ref.vacuum] = async_track_state_change_event(self._hass, watched, _changed)
        self._note(ref, None)

    @callback
    def _note(self, ref: RoombaRef, event: Event | None) -> None:
        vacuum = self._hass.states.get(ref.vacuum)
        status = vacuum.state if vacuum is not None else None
        path = self._paths.setdefault(ref.vacuum, [])
        if event is not None and event.data.get("entity_id") == ref.vacuum:
            old = event.data.get("old_state")
            if status == CLEANING and old is not None and old.state in (DOCKED, IDLE):
                path.clear()  # a new cleaning (a pause or a return to the dock keeps the path)
        if (position := robot_mm(self._hass, ref)) is None:
            return
        if status == DOCKED:
            self._docks[ref.vacuum] = position
        if status != CLEANING:
            return
        if path and math.hypot(path[-2] - position[0], path[-1] - position[1]) < PATH_STEP_MM:
            return
        path.extend(position)
        if len(path) > 2 * MAX_PATH:
            del path[: len(path) - 2 * MAX_PATH]

    @callback
    def stop(self) -> None:
        for remove in self._removers.values():
            remove()
        self._removers.clear()


def live_payload(hass: HomeAssistant, ref: RoombaRef, grid: Grid, follower: RoombaFollower) -> dict[str, Any]:
    """The moving part, as for a Roborock map: Roomba+ has no zones, walls or obstacles to give."""

    def point(mm: tuple[float, float] | None) -> dict[str, float] | None:
        if mm is None:
            return None
        x, y = grid.to_image(*mm)
        return {"x": round(x, 1), "y": round(y, 1)}

    robot = point(robot_mm(hass, ref))
    flat: list[float] = []
    mm_path = follower.path(ref.vacuum)
    for i in range(0, len(mm_path) - 1, 2):
        x, y = grid.to_image(mm_path[i], mm_path[i + 1])
        flat.extend((round(x, 1), round(y, 1)))
    return {
        "robot": robot,
        "charger": point(follower.dock(ref.vacuum)),
        "room": room_at(grid, robot["x"], robot["y"]) if robot else None,
        "path": [flat] if len(flat) >= 4 else [],
        "mop_path": [],
        "no_go": [],
        "no_mop": [],
        "virtual_walls": [],
        "obstacles": [],
    }
