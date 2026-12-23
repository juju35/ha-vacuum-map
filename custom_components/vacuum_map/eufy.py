"""Maps of the Eufy Clean custom integration (jeppesens/eufy-clean, domain `robovac_mqtt`).

Eufy Clean already receives and decodes the map of the robot (Eufy's MQTT, or the local connection of the S1 Pro);
this module only reads the decoded map of its coordinators, as the Roborock and Dreame modules do: no extra cloud or
device traffic. A Eufy map is a grid of pixels (walls and floor) and a mask of its rooms, which may have its own size
and origin: both are merged into one labelled grid, which goes through the same cleaning and tracing.

What is read, duck typed (no import of the integration), from `hass.data["robovac_mqtt"][entry_id]["coordinators"]`,
the coordinator whose `device_id` is the vacuum's. The integration has no public access to its decoded map: these
attributes are private, so each is read with a default, and a robot whose map cannot be read simply has none.
- `_map_data` (`MapData`): `raw_pixels` (four 2-bit pixels a byte, the lowest bits first: 0 nothing, 1 wall, 2 floor,
  3 carpet; empty for a robot that only sends its rooms), `width`, `height`, `origin_x`, `origin_y` (cm), `resolution`
  (cm a pixel); `room_pixels` (a byte a pixel: room id × 4 + pixel type) and its `room_outline_*` size and origin;
  `room_names`; `virtual_walls`, `forbidden_zones`, `ban_mop_zones` (cm). Row 0 is the bottom one;
- `p2p.state` (local connection): `pose`, `dock` (cm, hundredths of a radian), `path`, `obstacles`;
- `_robot_pixel`, `_robot_trail`, `_dock_pixel` (MQTT): in pixels of the map;
- `data.activity`, `data.charging`, `data.rooms`.

Rooms are numbered from 0 on some robots (S1 Pro), and 0 is the outside in a grid: a grid holds the room id + 1, what
is sent to the card is the room id.
"""

from __future__ import annotations

import hashlib
import logging
import math
from array import array
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial
from itertools import pairwise
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DATA_EUFY, DOMAIN
from .geometry import FLOOR, MM_PER_PIXEL, OUTSIDE, WALL, Geometry, Grid, geometry_payload, trace
from .pixel_map import MapStore
from .roomba_plus import room_at

_LOGGER = logging.getLogger(__name__)

EUFY = "robovac_mqtt"
# A map larger than this (pixels of 50 mm on a side: 100 m) is not drawn, against a broken map
MAX_SIDE = 2000
# Eufy Clean reads no larger map
MAX_PIXELS = 4000 * 4000

# Room mask: ids 0 to 31 are rooms, 60 the background, 61 floor of no room, 62 a wall
MAX_ROOM_ID = 31
BACKGROUND = 60
# Path flags of the local connection: a new line, and in the low bits what the robot does
PATH_NEW = 0x10
PATH_MOPPING = {1, 2}
# Two points further apart than this are not joined, as in Eufy Clean's own picture (cm; MQTT: pixels)
MAX_STEP_CM = 60
MAX_STEP_PIXELS = 400


@dataclass(frozen=True)
class EufyPixels:
    """What the rooms and walls are drawn from. Compared as a whole: two equal ones give the same map."""

    raw: bytes
    width: int
    height: int
    origin: tuple[float, float]
    resolution: int
    mask: bytes
    mask_width: int
    mask_height: int
    mask_origin: tuple[float, float]
    # The rooms listed by the robot; none listed: every id of the mask but 0
    rooms: frozenset[int]


def _coordinators(hass: HomeAssistant, entry_id: str) -> list[Any]:
    """The coordinators of an entry, one per robot."""
    data = (hass.data.get(EUFY) or {}).get(entry_id)
    return list((data.get("coordinators") if isinstance(data, dict) else None) or [])


def coordinator_for_entity(hass: HomeAssistant, entity_id: str) -> Any | None:
    """The Eufy Clean coordinator of the robot of a vacuum entity (an entry has one per robot)."""
    if not entity_id.startswith("vacuum."):
        return None
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None or entry.platform != EUFY or entry.config_entry_id is None or entry.device_id is None:
        return None
    config_entry = hass.config_entries.async_get_entry(entry.config_entry_id)
    if config_entry is None or config_entry.state is not ConfigEntryState.LOADED:
        return None
    if (device := dr.async_get(hass).async_get(entry.device_id)) is None:
        return None
    ids = {identifier[1] for identifier in device.identifiers if identifier[0] == EUFY}
    coordinators = _coordinators(hass, entry.config_entry_id)
    return next((c for c in coordinators if getattr(c, "device_id", None) in ids), None)


