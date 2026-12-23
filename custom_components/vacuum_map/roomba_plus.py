"""Maps of the Roomba+ custom integration (johnnyh1975/ha_roomba_plus): iRobot Roomba and Braava robots.

Roomba+ draws its own room map and gives, on that image entity, the outline of each room in vacuum millimetres
(`rooms`) and the three points that place those millimetres on its picture (`calibration_points`); its device tracker
gives the robot's position in the same frame (`map_x_mm` / `map_y_mm`). Nothing is read from the robot or the cloud:
the outlines are drawn on a grid of the Roborock maps' scale (1 px = 50 mm) and go through the same tracing as them, so
the card gets the same rooms, walls and live part whatever the vacuum.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import math
from array import array
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .geometry import MM_PER_PIXEL, OUTSIDE, WALL_BAND, Grid, geometry_payload, vectorize

_LOGGER = logging.getLogger(__name__)

ROOMBA_PLUS = "roomba_plus"
# Entity registry changes that can change which entities a robot is followed by
FOLLOW_CHANGES = {"disabled_by", "entity_id", "device_id"}

# Empty pixels kept around the rooms: the wall band and a pixel of air
MARGIN = WALL_BAND + 2
# Bounds of what is drawn, against a broken attribute: a 50 m × 50 m floor, 100 rooms, 5,000 points in all
MAX_SIDE = 1000
MAX_ROOMS = 100
MAX_TOTAL_POINTS = 5000
# Grid labels are 16-bit: a region id above this is not used as the room's number
MAX_LABEL = 32767
# The path keeps a point when the robot moved at least this far (mm), and at most this many points (the last ones)
PATH_STEP_MM = 50
MAX_PATH = 5000
CLEANING = "cleaning"
DOCKED = "docked"
IDLE = "idle"
# Room map entities: fresh installs have `rooms_map`, upgraded ones `rooms_cleaning_map`; `map` has the same attributes
ROOM_MAP_SUFFIXES = ("_rooms_map", "_rooms_cleaning_map", "_map")


@dataclass
class RoombaRef:
    """The entities of one Roomba+ robot that the map is drawn from."""

    vacuum: str
    rooms_map: str
    tracker: str | None


@dataclass(frozen=True)
class RoomsSource:
    """What a room map is drawn from, read from its attributes: hashable, so that it keys the geometry cache.

    rooms: (region id or None, name, icon or None, outline in mm) of each room, in the order Roomba+ gives them.
    """

    rooms: tuple[tuple[int | None, str, str | None, tuple[tuple[float, float], ...]], ...]
    calibration: tuple[float, ...] | None


def _device_entries(hass: HomeAssistant, entity_id: str) -> list[er.RegistryEntry]:
    registry = er.async_get(hass)
    entry = registry.async_get(entity_id)
    if entry is None or entry.platform != ROOMBA_PLUS or entry.device_id is None:
        return []
    return [
        e
        for e in er.async_entries_for_device(registry, entry.device_id)
        if e.platform == ROOMBA_PLUS and e.disabled_by is None
    ]


def _tracker(entries: list[er.RegistryEntry]) -> str | None:
    return next((e.entity_id for e in entries if e.domain == "device_tracker"), None)


def _mission(entries: list[er.RegistryEntry]) -> str | None:
    """The sensor of the current mission's start: a new value is a new mission."""
    return next((e.entity_id for e in entries if e.translation_key == "mission_start_time"), None)


def roomba_for_entity(hass: HomeAssistant, entity_id: str) -> RoombaRef | None:
    """The room map and tracker of the Roomba+ robot that owns a vacuum entity.

    The room map is the image of the device whose state has rooms, else the one named like a room map (its state may
    not be there yet: the card waits for it).
    """
    if not entity_id.startswith("vacuum."):
        return None
    entries = _device_entries(hass, entity_id)
    maps = []
    for entry in entries:
        if entry.domain != "image":
            continue
        state = hass.states.get(entry.entity_id)
        with_rooms = state is not None and isinstance(state.attributes.get("rooms"), dict)
        suffix = next((i for i, s in enumerate(ROOM_MAP_SUFFIXES) if entry.entity_id.endswith(s)), None)
        if with_rooms or suffix is not None:
            rank = suffix if suffix is not None else len(ROOM_MAP_SUFFIXES)
            maps.append((0 if with_rooms else 1, rank, entry.entity_id))
    if not maps:
        return None
    return RoombaRef(entity_id, min(maps)[2], _tracker(entries))


