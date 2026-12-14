"""Maps of the Dreame Vacuum custom integration (Tasshack/dreame-vacuum).

Dreame Vacuum already fetches and decodes the maps of the robot (its map manager, fed by the cloud while the robot
cleans); this module only reads the decoded map of its coordinator, as the Roborock module does: no extra cloud or
device traffic. A Dreame map is a grid of pixels like a Roborock one — each pixel is a room (segment id), a wall or
floor —, so it goes through the same cleaning and tracing.

What is read, duck typed (no import of the integration), from `hass.data["dreame_vacuum"][entry_id]` (its
coordinator) `.device.status`:
- `current_map`: the live map (robot, path, zones); `map_data_list`: the saved maps (one per floor), each with its
  `map_index` (1, 2…) and `map_name`; `device.get_map(index)` gives a saved map;
- per map (`MapData`): `pixel_type` (numpy array indexed [x, y], y up), `dimensions` (left, top, width, height,
  grid_size; mm), `segments` (room names and types), `robot_position`, `charger_position`, `path`, `no_go_areas`,
  `no_mopping_areas`, `virtual_walls`, `obstacles`, `robot_segment`, `rotation` (the Dreame app's, degrees
  counterclockwise), `docked`; `combined_pixel_type` / `combined_dimensions` when a cleaning frame was merged with its
  saved map (drawn first by Dreame Vacuum's renderer, as here);
- `device.capability.lidar_navigation` / `object_shift`: the offset Dreame Vacuum's renderer gives the objects (robot,
  path, zones) against the pixels.
"""

from __future__ import annotations

import hashlib
import logging
import math
from array import array
from dataclasses import dataclass
from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .geometry import FLOOR, MM_PER_PIXEL, OUTSIDE, WALL, Geometry, Grid, geometry_payload, vectorize
from .roomba_plus import room_at

_LOGGER = logging.getLogger(__name__)

DREAME = "dreame_vacuum"
# A map larger than this (pixels of 50 mm on a side: 100 m) is not drawn, against a broken map
MAX_SIDE = 2000

# Pixel values of Dreame Vacuum's `pixel_type` (MapPixelType and the decoder): 1-99 a room (segment id), 100 + id the
# wall of a room, 200-231 pixels its renderer leaves out, 251 / 255 walls, 249 / 250 / 252-254 floor that belongs to no
# room; anything else (0, the Wi-Fi map values) is outside.
DREAME_WALLS = {251, 255}
DREAME_FLOORS = {249, 250, 252, 253, 254}


def _label(value: int) -> int:
    if 0 < value < 100:
        return value
    if 100 < value < 200 or value in DREAME_WALLS:
        return WALL
    if value in DREAME_FLOORS:
        return FLOOR
    return OUTSIDE


_LABELS = [_label(value) for value in range(256)]


@dataclass(frozen=True)
class DreamePixels:
    """A copy of a map's pixels, made in the event loop: `data` is `pixel_type` in its own order ([x, y]: index
    x × height + y, y up), the dimensions in mm; `shift`: how far Dreame Vacuum's renderer moves the objects (robot,
    path, zones) left and down against the pixels, in mm."""

    data: bytes
    width: int
    height: int
    grid_size: int
    left: float
    top: float
    shift: tuple[float, float] = (0.0, 0.0)


def coordinator_for_entity(hass: HomeAssistant, entity_id: str) -> Any | None:
    """The Dreame Vacuum coordinator of the entry that owns a vacuum entity."""
    if not entity_id.startswith("vacuum."):
        return None
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None or entry.platform != DREAME or entry.config_entry_id is None:
        return None
    config_entry = hass.config_entries.async_get_entry(entry.config_entry_id)
    if config_entry is None or config_entry.state is not ConfigEntryState.LOADED:
        return None
    return (hass.data.get(DREAME) or {}).get(entry.config_entry_id)


def dreame_vacuums(hass: HomeAssistant) -> list[str]:
    """Every Dreame Vacuum vacuum entity, from the entity registry."""
    return [
        e.entity_id
        for e in list(er.async_get(hass).entities.values())
        if e.platform == DREAME and e.domain == "vacuum" and e.disabled_by is None
    ]