def eufy_vacuums(hass: HomeAssistant) -> list[str]:
    """Every Eufy Clean vacuum entity, from the entity registry."""
    return [
        e.entity_id
        for e in list(er.async_get(hass).entities.values())
        if e.platform == EUFY and e.domain == "vacuum" and e.disabled_by is None
    ]


def map_signal(coordinator: Any) -> str:
    """The dispatcher signal Eufy Clean sends when its map or the robot's position changed: its coordinator's
    listeners are not called for these."""
    return f"{EUFY}_{getattr(coordinator, 'device_id', '')}_map_updated"


def receives_map(coordinator: Any) -> bool:
    """Whether a map can come: never for a robot followed through Tuya's cloud."""
    return getattr(coordinator, "receives_map", True) is not False


def map_data_of(coordinator: Any) -> Any | None:
    return getattr(coordinator, "_map_data", None)


def _p2p_state(coordinator: Any) -> Any | None:
    """The local connection's state, once it has a map (the robot and its path then come from it)."""
    state = getattr(getattr(coordinator, "p2p", None), "state", None)
    return state if getattr(state, "has_map", False) is True else None


def room_names(coordinator: Any) -> dict[int, str]:
    """Room names of the Eufy app by room id."""
    listed = getattr(map_data_of(coordinator), "room_names", None)
    if not isinstance(listed, dict) or not listed:
        rooms = getattr(getattr(coordinator, "data", None), "rooms", None) or []
        listed = {room.get("id"): room.get("name") for room in list(rooms) if isinstance(room, dict)}
    return {
        number: str(name).strip()
        for number, name in listed.items()
        if isinstance(number, int) and name and str(name).strip()
    }


def read_pixels(map_data: Any) -> EufyPixels | None:
    """What a map is drawn from (event loop); None when there is nothing to draw or it is not a map known here."""
    try:
        mask = bytes(map_data.room_pixels or b"")
        mask_width, mask_height = int(map_data.room_outline_width), int(map_data.room_outline_height)
        if mask_width <= 0 or mask_height <= 0 or len(mask) < mask_width * mask_height:
            mask, mask_width, mask_height = b"", 0, 0
        pixels = EufyPixels(
            raw=bytes(map_data.raw_pixels or b""),
            width=int(map_data.width),
            height=int(map_data.height),
            origin=(float(map_data.origin_x), float(map_data.origin_y)),
            resolution=int(map_data.resolution or 5),
            mask=mask,
            mask_width=mask_width,
            mask_height=mask_height,
            mask_origin=(float(map_data.room_outline_origin_x), float(map_data.room_outline_origin_y)),
            rooms=frozenset(int(number) for number in (map_data.room_names or {})),
        )
    except (AttributeError, TypeError, ValueError):
        return None
    if pixels.width <= 0 or pixels.height <= 0 or pixels.resolution <= 0 or not (pixels.raw or pixels.mask):
        return None
    return pixels


def _room_label(value: int, rooms: frozenset[int]) -> int:
    """The label of the room of a mask byte, 0 when it is no room."""
    number = value >> 2
    is_room = number <= MAX_ROOM_ID and (number in rooms if rooms else number > 0)
    return number + 1 if is_room else 0


def _tables(rooms: frozenset[int], realtime: bool) -> list[list[int]]:
    """The label of each mask byte, by kind of the map's own pixel (only the first table when it has none)."""
    labels = [_room_label(value, rooms) for value in range(256)]
    table = []
    for value, label in enumerate(labels):
        number, kind = value >> 2, value & 3
        if kind == 1 or number == 62:
            table.append(WALL)
        elif label:
            table.append(label)
        else:
            table.append(FLOOR if kind in (2, 3) or number == 61 else OUTSIDE)
    if not realtime:
        return [table]
    # The robot's own walls and floor, the mask says which room the floor belongs to; the mask alone where the robot
    # has not been yet
    floor = [label or FLOOR for label in labels]
    return [table, [WALL] * 256, floor, floor]