def roomba_vacuums(hass: HomeAssistant) -> dict[str, tuple[str | None, str | None, str | None]]:
    """Every Roomba+ vacuum, its tracker, its mission start sensor and its room map, from the entity registry."""
    out = {}
    for entry in list(er.async_get(hass).entities.values()):
        if entry.platform == ROOMBA_PLUS and entry.domain == "vacuum" and entry.disabled_by is None:
            entries = _device_entries(hass, entry.entity_id)
            ref = roomba_for_entity(hass, entry.entity_id)
            out[entry.entity_id] = (_tracker(entries), _mission(entries), ref.rooms_map if ref else None)
    return out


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
    if not isinstance(points, (list, tuple)) or len(points) < 3:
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


def _region(room: dict[str, Any]) -> int | None:
    value = room.get("region_id")
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
    else:
        return None
    return number if 0 < number <= MAX_LABEL else None


def read_source(attributes: Any) -> RoomsSource | None:
    """The rooms and calibration of a room map's attributes, copied into plain tuples in the event loop (the state's
    own objects never reach the executor). None without a room to draw."""
    rooms = attributes.get("rooms") if hasattr(attributes, "get") else None
    if not isinstance(rooms, dict):
        return None
    out = []
    budget = MAX_TOTAL_POINTS
    for key, room in list(rooms.items())[:MAX_ROOMS]:
        if not isinstance(room, dict) or not isinstance(outline := room.get("outline"), (list, tuple)):
            continue
        points = tuple(p for p in (_xy(v) for v in list(outline)[:budget]) if p is not None)
        budget -= len(points)
        if len(points) >= 3:
            icon = room.get("icon")
            name = str(room.get("name") or key)
            out.append((_region(room), name, icon if isinstance(icon, str) and icon else None, points))
        if budget <= 0:
            break
    if not out:
        return None
    return RoomsSource(tuple(out), calibration(attributes.get("calibration_points")))


def fill_polygon(labels: array, width: int, height: int, ring: list[tuple[float, float]], label: int) -> None:
    """Label the pixels whose centre is inside a polygon (even-odd), from the rows each edge crosses."""
    rows: dict[int, list[float]] = {}
    count = len(ring)
    for i in range(count):
        (x1, y1), (x2, y2) = ring[i], ring[(i + 1) % count]
        if y1 == y2:
            continue
        low, high = (y1, y2) if y1 < y2 else (y2, y1)
        # Rows whose centre (row + 0.5) is in [low, high)
        for row in range(max(0, math.ceil(low - 0.5)), min(height, math.ceil(high - 0.5))):
            cy = row + 0.5
            rows.setdefault(row, []).append(x1 + (cy - y1) * (x2 - x1) / (y2 - y1))
    for row, crossings in rows.items():
        crossings.sort()
        base = row * width
        for start, end in zip(crossings[0::2], crossings[1::2], strict=False):
            first, last = max(0, math.ceil(start - 0.5)), min(width - 1, math.floor(end - 0.5))
            if first <= last:
                labels[base + first : base + last + 1] = array("h", [label]) * (last - first + 1)


def _numbers(source: RoomsSource) -> list[int]:
    """The number of each room: its Roomba+ region id when every room has a distinct one (stable when rooms are renamed
    or reordered), else its rank."""
    regions = [room[0] for room in source.rooms]
    if all(r is not None for r in regions) and len(set(regions)) == len(regions):
        return [int(r) for r in regions if r is not None]
    return list(range(1, len(source.rooms) + 1))