def _status(coordinator: Any) -> Any | None:
    device = getattr(coordinator, "device", None)
    return getattr(device, "status", None) if device is not None else None


def current_map_flag(coordinator: Any) -> int:
    """The number of the map the robot is on: its saved map's index (1, 2…), 0 for a map not saved yet."""
    current = getattr(_status(coordinator), "current_map", None)
    index = getattr(current, "map_index", None)
    return index if isinstance(index, int) and index > 0 else 0


def list_maps(coordinator: Any) -> list[dict[str, Any]]:
    """The saved maps, by index; the map the robot is on when it has none saved yet."""
    current = current_map_flag(coordinator)
    maps = []
    for map_data in list((getattr(_status(coordinator), "map_data_list", None) or {}).values()):
        index = getattr(map_data, "map_index", None)
        if isinstance(index, int) and index > 0:
            name = getattr(map_data, "map_name", None) or getattr(map_data, "custom_name", None) or f"Map {index}"
            maps.append({"map": index, "name": str(name), "current": index == current})
    maps.sort(key=lambda item: (not item["current"], item["map"]))
    return maps or [{"map": 0, "name": "", "current": True}]


def map_for(coordinator: Any, map_flag: int | None) -> tuple[Any | None, bool]:
    """The map to draw and whether it is the live one (the robot, its path): the map the robot is on, or a saved
    one."""
    status = _status(coordinator)
    if status is None:
        return None, False
    if map_flag is None or map_flag == current_map_flag(coordinator):
        return getattr(status, "current_map", None), True
    device = getattr(coordinator, "device", None)
    get_map = getattr(device, "get_map", None)
    return (get_map(map_flag) if callable(get_map) else None), False


def docked(coordinator: Any) -> bool:
    """Whether the robot is on its dock."""
    return getattr(_status(coordinator), "docked", False) is True


def located(coordinator: Any) -> bool:
    """Whether the robot knows where it is on its map (not relocating): Dreame Vacuum's own condition to place it."""
    return getattr(_status(coordinator), "located", True) is not False


def pixel_source(map_data: Any) -> tuple[Any, Any] | None:
    """The pixels and dimensions Dreame Vacuum's renderer draws: the cleaning frame merged with its saved map
    (`combined_*`, set even on a frame without pixels of its own), else the map's own pixels."""
    combined = getattr(map_data, "combined_pixel_type", None)
    combined_dimensions = getattr(map_data, "combined_dimensions", None)
    if combined is not None and combined_dimensions is not None:
        return combined, combined_dimensions
    pixels = getattr(map_data, "pixel_type", None)
    dimensions = getattr(map_data, "dimensions", None)
    if pixels is None or dimensions is None or getattr(map_data, "empty_map", False):
        return None
    return pixels, dimensions


def dreame_rotation(map_data: Any) -> int:
    """The rotation set in the Dreame app (degrees, counterclockwise), 0 when unknown."""
    rotation = getattr(map_data, "rotation", None)
    return rotation if rotation in (0, 90, 180, 270) else 0


def card_rotation(map_data: Any) -> int:
    """The Dreame app's rotation as the card's `rotation` (degrees, clockwise)."""
    return (360 - dreame_rotation(map_data)) % 360


def object_shift(coordinator: Any, map_data: Any, grid_size: int) -> tuple[float, float]:
    """The offset Dreame Vacuum's renderer gives the objects of a lidar robot's map against its pixels, in mm (left,
    down): a whole pixel on the axes its rotation shifts for the robots with `object_shift`, half a pixel otherwise."""
    capability = getattr(getattr(coordinator, "device", None), "capability", None)
    if getattr(capability, "lidar_navigation", False) is not True:
        return (0.0, 0.0)
    if getattr(capability, "object_shift", False) is True:
        rotation = dreame_rotation(map_data)
        return (float(grid_size) if rotation in (0, 90) else 0.0, float(grid_size) if rotation in (0, 270) else 0.0)
    half = float(int(grid_size / 2))
    return (half, half)