def _unpack(raw: bytes, count: int) -> bytes:
    """One byte a pixel, from four 2-bit pixels a byte."""
    out = bytearray(len(raw) * 4)
    for place in range(4):
        out[place::4] = raw.translate(bytes((value >> (place * 2)) & 3 for value in range(256)))
    return bytes(out[:count]).ljust(count, b"\x00")


def _scale(pixels: EufyPixels) -> float:
    return pixels.resolution * 10 / MM_PER_PIXEL


def _mask_offset(pixels: EufyPixels, raw: bytes) -> tuple[int, int]:
    """Where the room mask lies in the map, in pixels: both have an origin in the robot's frame, which differ once the
    map grew while the robot cleans (its rooms stay those of the last save). Eufy Clean's picture shifts the mask the
    other way: that is done only when the walls and floors of the two clearly match better so."""
    dx = round((pixels.mask_origin[0] - pixels.origin[0]) / pixels.resolution)
    dy = round((pixels.mask_origin[1] - pixels.origin[1]) / pixels.resolution)
    if not raw or not pixels.mask or (dx, dy) == (0, 0):
        return dx, dy
    # What the mask says of each pixel, as the map does: 1 a wall, 2 the floor of a room (walls count ten times: they
    # tell a shift, a floor moved inside its room does not)
    kinds = [1 if label == WALL else 2 if label > 0 else 0 for label in _tables(pixels.rooms, realtime=False)[0]]
    known = pixels.mask.translate(bytes(kinds))
    weight = {(1, 1): 10, (2, 2): 1, (3, 2): 1}

    def matches(dx: int, dy: int) -> int:
        first, last = max(0, dx), min(pixels.width, dx + pixels.mask_width)
        total = 0
        for y in range(max(0, dy), min(pixels.height, dy + pixels.mask_height)) if first < last else ():
            row, mask_row = y * pixels.width, (y - dy) * pixels.mask_width - dx
            pairs = Counter(zip(raw[row + first : row + last], known[mask_row + first : mask_row + last], strict=True))
            total += sum(pairs[pair] * value for pair, value in weight.items())
        return total

    return (-dx, -dy) if matches(-dx, -dy) > matches(dx, dy) * 1.1 else (dx, dy)


def build_grid(pixels: EufyPixels) -> Grid | None:
    """The labelled grid, rows top-down at 50 mm a pixel like the Roborock maps (a map of another resolution is
    resampled), so that the same cleaning and tracing apply."""
    src_w, src_h = pixels.width, pixels.height
    scale = _scale(pixels)
    width, height = max(1, round(src_w * scale)), max(1, round(src_h * scale))
    if width > MAX_SIDE or height > MAX_SIDE or src_w * src_h > MAX_PIXELS:
        return None
    raw = _unpack(pixels.raw, src_w * src_h) if any(pixels.raw) else b""
    tables = _tables(pixels.rooms, bool(raw))
    dx, dy = _mask_offset(pixels, raw)
    empty = bytes([BACKGROUND << 2])
    # The columns of the mask that fall in the map, and where they start in it
    first, last = max(0, dx), min(src_w, dx + pixels.mask_width)
    columns = [min(src_w - 1, int((x + 0.5) / scale)) for x in range(width)]
    labels: list[int] = []
    for row in range(height):
        # Rows top-down; Eufy's y goes up
        y = min(src_h - 1, int((height - 1 - row + 0.5) / scale))
        line = empty * src_w
        if 0 <= y - dy < pixels.mask_height and first < last:
            start = (y - dy) * pixels.mask_width - dx
            line = empty * first + pixels.mask[start + first : start + last] + empty * (src_w - last)
        if raw:
            own = raw[y * src_w : (y + 1) * src_w]
            values = [tables[kind][value] for kind, value in zip(own, line, strict=True)]
        else:
            values = [tables[0][value] for value in line]
        labels.extend(values if scale == 1 else [values[x] for x in columns])
    if max(labels) <= 0:
        # First clean, no room yet: the whole floor is one, so that the map and the robot show
        labels = [1 if label == FLOOR else label for label in labels]
    digest = hashlib.blake2b(array("b", labels).tobytes(), digest_size=8).hexdigest()
    # Robot mm to grid pixels: a position is that of the centre of its pixel
    unit = 1 / MM_PER_PIXEL
    left, bottom = pixels.origin[0] * 10 * unit, pixels.origin[1] * 10 * unit
    affine = (unit, 0.0, scale / 2 - left, 0.0, -unit, height - scale / 2 + bottom)
    return Grid(width, height, 0, 0, labels, digest, affine=affine)