def build_grid(source: RoomsSource) -> tuple[Grid, dict[int, str], dict[int, str]] | None:
    """The labelled grid of a Roomba+ room map, and the room names and icons by room number."""
    if source.calibration is None:
        # No calibration: the millimetres as they are, y up like the robot's frame
        a, b, c, d, e, f = 1.0, 0.0, 0.0, 0.0, -1.0, 0.0
    else:
        a, b, c, d, e, f = source.calibration
    # Picture pixels to grid pixels: the grid keeps 50 mm a pixel whatever the size of Roomba+'s picture
    scale = 1 / (math.sqrt(abs(a * e - b * d)) * MM_PER_PIXEL)
    a, b, c, d, e, f = (v * scale for v in (a, b, c, d, e, f))
    # Rounded so that a corner on a pixel edge stays on it (no extra row or column from float noise)
    projected = [
        [(round(a * x + b * y + c, 6), round(d * x + e * y + f, 6)) for x, y in room[3]] for room in source.rooms
    ]
    xs = [p[0] for ring in projected for p in ring]
    ys = [p[1] for ring in projected for p in ring]
    left, top = math.floor(min(xs)) - MARGIN, math.floor(min(ys)) - MARGIN
    width, height = math.ceil(max(xs)) - left + MARGIN, math.ceil(max(ys)) - top + MARGIN
    if width > MAX_SIDE or height > MAX_SIDE:
        return None
    labels = array("h", [OUTSIDE]) * (width * height)
    names, icons = {}, {}
    for number, room, ring in zip(_numbers(source), source.rooms, projected, strict=True):
        fill_polygon(labels, width, height, [(x - left, y - top) for x, y in ring], number)
        names[number] = room[1]
        if room[2]:
            icons[number] = room[2]
    digest = hashlib.blake2b(labels.tobytes(), digest_size=8).hexdigest()
    affine = (a, b, c - left, d, e, f - top)
    grid = Grid(width, height, 0, 0, labels, digest, affine=affine, vector=True)  # type: ignore[arg-type]
    return grid, names, icons


def build_map(source: RoomsSource) -> tuple[Grid, dict[str, Any]] | None:
    """The grid and the geometry the card draws (executor). The payload id changes with the rooms, their names or
    icons, so that the card gets the geometry again whenever one of them changes."""
    if (built := build_grid(source)) is None:
        return None
    grid, names, icons = built
    payload = geometry_payload(vectorize(grid), names, icons)
    key = f"{grid.digest}{sorted(names.items())}{sorted(icons.items())}".encode()
    payload["id"] = hashlib.blake2b(key, digest_size=8).hexdigest()
    return grid, payload


def room_at(grid: Grid, x: float, y: float) -> int | None:
    """The room under a point of the grid (pixels), if any."""
    col, row = math.floor(x), math.floor(y)
    if 0 <= col < grid.width and 0 <= row < grid.height and (label := grid.labels[row * grid.width + col]) > 0:
        return label
    return None


def robot_mm(hass: HomeAssistant, tracker: str | None) -> tuple[float, float] | None:
    """Where the robot is, in the map's frame (Roomba+ 4.2.20 and later). A position the robot was asked for
    (`position_source: request`) is placed only when Roomba+ says which frame it is in (`frame`, Roomba+ 4.8.0 and
    later): it is shown when that is the frame of the rooms map (see `live_payload`)."""
    state = hass.states.get(tracker) if tracker else None
    if state is None or (
        state.attributes.get("position_source") == "request"
        and state.attributes.get("frame") not in ("pose", "cloud_map")
    ):
        return None
    x, y = _number(state.attributes.get("map_x_mm")), _number(state.attributes.get("map_y_mm"))
    return (x, y) if x is not None and y is not None else None