def _copy_pixels(pixels: Any, dimensions: Any, shift: tuple[float, float] = (0.0, 0.0)) -> DreamePixels | None:
    try:
        width, height = int(dimensions.width), int(dimensions.height)
        grid_size = int(dimensions.grid_size)
        left, top = float(dimensions.left), float(dimensions.top)
        shape = tuple(pixels.shape)
        data = pixels.tobytes()
    except (AttributeError, TypeError, ValueError):
        return None
    if shape[:2] != (width, height) or len(data) != width * height or width <= 0 or height <= 0 or grid_size <= 0:
        return None
    return DreamePixels(data, width, height, grid_size, left, top, shift)


def read_pixels(map_data: Any, shift: tuple[float, float] = (0.0, 0.0)) -> DreamePixels | None:
    """A copy of the pixels of a map (event loop: the map manager replaces them from its own thread)."""
    if (source := pixel_source(map_data)) is None:
        return None
    return _copy_pixels(*source, shift)


def build_grid(pixels: DreamePixels) -> Grid | None:
    """The labelled grid, rows top-down at 50 mm a pixel like the Roborock maps (a map of another grid size is
    resampled), so that the same cleaning and tracing apply."""
    scale = pixels.grid_size / MM_PER_PIXEL
    width, height = max(1, round(pixels.width * scale)), max(1, round(pixels.height * scale))
    if width > MAX_SIDE or height > MAX_SIDE:
        return None
    src_w, src_h, data, table = pixels.width, pixels.height, pixels.data, _LABELS
    xs = [min(src_w - 1, int((x + 0.5) / scale)) for x in range(width)]
    labels = [0] * (width * height)
    for row in range(height):
        # Rows top-down; Dreame's y goes up
        y = min(src_h - 1, int((height - 1 - row + 0.5) / scale))
        column = data[y::src_h] if scale == 1 else bytes(data[x * src_h + y] for x in xs)
        labels[row * width : (row + 1) * width] = [table[value] for value in column]
    digest = hashlib.blake2b(array("b", labels).tobytes(), digest_size=8).hexdigest()
    # Vacuum mm to grid pixels: x from the left of the map, y down from its top row; the objects moved as Dreame
    # Vacuum's renderer moves them
    unit = 1 / MM_PER_PIXEL
    left, top = pixels.left - pixels.shift[0], pixels.top - pixels.shift[1]
    affine = (unit, 0.0, -left * unit, 0.0, -unit, height + top * unit)
    return Grid(width, height, 0, 0, labels, digest, affine=affine)


def build_map(pixels: DreamePixels, previous: tuple[Grid, Geometry] | None = None) -> tuple[Grid, Geometry] | None:
    """The grid and its geometry (executor); the previous geometry is kept when the rooms and walls did not change."""
    if (grid := build_grid(pixels)) is None:
        return None
    if previous is not None and previous[0].digest == grid.digest:
        return grid, previous[1]
    return grid, vectorize(grid)


def room_names(map_data: Any) -> tuple[dict[int, str], dict[int, str]]:
    """Room names (the Dreame app's, or of the room type) and icons (of the room type, when it has one) by segment
    id."""
    names, icons = {}, {}
    for key, segment in list((getattr(map_data, "segments", None) or {}).items()):
        try:
            number = int(key)
        except (TypeError, ValueError):
            continue
        if name := getattr(segment, "name", None):
            names[number] = str(name)
        icon = getattr(segment, "icon", None)
        if getattr(segment, "type", 0) and isinstance(icon, str) and icon.startswith("mdi:"):
            icons[number] = icon
    return names, icons


def geometry_id(geometry: Geometry, names: dict[int, str], icons: dict[int, str], rotation: int = 0) -> str:
    """The id of the geometry the card draws: it changes with the rooms, their names or icons and the rotation."""
    key = f"{geometry.digest}{sorted(names.items())}{sorted(icons.items())}{rotation}".encode()
    return hashlib.blake2b(key, digest_size=8).hexdigest()