def build_map(pixels: EufyPixels, previous: tuple[Grid, Geometry] | None = None) -> tuple[Grid, Geometry] | None:
    """The grid and its geometry (executor); the previous geometry is kept when the rooms and walls did not change."""
    return trace(build_grid(pixels), previous)


def payload(geometry: Geometry, names: dict[int, str]) -> dict[str, Any]:
    """The geometry the card draws, its rooms by Eufy room id; its id changes with the rooms or their names. A room
    without a name is called by its number, counted from 1 as the Eufy app does when the robot counts from 0."""
    first = 1 if 0 in names or 1 in geometry.rooms else 0
    called = {label: names.get(label - 1) or f"Room {label - 1 + first}" for label in geometry.rooms}
    out = geometry_payload(geometry, called)
    for room in out["rooms"]:
        room["id"] -= 1
    key = f"{geometry.digest}{sorted(names.items())}".encode()
    out["id"] = hashlib.blake2b(key, digest_size=8).hexdigest()
    return out


class EufyCache:
    """Grid and geometry of each robot's map, rebuilt only when its pixels change, and where each robot went: followed
    from the setup on, whether a card is open or not."""

    def __init__(self) -> None:
        self._tracks: dict[str, RobotTrack] = {}
        self._followed: dict[str, list[Callable[[], None]]] = {}
        self._cache: dict[str, tuple[EufyPixels, tuple[Grid, Geometry] | None]] = {}
        self._warned: set[str] = set()

    def clear(self) -> None:
        """Forget every map (Eufy Clean unloads: its maps go with it)."""
        self._cache.clear()
        self._warned.clear()

    def track(self, coordinator: Any) -> RobotTrack:
        return self._tracks.setdefault(str(getattr(coordinator, "device_id", "")), RobotTrack())

    @callback
    def follow(self, hass: HomeAssistant, entry_id: str) -> None:
        """Follow the robots of a loaded Eufy Clean entry, by the signal of their map: nothing is asked of them."""
        if entry_id in self._followed:
            return
        self._followed[entry_id] = []
        for coordinator in _coordinators(hass, entry_id):
            update = callback(partial(self.track(coordinator).update, coordinator))
            update()
            self._followed[entry_id].append(async_dispatcher_connect(hass, map_signal(coordinator), update))

    @callback
    def unfollow(self, entry_id: str | None = None) -> None:
        """Stop following an entry's robots, or all of them. What is known of them is kept: Eufy Clean restores its
        trail when it loads again."""
        for known in [entry_id] if entry_id else list(self._followed):
            for remove in self._followed.pop(known, ()):
                remove()

    async def async_get(self, hass: HomeAssistant, key: str, map_data: Any) -> tuple[Grid, Geometry] | None:
        if (pixels := read_pixels(map_data)) is None:
            return None
        cached = self._cache.get(key)
        if cached is not None and cached[0] == pixels:
            return cached[1]
        result = await hass.async_add_executor_job(build_map, pixels, cached[1] if cached else None)
        self._cache[key] = (pixels, result)
        if result is None and key not in self._warned:
            self._warned.add(key)
            _LOGGER.warning("A Eufy map is not drawn: more than %s m across", MAX_SIDE * MM_PER_PIXEL // 1000)
        return result


def _image(grid: Grid, x_cm: float, y_cm: float) -> tuple[float, float]:
    x, y = grid.to_image(x_cm * 10, y_cm * 10)
    return round(x, 1), round(y, 1)


def _pose(grid: Grid, pose: Any) -> dict[str, float] | None:
    """A position of the local connection."""
    try:
        x, y = _image(grid, float(pose.x), float(pose.y))
        angle = math.degrees(float(pose.theta) / 100)
    except (AttributeError, TypeError, ValueError, OverflowError):
        return None
    return {"x": x, "y": y, "a": round(angle, 1)}


Point = tuple[float, float]


def _origin(map_data: Any) -> tuple[float, float, float] | None:
    try:
        return float(map_data.origin_x), float(map_data.origin_y), float(map_data.resolution or 5)
    except (AttributeError, TypeError, ValueError):
        return None


def _pixel_cm(origin: tuple[float, float, float], pixel: Any) -> Point | None:
    """A position in pixels of the map (MQTT), in cm: its place in the robot's frame, whatever the map becomes."""
    try:
        return origin[0] + float(pixel[0]) * origin[2], origin[1] + float(pixel[1]) * origin[2]
    except (IndexError, TypeError, ValueError):
        return None


def _grown(points: list, seen: int, first: Any, last: Any) -> bool:
    """Whether a list of points is the one already read, with or without new ones at its end."""
    return 0 < seen <= len(points) and points[0] == first and points[seen - 1] == last


@dataclass
class _LocalPath:
    """The path of the local connection on a grid, and its mopped parts: only its new points are read."""

    affine: Any = None
    seen: int = 0
    first: Any = None
    last: Any = None
    lines: list[list[float]] = field(default_factory=list)
    mopped: list[list[float]] = field(default_factory=list)
    mopping: bool = False
    at: Point | None = None

    def read(self, grid: Grid, path: Any) -> tuple[list[list[float]], list[list[float]]]:
        points = path if isinstance(path, list) else []
        if self.affine != (grid.affine, grid.width, grid.height) or not _grown(
            points, self.seen, self.first, self.last
        ):
            self.affine = (grid.affine, grid.width, grid.height)
            self.seen, self.lines, self.mopped, self.mopping, self.at = 0, [], [], False, None
        for point in points[self.seen :]:
            self._add(grid, point)
        if points:
            self.seen, self.first, self.last = len(points), points[0], points[-1]
        # Copies: what was sent to a card must not change when the path goes on
        return [line[:] for line in self.lines if len(line) >= 4], [line[:] for line in self.mopped if len(line) >= 4]

    def _add(self, grid: Grid, point: Any) -> None:
        try:
            x, y, flags = float(point[0]), float(point[1]), int(point[2])
        except (IndexError, TypeError, ValueError):
            return
        xy = _image(grid, x, y)
        if self.at is None or flags & PATH_NEW or math.dist(self.at, (x, y)) > MAX_STEP_CM:
            self.lines.append([])
            self.mopping = False
        if (flags & 0x0F) not in PATH_MOPPING:
            self.mopping = False
        else:
            if not self.mopping:
                self.mopped.append(self.lines[-1][-2:])  # from where it stood when it started to mop
                self.mopping = True
            self.mopped[-1].extend(xy)
        self.lines[-1].extend(xy)
        self.at = (x, y)


class RobotTrack:
    """Where a robot went and docked, in cm. Over MQTT, Eufy Clean keeps its trail and its dock in pixels of the map
    as it was at that time: they are converted as they come, so that they stay in place when the map grows."""

    def __init__(self) -> None:
        self.dock: Point | None = None
        self.trail: list[Point] = []
        self.path = _LocalPath()
        self._origin: tuple[float, float, float] | None = None
        self._map_id: Any = None
        self._dock_pixel: Any = None
        self._seen: tuple[int, Any, Any] = (0, None, None)

    def update(self, coordinator: Any) -> None:
        if (origin := _origin(map_data_of(coordinator))) is None:
            return
        map_id = getattr(getattr(coordinator, "data", None), "map_id", None)
        if map_id != self._map_id:  # another floor: another frame
            self._map_id, self._origin, self._dock_pixel, self._seen = map_id, None, None, (0, None, None)
        dock = getattr(coordinator, "_dock_pixel", None)
        if dock is None or dock != self._dock_pixel:
            self.dock = _pixel_cm(origin, dock)
            self._dock_pixel = dock
        trail = getattr(coordinator, "_robot_trail", None)
        trail = trail if isinstance(trail, list) else []
        if not _grown(trail, *self._seen):
            self.trail, self._seen = [], (0, None, None)
        for pixel in trail[self._seen[0] :]:
            # A point and a new map may come together: the point is then of the map that puts it nearest the last one
            places = [_pixel_cm(known, pixel) for known in (origin, self._origin or origin)]
            if places[0] is None or places[1] is None:
                continue
            last = self.trail[-1] if self.trail else places[0]
            self.trail.append(min(places[0], places[1], key=lambda place: math.dist(last, place)))
        if trail:
            self._seen = (len(trail), trail[0], trail[-1])
        self._origin = origin

    def lines(self, grid: Grid, resolution: float) -> list[list[float]]:
        """The positions the robot went through (MQTT), on a grid."""
        lines: list[list[float]] = [[]]
        for before, point in pairwise([self.trail[0], *self.trail] if self.trail else []):
            if math.dist(before, point) > MAX_STEP_PIXELS * resolution:
                lines.append([])
            lines[-1].extend(_image(grid, *point))
        return [line for line in lines if len(line) >= 4]


def _shapes(grid: Grid, shapes: Any, corners: int) -> list[list[float]]:
    """Zones (at least three corners) and walls (two ends), in cm."""
    out = []
    for shape in list(shapes or []):
        try:
            points = [_image(grid, float(x), float(y)) for x, y in shape]
        except (TypeError, ValueError):
            continue
        if len(points) >= corners:
            out.append([value for point in points for value in point])
    return out


def _obstacles(grid: Grid, obstacles: Any) -> list[dict[str, Any]]:
    out = []
    for obstacle in list(obstacles or []):
        try:
            x, y = _image(grid, *(float(value) for value in obstacle.points[0]))
        except (AttributeError, IndexError, TypeError, ValueError):
            continue
        kind = str(getattr(obstacle, "object_type", None) or "").replace("_", " ").strip().capitalize()
        out.append({"x": x, "y": y, "type": kind or None})
    return out


def live_payload(grid: Grid, coordinator: Any, track: RobotTrack | None = None) -> dict[str, Any]:
    """The moving part, as for a Roborock map: from the local connection when it gives the map, else from MQTT. A
    docked robot is drawn on its dock, as in Eufy Clean's own picture."""
    map_data = map_data_of(coordinator)
    if track is None:
        track = RobotTrack()
    track.update(coordinator)
    data = getattr(coordinator, "data", None)
    activity = str(getattr(data, "activity", None) or "")
    robot: dict[str, float] | None = None
    charger: dict[str, float] | None = None
    mopped: list[list[float]] = []
    obstacles: list[dict[str, Any]] = []
    if (state := _p2p_state(coordinator)) is not None:
        charger = _pose(grid, getattr(state, "dock", None))
        docked = activity == "docked" or bool(getattr(data, "charging", False))
        robot = dict(charger) if docked and charger else _pose(grid, getattr(state, "pose", None))
        path, mopped = track.path.read(grid, getattr(state, "path", None))
        obstacles = _obstacles(grid, getattr(state, "obstacles", None))
    else:
        origin = _origin(map_data)
        if track.dock is not None:
            x, y = _image(grid, *track.dock)
            charger = {"x": x, "y": y}
        if activity in ("docked", "idle") and charger:
            robot = dict(charger)
        elif origin and (at := _pixel_cm(origin, getattr(coordinator, "_robot_pixel", None))) is not None:
            x, y = _image(grid, *at)
            robot = {"x": x, "y": y}
        path = track.lines(grid, origin[2]) if origin else []
    room = room_at(grid, robot["x"], robot["y"]) if robot else None
    return {
        "robot": robot,
        "charger": charger,
        "room": room - 1 if room is not None else None,
        "path": path,
        "mop_path": mopped,
        "no_go": _shapes(grid, getattr(map_data, "forbidden_zones", None), 3),
        "no_mop": _shapes(grid, getattr(map_data, "ban_mop_zones", None), 3),
        "virtual_walls": _shapes(grid, getattr(map_data, "virtual_walls", None), 2),
        "obstacles": obstacles,
    }


class EufyReader:
    """The map of a Eufy robot."""

    platform = EUFY

    def __init__(self, entity_id: str, coordinator: Any) -> None:
        self.entity_id = entity_id
        self.coordinator = coordinator

    @classmethod
    def find(cls, hass: HomeAssistant, entity_id: str) -> EufyReader | None:
        coordinator = coordinator_for_entity(hass, entity_id)
        return cls(entity_id, coordinator) if coordinator is not None and receives_map(coordinator) else None

    def follow(self, hass: HomeAssistant, on_update: Callable[[], None]) -> Callable[[], None]:
        remove_coordinator = self.coordinator.async_add_listener(on_update)
        remove_signal = async_dispatcher_connect(hass, map_signal(self.coordinator), on_update)

        @callback
        def remove() -> None:
            remove_coordinator()
            remove_signal()

        return remove

    async def async_read(self, hass: HomeAssistant, _: MapStore) -> tuple[dict[str, Any], dict[str, Any]] | None:
        cache: EufyCache = hass.data[DOMAIN][DATA_EUFY]
        if (built := await cache.async_get(hass, self.entity_id, map_data_of(self.coordinator))) is None:
            return None
        grid, geometry = built
        live = live_payload(grid, self.coordinator, cache.track(self.coordinator))
        return payload(geometry, room_names(self.coordinator)), live