class RoombaFollower:
    """Every Roomba+ robot, followed from the setup of the integration: its path and dock, and the geometry of its room
    map, shared by the cards.

    Roomba+ gives the robot's position, not its path: the path is the positions it went through since the mission
    started (a new mission start time, or cleaning again from the dock or idle). The dock is where the robot last stood
    docked (unknown after a restart until it docks again).
    """

    def __init__(self, hass: HomeAssistant, on_entities_changed: Callable[[str], None] | None = None) -> None:
        self._hass = hass
        self._on_entities_changed = on_entities_changed
        self._paths: dict[str, list[float]] = {}
        self._docks: dict[str, tuple[float, float]] = {}
        # The mission and the frame (pose or cloud_map) each path and dock were recorded in; all kept on disk
        self._missions: dict[str, str] = {}
        self._frames: dict[str, str] = {}
        self._dock_frames: dict[str, str] = {}
        self._store: Store = Store(hass, 1, f"{DOMAIN}.roomba_paths")
        self._watched: dict[str, tuple[str | None, ...]] = {}
        self._removers: dict[str, Callable[[], None]] = {}
        self._registry_remover: Callable[[], None] | None = None
        # Per vacuum: the source last drawn and its result; the last calibration seen; robots whose map is not drawn
        self._maps: dict[str, tuple[RoomsSource, tuple[Grid, dict[str, Any]] | None]] = {}
        self._calibrations: dict[str, tuple[float, ...]] = {}
        self._warned: set[str] = set()
        # Per vacuum: the source being drawn and its result to come, awaited by every card that asks meanwhile
        self._pending: dict[str, tuple[RoomsSource, asyncio.Future]] = {}

    def frame(self, vacuum: str) -> str | None:
        return self._frames.get(vacuum)

    def dock_frame(self, vacuum: str) -> str | None:
        return self._dock_frames.get(vacuum)

    async def async_load(self) -> None:
        """The paths and docks kept from before the restart."""
        for vacuum, saved in (await self._store.async_load() or {}).items():
            self._paths[vacuum] = list(saved.get("path") or [])
            if saved.get("dock"):
                self._docks[vacuum] = tuple(saved["dock"])
            for store, key in ((self._missions, "mission"), (self._frames, "frame"), (self._dock_frames, "dock_frame")):
                if saved.get(key):
                    store[vacuum] = saved[key]

    @callback
    def _data(self) -> dict[str, Any]:
        return {
            vacuum: {
                "path": list(path),
                "dock": self._docks.get(vacuum),
                "mission": self._missions.get(vacuum),
                "frame": self._frames.get(vacuum),
                "dock_frame": self._dock_frames.get(vacuum),
            }
            for vacuum, path in self._paths.items()
        }

    def path(self, vacuum: str) -> list[float]:
        return self._paths.get(vacuum, [])

    def dock(self, vacuum: str) -> tuple[float, float] | None:
        return self._docks.get(vacuum)

    @callback
    def start(self) -> None:
        """Follow every Roomba+ vacuum now, and again when the entity registry changes in a way that matters (a robot
        added or removed, a tracker enabled, an entity renamed)."""
        self.refresh()

        @callback
        def _matters(event_data: Any) -> bool:
            entity_id = str(event_data.get("entity_id", ""))
            if not entity_id.startswith(("vacuum.", "device_tracker.", "sensor.", "image.")):
                return False
            action = event_data.get("action")
            if action == "update" and not FOLLOW_CHANGES & set(event_data.get("changes") or {}):
                return False
            # An entity of Roomba+, or one a robot is followed by (a removed entity is no longer in the registry)
            followed = {e for watched in self._watched.values() for e in watched if e}
            if entity_id in followed or event_data.get("old_entity_id") in followed:
                return True
            entry = er.async_get(self._hass).async_get(entity_id)
            return entry is not None and entry.platform == ROOMBA_PLUS

        @callback
        def _registry_updated(event: Event) -> None:
            self.refresh()

        self._registry_remover = self._hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED, _registry_updated, event_filter=_matters
        )

    @callback
    def refresh(self) -> None:
        vacuums = roomba_vacuums(self._hass)
        for vacuum in [v for v in self._watched if v not in vacuums]:
            self.forget(vacuum)
        for vacuum, (tracker, mission, rooms_map) in vacuums.items():
            self.follow(vacuum, tracker, mission, rooms_map)

    @callback
    def ensure(self, vacuum: str) -> None:
        """A card opened on a robot not followed yet (its integration loaded since): follow it, from the registry."""
        if vacuum not in self._watched:
            self.refresh()

    @callback
    def forget(self, vacuum: str) -> None:
        """A robot gone (removed, disabled, renamed): nothing of it is kept."""
        if remove := self._removers.pop(vacuum, None):
            remove()
        for store in (
            self._watched,
            self._paths,
            self._docks,
            self._missions,
            self._maps,
            self._calibrations,
            self._frames,
            self._dock_frames,
        ):
            store.pop(vacuum, None)  # type: ignore[attr-defined]
        self._warned.discard(vacuum)
        if self._on_entities_changed is not None:
            self._on_entities_changed(vacuum)  # its cards subscribe again: to nothing if it is gone

    @callback
    def follow(
        self, vacuum: str, tracker: str | None, mission: str | None = None, rooms_map: str | None = None
    ) -> None:
        """Listen to the vacuum, its tracker and its mission start; again when one of them or its room map changed (and
        the cards following it are told, so that they follow the new entities too)."""
        watched = (vacuum, tracker, mission, rooms_map)
        previous = self._watched.get(vacuum)
        if previous == watched:
            return
        if remove := self._removers.pop(vacuum, None):
            remove()

        @callback
        def _changed(event: Event) -> None:
            self._note(vacuum, event)

        self._watched[vacuum] = watched
        entities = [e for e in watched if e]
        self._removers[vacuum] = async_track_state_change_event(self._hass, entities, _changed)
        self._note(vacuum, None)
        if previous is not None and self._on_entities_changed is not None:
            self._on_entities_changed(vacuum)

    @callback
    def catch_up(self, vacuum: str) -> None:
        """Take the robot's position now (a card about to send it: the path ends where the robot is)."""
        if vacuum in self._watched:
            self._note(vacuum, None)

    def tracker(self, vacuum: str) -> str | None:
        watched = self._watched.get(vacuum)
        return watched[1] if watched else None

    @callback
    def _note(self, vacuum: str, event: Event | None) -> None:
        _, tracker, mission, _ = self._watched.get(vacuum, (vacuum, None, None, None))
        state = self._hass.states.get(vacuum)
        status = state.state if state is not None else None
        path = self._paths.setdefault(vacuum, [])
        mission_state = self._hass.states.get(mission) if mission else None
        started = mission_state.state if mission_state is not None else None
        if started in ("unknown", "unavailable"):
            started = None
        if event is not None and event.data.get("entity_id") == vacuum and not mission:
            old = event.data.get("old_state")
            if status == CLEANING and old is not None and old.state in (DOCKED, IDLE):
                path.clear()  # cleaning again from the dock or idle (a pause or a return to the dock keeps the path)
        if (position := robot_mm(self._hass, tracker)) is None:
            return
        state = self._hass.states.get(tracker)
        frame = (state.attributes.get("frame") if state is not None else None) or "pose"
        if status == DOCKED and (self._docks.get(vacuum) != position or self._dock_frames.get(vacuum) != frame):
            self._docks[vacuum] = position
            self._dock_frames[vacuum] = frame
            self._store.async_delay_save(self._data, 5)
        if status != CLEANING:
            return
        # The last path stays until a new pass gives a position (or the robot's frame changes)
        new_pass = started is not None and self._missions.get(vacuum) not in (None, started)
        if new_pass or (path and self._frames.get(vacuum, frame) != frame):
            path.clear()
        if started is not None:
            self._missions[vacuum] = started
        self._frames[vacuum] = frame
        if path and math.hypot(path[-2] - position[0], path[-1] - position[1]) < PATH_STEP_MM:
            return
        path.extend(position)
        if len(path) > 2 * MAX_PATH:
            del path[: len(path) - 2 * MAX_PATH]
        self._store.async_delay_save(self._data, 5)

    async def async_map(self, vacuum: str, source: RoomsSource) -> tuple[Grid, dict[str, Any]] | None:
        """The grid and geometry of a room map, computed once for every card. Rooms given without calibration points
        use the last calibration seen, so the map keeps its orientation."""
        if source.calibration is not None:
            self._calibrations[vacuum] = source.calibration
        elif (last := self._calibrations.get(vacuum)) is not None:
            source = RoomsSource(source.rooms, last)
        cached = self._maps.get(vacuum)
        if cached is not None and cached[0] == source:
            return cached[1]
        pending = self._pending.get(vacuum)
        if pending is None or pending[0] != source:
            pending = (source, self._hass.async_add_executor_job(build_map, source))
            self._pending[vacuum] = pending
        try:
            result = await pending[1]
        finally:
            if self._pending.get(vacuum) is pending:
                del self._pending[vacuum]
        if vacuum not in self._watched:
            return result  # a robot no longer followed: nothing kept for it
        self._maps[vacuum] = (source, result)
        if result is None and vacuum not in self._warned:
            self._warned.add(vacuum)
            _LOGGER.warning(
                "The room map of %s is not drawn: more than %s m across, or no room left to draw",
                vacuum,
                MAX_SIDE * 50 // 1000,
            )
        elif result is not None:
            self._warned.discard(vacuum)
        return result

    @callback
    def stop(self) -> None:
        for remove in self._removers.values():
            remove()
        self._removers.clear()
        self._watched.clear()
        if self._registry_remover is not None:
            self._registry_remover()
            self._registry_remover = None