def payload(geometry: Geometry, names: dict[int, str], icons: dict[int, str], rotation: int = 0) -> dict[str, Any]:
    """The geometry the card draws, with the Dreame app's rotation (the card's `rotation` option wins over it)."""
    out = geometry_payload(geometry, names, icons)
    out["id"] = geometry_id(geometry, names, icons, rotation)
    out["rotation"] = rotation
    return out


@dataclass
class _Cached:
    source: Any
    stamp: tuple
    digest: str
    result: tuple[Grid, Geometry] | None


class DreameCache:
    """Grid and geometry per map, rebuilt only when its pixels change: a new pixel array of the same content (the map
    manager makes one on every map frame) is recognized by its digest, the robot moving changes nothing."""

    def __init__(self) -> None:
        self._cache: dict[tuple[str, int], _Cached] = {}
        self._warned: set[tuple[str, int]] = set()

    def clear(self) -> None:
        """Forget every map (Dreame Vacuum unloads: its maps go with it)."""
        self._cache.clear()
        self._warned.clear()

    async def async_get(
        self, hass: HomeAssistant, key: tuple[str, int], map_data: Any, coordinator: Any = None
    ) -> tuple[Grid, Geometry] | None:
        if (source := pixel_source(map_data)) is None:
            return None
        pixels_object, dimensions = source
        shift = object_shift(coordinator, map_data, getattr(dimensions, "grid_size", 0) or 0)
        names = ("left", "top", "width", "height", "grid_size")
        stamp = (*(getattr(dimensions, name, None) for name in names), shift)
        cached = self._cache.get(key)
        if cached is not None and cached.source is pixels_object and cached.stamp == stamp:
            return cached.result
        if (pixels := _copy_pixels(pixels_object, dimensions, shift)) is None:
            return None
        digest = hashlib.blake2b(pixels.data, digest_size=16).hexdigest()
        if cached is not None and cached.digest == digest and cached.stamp == stamp:
            cached.source = pixels_object
            return cached.result
        previous = cached.result if cached else None
        result = await hass.async_add_executor_job(build_map, pixels, previous)
        self._cache[key] = _Cached(pixels_object, stamp, digest, result)
        if result is None and key not in self._warned:
            self._warned.add(key)
            _LOGGER.warning("A Dreame map is not drawn: more than %s m across", MAX_SIDE * MM_PER_PIXEL // 1000)
        return result


def _xy(point: Any) -> tuple[float, float] | None:
    try:
        x, y = float(point.x), float(point.y)
    except (AttributeError, TypeError, ValueError):
        return None
    return (x, y) if math.isfinite(x) and math.isfinite(y) else None


# Dreame Vacuum's "no position" in a map frame
NO_POSITION = 32767


def _point(grid: Grid, point: Any) -> dict[str, float] | None:
    if point is None or (mm := _xy(point)) is None or mm == (NO_POSITION, NO_POSITION):
        return None
    if getattr(point, "a", None) == NO_POSITION:
        return None
    x, y = grid.to_image(*mm)
    out = {"x": round(x, 1), "y": round(y, 1)}
    if isinstance(angle := getattr(point, "a", None), (int, float)) and math.isfinite(angle):
        out["a"] = angle
    return out


def _paths(grid: Grid, path: Any) -> tuple[list[list[float]], list[list[float]]]:
    """The vacuum and mop lines of the path, split as Dreame Vacuum's renderer does: a point of type S (sweep),
    W (sweep and mop) or M (mop) starts a line of that kind, L points carry it on."""
    sweep: list[list[float]] = []
    mop: list[list[float]] = []
    current_sweep: list[float] = []
    current_mop: list[float] = []
    kind = ""
    for point in list(path or []):
        if (mm := _xy(point)) is None:
            continue
        x, y = grid.to_image(*mm)
        xy = (round(x, 1), round(y, 1))
        point_type = str(getattr(getattr(point, "path_type", None), "value", getattr(point, "path_type", "")))
        if point_type != "L":
            for line, out in ((current_sweep, sweep), (current_mop, mop)):
                if len(line) >= 4:
                    out.append(line)
            kind = point_type
            current_sweep, current_mop = [], []
        if kind in ("S", "W"):
            current_sweep.extend(xy)
        if kind in ("M", "W"):
            current_mop.extend(xy)
    for line, out in ((current_sweep, sweep), (current_mop, mop)):
        if len(line) >= 4:
            out.append(line)
    return sweep, mop


def _areas(grid: Grid, areas: Any) -> list[list[float]]:
    """Zones as four corners; a zone with an angle is turned around its centre as Dreame Vacuum draws it."""
    out = []
    for area in list(areas or []):
        try:
            corners = [(float(getattr(area, f"x{i}")), float(getattr(area, f"y{i}"))) for i in range(4)]
        except (AttributeError, TypeError, ValueError):
            continue
        if angle := getattr(area, "angle", None):
            theta = -float(angle) * math.pi / 180
            cos, sin = math.cos(theta), math.sin(theta)
            cx, cy = sum(x for x, _ in corners) / 4, sum(y for _, y in corners) / 4
            corners = [
                ((x - cx) * cos + (y - cy) * sin + cx, -(x - cx) * sin + (y - cy) * cos + cy) for x, y in corners
            ]
        out.append([round(v, 1) for x, y in corners for v in grid.to_image(x, y)])
    return out


def _lines(grid: Grid, lines: Any) -> list[list[float]]:
    out = []
    for line in list(lines or []):
        try:
            ends = ((float(line.x0), float(line.y0)), (float(line.x1), float(line.y1)))
        except (AttributeError, TypeError, ValueError):
            continue
        out.append([round(v, 1) for x, y in ends for v in grid.to_image(x, y)])
    return out


def _obstacles(grid: Grid, obstacles: Any) -> list[dict[str, Any]]:
    out = []
    values = obstacles.values() if isinstance(obstacles, dict) else obstacles or []
    for obstacle in list(values):
        # A blocked room is not an obstacle on the floor (every other one has the segment id of its room too)
        if getattr(getattr(obstacle, "type", None), "name", None) == "BLOCKED_ROOM" or (mm := _xy(obstacle)) is None:
            continue
        x, y = grid.to_image(*mm)
        kind = getattr(getattr(obstacle, "type", None), "name", None)
        out.append({"x": round(x, 1), "y": round(y, 1), "type": kind.replace("_", " ").title() if kind else None})
    return out


def live_payload(grid: Grid, map_data: Any, live: bool, placed: bool, docked: bool = False) -> dict[str, Any]:
    """The moving part, as for a Roborock map. The robot and its path only on the live map, and only once the robot
    knows where it is on it (`placed`); a docked robot whose frame has no position is drawn on its dock, as Dreame
    Vacuum's renderer does. The dock is the one that goes with the pixels drawn (not the optimized map's)."""
    charger = _point(grid, getattr(map_data, "charger_position", None))
    robot = _point(grid, getattr(map_data, "robot_position", None)) if live and placed else None
    if robot is None and live and placed and charger is not None and (docked or getattr(map_data, "docked", False)):
        robot = dict(charger)
    sweep, mop = _paths(grid, getattr(map_data, "path", None)) if live and placed else ([], [])
    room = getattr(map_data, "robot_segment", None) if robot else None
    if not isinstance(room, int) or room <= 0:
        room = room_at(grid, robot["x"], robot["y"]) if robot else None
    return {
        "robot": robot,
        "charger": charger,
        "room": room,
        "path": sweep,
        "mop_path": mop,
        "no_go": _areas(grid, getattr(map_data, "no_go_areas", None)),
        "no_mop": _areas(grid, getattr(map_data, "no_mopping_areas", None)),
        "virtual_walls": _lines(grid, getattr(map_data, "virtual_walls", None)),
        "obstacles": _obstacles(grid, getattr(map_data, "obstacles", None)),
    }
