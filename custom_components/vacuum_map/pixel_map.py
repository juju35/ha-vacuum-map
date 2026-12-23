"""What the maps made of pixels have in common, whatever the integration they come from: a labelled grid built from the
pixels of its map, rooms numbered as that integration does, and a store that builds a map again only when it changed.

A reader follows the map of one vacuum for one card (see `MapReader`): what it is read from is in the module of each
integration (eufy.py, narwal.py, valetudo.py, ecovacs.py).
"""

from __future__ import annotations

import hashlib
import logging
from array import array
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from homeassistant.core import HomeAssistant

from .geometry import FLOOR, MM_PER_PIXEL, Geometry, Grid, geometry_payload, trace

_LOGGER = logging.getLogger(__name__)

# A map larger than this (pixels of 50 mm on a side: 100 m) is not drawn, against a broken map
MAX_SIDE = 2000
# A decompressed map larger than this is not read
MAX_BYTES = 64 * 1024 * 1024


@dataclass
class BuiltMap:
    """A map ready to draw. A grid holds labels from 1, 0 being the outside: `rooms` gives the integration's own number
    of each label. `extra`: what else was read with it."""

    grid: Grid
    geometry: Geometry
    rooms: dict[int, int] = field(default_factory=dict)
    names: dict[int, str] = field(default_factory=dict)
    extra: Any = None


class MapReader(Protocol):
    """The map of a vacuum, as one card follows it."""

    platform: str

    async def async_read(self, hass: HomeAssistant, store: MapStore) -> tuple[dict[str, Any], dict[str, Any]] | None:
        """The geometry and the live part; None when there is nothing (new) to draw."""

    def follow(self, hass: HomeAssistant, on_update: Callable[[], None]) -> Callable[[], None]:
        """Call `on_update` when the map or the robot's position may have changed, until the returned function is."""


def number_rooms(ids: Iterable[int]) -> dict[int, int]:
    """The room of each label, in order."""
    return dict(enumerate(sorted(set(ids)), start=1))


def fits(width: int, height: int, pixel_mm: float) -> bool:
    """Whether a map can be drawn, before anything of its size is made: neither empty nor more than 100 m across."""
    side = MAX_SIDE * MM_PER_PIXEL
    return width > 0 and height > 0 and 0 < width * pixel_mm <= side and height * pixel_mm <= side


def pixel_grid(labels: Sequence[int], width: int, height: int, pixel_mm: float, vector: bool = False) -> Grid | None:
    """The grid of labels given rows top-down, at 50 mm a pixel like the Roborock maps (resampled when its pixels have
    another size), so that the same cleaning and tracing apply. Its `to_image` takes positions in pixels of the map
    given, from its top left corner. Without any room (a first clean), the whole floor is one."""
    if not fits(width, height, pixel_mm) or len(labels) < width * height:
        return None
    scale = pixel_mm / MM_PER_PIXEL
    out_w, out_h = max(1, round(width * scale)), max(1, round(height * scale))
    if scale == 1:
        out = list(labels[: width * height])
    else:
        columns = [min(width - 1, int((x + 0.5) / scale)) for x in range(out_w)]
        out = []
        for row in range(out_h):
            base = min(height - 1, int((row + 0.5) / scale)) * width
            out.extend(labels[base + x] for x in columns)
    if max(out) <= 0:
        out = [1 if label == FLOOR else label for label in out]
    digest = hashlib.blake2b(array("h", out).tobytes(), digest_size=8).hexdigest()
    return Grid(out_w, out_h, 0, 0, out, digest, affine=(scale, 0.0, 0.0, 0.0, scale, 0.0), vector=vector)


def built_map(
    grid: Grid | None, previous: BuiltMap | None, rooms: dict[int, int], names: dict[int, str], extra: Any = None
) -> BuiltMap | None:
    """Trace a grid, unless it is the one already traced (executor)."""
    traced = trace(grid, (previous.grid, previous.geometry) if previous else None)
    return BuiltMap(*traced, rooms, names, extra) if traced else None


def payload(built: BuiltMap, rotation: int = 0) -> dict[str, Any]:
    """The geometry the card draws, its rooms by the integration's own number; its id changes with the rooms, their
    names or the rotation (degrees, clockwise; the card's `rotation` option wins over it)."""
    numbers = {label: built.rooms.get(label, label) for label in built.geometry.rooms}
    names = {label: built.names.get(number) or f"Room {number}" for label, number in numbers.items()}
    out = geometry_payload(built.geometry, names)
    for room in out["rooms"]:
        room["id"] = numbers[room["id"]]
    key = f"{built.geometry.digest}{sorted(numbers.items())}{sorted(names.items())}{rotation}".encode()
    out["id"] = hashlib.blake2b(key, digest_size=8).hexdigest()
    out["rotation"] = rotation
    return out


def room_number(built: BuiltMap, robot: dict[str, float] | None) -> int | None:
    """The room the robot is in."""
    if robot is None:
        return None
    grid, column, row = built.grid, int(robot["x"]), int(robot["y"])
    if not (0 <= column < grid.width and 0 <= row < grid.height):
        return None
    label = grid.labels[row * grid.width + column]
    return built.rooms.get(label, label) if label > 0 else None


def image_point(grid: Grid, x: float, y: float) -> tuple[float, float]:
    x, y = grid.to_image(x, y)
    return round(x, 1), round(y, 1)


def image_line(grid: Grid, points: Iterable[tuple[float, float]]) -> list[float]:
    return [value for point in points for value in image_point(grid, *point)]


def live_part(built: BuiltMap, robot: dict[str, float] | None, **parts: Any) -> dict[str, Any]:
    """The moving part, as for a Roborock map."""
    return {
        "robot": robot,
        "charger": None,
        "room": room_number(built, robot),
        "path": [],
        "mop_path": [],
        "no_go": [],
        "no_mop": [],
        "virtual_walls": [],
        "obstacles": [],
        **parts,
    }


class MapStore:
    """The last map of each vacuum, built again only when what it is drawn from changed."""

    def __init__(self) -> None:
        self._maps: dict[str, tuple[Any, BuiltMap | None]] = {}
        self._warned: set[str] = set()

    def forget(self, platform: str) -> None:
        """Forget the maps of an integration (it unloads: its maps go with it)."""
        for key in [key for key in self._maps if key.startswith(f"{platform}:")]:
            del self._maps[key]

    async def async_get(
        self,
        hass: HomeAssistant,
        key: str,
        source: Any,
        build: Callable[[Any, BuiltMap | None], BuiltMap | None],
    ) -> BuiltMap | None:
        known = self._maps.get(key)
        if known is not None and known[0] == source:
            return known[1]
        try:
            built = await hass.async_add_executor_job(build, source, known[1] if known else None)
        except Exception:  # noqa: BLE001 - what another integration or a robot sent: a broken map is not drawn
            _LOGGER.debug("Could not read the map of %s", key, exc_info=True)
            built = None
        self._maps[key] = (source, built)
        if built is None and key not in self._warned:
            self._warned.add(key)
            _LOGGER.warning("The map of %s cannot be drawn: broken, or too large", key)
        return built