def rooms_frame(hass: HomeAssistant, rooms_map: str) -> str:
    """The frame the rooms are drawn in: Roomba+ says it in `frame` (4.8.0 and later), else it is the cloud map's until
    the alignment is done and the robot's own after."""
    state = hass.states.get(rooms_map)
    frame = state.attributes.get("frame") if state is not None else None
    if frame in ("pose", "cloud_map"):
        return frame
    return "pose" if aligned(hass, rooms_map) else "cloud_map"


def aligned(hass: HomeAssistant, rooms_map: str) -> bool:
    """Whether the rooms are in the robot's frame: while Roomba+'s alignment is pending, they are drawn in the frame of
    the iRobot map, where the robot's position means nothing."""
    state = hass.states.get(rooms_map)
    return state is None or state.attributes.get("alignment_pending") is not True


def tracker_room(hass: HomeAssistant, tracker: str | None, source: RoomsSource) -> int | None:
    """The room Roomba+ says the robot is cleaning (its tracker's `room`, during a mission), by name."""
    state = hass.states.get(tracker) if tracker else None
    name = state.attributes.get("room") if state is not None else None
    if not isinstance(name, str) or not name:
        return None
    return next((n for n, room in zip(_numbers(source), source.rooms, strict=True) if room[1] == name), None)


def live_payload(
    hass: HomeAssistant, ref: RoombaRef, grid: Grid, follower: RoombaFollower, source: RoomsSource
) -> dict[str, Any]:
    """The moving part, as for a Roborock map: Roomba+ has no zones, walls or obstacles to give. Nothing is placed
    while the rooms are not aligned with the robot's frame; the current room is the one Roomba+ names, else the one
    under the robot."""

    def point(mm: tuple[float, float] | None) -> dict[str, float] | None:
        if mm is None:
            return None
        x, y = grid.to_image(*mm)
        return {"x": round(x, 1), "y": round(y, 1)}

    tracker = follower.tracker(ref.vacuum) or ref.tracker
    state = hass.states.get(tracker) if tracker else None
    on_rooms = rooms_frame(hass, ref.rooms_map)

    def shown(frame: str | None) -> bool:
        # A point belongs on a picture when both say the same frame; a position with none is the robot's own
        return (frame or "pose") == on_rooms

    robot = point(robot_mm(hass, tracker)) if shown(state.attributes.get("frame") if state else None) else None
    flat: list[float] = []
    mm_path = follower.path(ref.vacuum) if shown(follower.frame(ref.vacuum)) else []
    for i in range(0, len(mm_path) - 1, 2):
        x, y = grid.to_image(mm_path[i], mm_path[i + 1])
        flat.extend((round(x, 1), round(y, 1)))
    return {
        "robot": robot,
        "charger": point(follower.dock(ref.vacuum)) if shown(follower.dock_frame(ref.vacuum)) else None,
        "room": tracker_room(hass, tracker, source) or (room_at(grid, robot["x"], robot["y"]) if robot else None),
        "path": [flat] if len(flat) >= 4 else [],
        "mop_path": [],
        "no_go": [],
        "no_mop": [],
        "virtual_walls": [],
        "obstacles": [],
    }
