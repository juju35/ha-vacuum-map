"""Maps of the official Ecovacs integration (deebot-client).

The integration already receives the map of the robot and draws it as an SVG, the picture of its map image. The library
keeps the decoded map to itself, so this module reads that SVG and the last events of the robot (duck typed, no import
of the library), from `entry.runtime_data.devices`: no extra traffic. The map image has to be enabled: the integration
only asks for the map while something follows it.

Robots send their map in one of two ways:
- pixels of 50 mm: the `image` of the SVG, an indexed PNG (1 floor, 2 wall, 3 carpet, 4 not scanned, 5 possible
  obstacle, 6 and over a room, by one of 6 colours only); its rooms are the outlines of `RoomsEvent` (mm);
- outlines (`MapInfoEvent`: compressed JSON; « 1 » the outline of the home, « 2 » the rooms: id;x,y;x,y… in mm), the
  names being those of `RoomsEvent`.
The SVG then has the path (`path` with a `transform`), the virtual walls and zones (classes `v` and `m`), the robot and
its dock (`use` of `#d` and `#c`), in pixels of 50 mm, y down, turned by the angle set in the Ecovacs app. The map is
kept unturned here, that angle goes with it to the card.
"""

from __future__ import annotations

import base64
import io
import json
import logging
import math
import re
import sys
from array import array
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any
from xml.etree import ElementTree

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event

from .geometry import FLOOR, MM_PER_PIXEL, OUTSIDE, WALL
from .pixel_map import (
    MAX_SIDE,
    BuiltMap,
    MapStore,
    built_map,
    image_line,
    image_point,
    live_part,
    number_rooms,
    payload,
    pixel_grid,
)
from .roomba_plus import fill_polygon

_LOGGER = logging.getLogger(__name__)

ECOVACS = "ecovacs"
PIXEL_WALL = 2
PIXEL_FLOORS = {1, 3, 5}
# Around a map drawn from outlines, for its walls
MARGIN = 4
Point = tuple[float, float]


def map_image(hass: HomeAssistant, entity_id: str) -> tuple[er.RegistryEntry, str] | None:
    """The vacuum's registry entry and the image that has its map."""
    registry = er.async_get(hass)
    entry = registry.async_get(entity_id)
    if entry is None or entry.platform != ECOVACS or entry.domain != "vacuum" or entry.device_id is None:
        return None
    images = [
        e.entity_id
        for e in er.async_entries_for_device(registry, entry.device_id)
        if e.platform == ECOVACS and e.domain == "image" and e.translation_key == "map"
    ]
    return (entry, images[0]) if images else None


def _device(hass: HomeAssistant, entry: er.RegistryEntry) -> Any | None:
    """The deebot-client device of a vacuum."""
    config_entry = hass.config_entries.async_get_entry(entry.config_entry_id or "")
    if config_entry is None or config_entry.state is not ConfigEntryState.LOADED:
        return None
    device = dr.async_get(hass).async_get(entry.device_id or "")
    ids = {identifier[1] for identifier in device.identifiers if identifier[0] == ECOVACS} if device else set()
    for candidate in list(getattr(getattr(config_entry, "runtime_data", None), "devices", None) or []):
        if (getattr(candidate, "device_info", None) or {}).get("did") in ids:
            return candidate
    return None


def _last_event(device: Any, name: str) -> Any | None:
    """The last event of a kind. Its class is taken from the library as the integration loaded it."""
    for module in ("deebot_client.events.map", "deebot_client.events"):
        if (kind := getattr(sys.modules.get(module), name, None)) is not None:
            return device.events.get_last_event(kind)
    return None


@dataclass(frozen=True)
class EcovacsSource:
    """What a map is drawn from, compared as a whole."""

    svg: str
    # The outlines of the rooms and the home, decompressed
    info: bytes
    # id, name, outline (mm)
    rooms: tuple[tuple[int, str, str], ...]
    angle: int


def read_source(device: Any) -> EcovacsSource | None:
    """The map of a robot (executor: the library draws the SVG when it changed)."""
    try:
        svg = device.map.get_svg_map()
        rooms = getattr(_last_event(device, "RoomsEvent"), "rooms", None) or []
        cached = getattr(_last_event(device, "CachedMapInfoEvent"), "maps", None) or []
        angle = next((int(item.angle) for item in cached if item.using), 0)
        packed = getattr(_last_event(device, "MapInfoEvent"), "info", None)
        unpack = getattr(sys.modules.get("deebot_client.rs.util"), "decompress_base64_data", None)
        return (
            EcovacsSource(
                svg=svg,
                info=bytes(unpack(packed)) if packed and unpack else b"",
                rooms=tuple(sorted((int(r.id), str(r.name or ""), str(r.coordinates or "")) for r in rooms)),
                angle=angle if angle in (0, 90, 180, 270) else 0,
            )
            if svg
            else None
        )
    except Exception:  # noqa: BLE001 - the library's own objects: none of its changes may break the card
        _LOGGER.debug("Could not read an Ecovacs map", exc_info=True)
        return None


def unnamed(source: EcovacsSource) -> bytes:
    """What a map is drawn from, for the diagnostics: without the names of its rooms."""
    rooms = [(number, outline) for number, _, outline in source.rooms]
    return json.dumps({"svg": source.svg, "info": source.info.decode(errors="replace"), "rooms": rooms}).encode()


def unturn(x: float, y: float, angle: int) -> Point:
    """A point of the SVG, as before it was turned (clockwise) by the angle of the Ecovacs app."""
    if angle == 90:
        return y, -x
    if angle == 180:
        return -x, -y
    if angle == 270:
        return -y, x
    return x, y


def _pairs(text: str) -> list[Point]:
    """The points of « x,y;x,y… » in mm, in pixels of 50 mm, y down. Any part that is no point is left out."""
    points = []
    for part in text.split(";"):
        values = part.split(",")
        try:
            points.append((float(values[0]) / MM_PER_PIXEL, -float(values[1]) / MM_PER_PIXEL))
        except (IndexError, ValueError):
            continue
    return points


TOKEN = re.compile(r"[A-Za-z]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?")
ARGUMENTS = {"m": 2, "l": 2, "h": 1, "v": 1}


def path_lines(d: str) -> list[list[Point]]:
    """The lines of an SVG path of straight segments (the only ones the library writes)."""
    lines: list[list[Point]] = []
    tokens = TOKEN.findall(d)
    x = y = 0.0
    command = ""
    position = 0
    while position < len(tokens):
        if tokens[position].isalpha():
            command = tokens[position]
            position += 1
            if command in "Zz" and lines:
                x, y = lines[-1][0]
            continue
        count = ARGUMENTS.get(command.lower())
        values = [float(v) for v in tokens[position : position + (count or 1)] if not v.isalpha()]
        if count is None or len(values) < count:
            break
        position += count
        relative = command.islower()
        if command in "Hh":
            x = values[0] + (x if relative else 0)
        elif command in "Vv":
            y = values[0] + (y if relative else 0)
        else:
            x, y = values[0] + (x if relative else 0), values[1] + (y if relative else 0)
        if command in "Mm":
            lines.append([(x, y)])
            command = "l" if relative else "L"
        elif lines:
            lines[-1].append((x, y))
    return lines


def _tag(element: ElementTree.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


@dataclass
class Drawing:
    """What the SVG has besides the rooms, unturned, in pixels of 50 mm from the robot's origin, y down."""

    image: tuple[float, float, bytes] | None
    robot: Point | None
    charger: Point | None
    path: list[list[Point]]
    walls: list[list[Point]]
    zones: list[tuple[str, list[Point]]]


def read_drawing(svg: str, angle: int) -> Drawing | None:
    try:
        root = ElementTree.fromstring(svg)
    except ElementTree.ParseError:
        return None
    drawing = Drawing(None, None, None, [], [], [])

    def lines(element: ElementTree.Element, sx: float = 1, sy: float = 1) -> list[list[Point]]:
        return [[unturn(x * sx, y * sy, angle) for x, y in line] for line in path_lines(element.get("d", ""))]

    # Not the ones of `defs`: the robot's own icon has paths
    for element in root:
        tag = _tag(element)
        href = element.get("href") or ""
        if tag == "image" and ";base64," in href:
            # The pixels are never turned
            corner = (float(element.get("x", 0)), float(element.get("y", 0)))
            drawing.image = (*corner, base64.b64decode(href.split(";base64,", 1)[1]))
        elif tag == "path" and element.get("transform"):
            drawing.path = [line for line in lines(element, 0.2, -0.2) if len(line) > 1]
        elif tag == "use" and href in ("#d", "#c"):
            point = unturn(float(element.get("x", 0)), float(element.get("y", 0)), angle)
            if href == "#d":
                drawing.robot = point
            else:
                drawing.charger = point
        elif tag == "g":
            for child in element:
                kind = child.get("class")
                if kind not in ("v", "m"):
                    continue
                for line in lines(child):
                    if len(line) == 2:
                        drawing.walls.append(line)
                    elif len(line) > 2:
                        drawing.zones.append((kind, line))
    return drawing


def _outlines(info: bytes) -> tuple[list[tuple[int, list[Point]]], list[list[Point]]]:
    """The rooms (id, outline) and the outlines of the home of a `MapInfoEvent`."""
    rooms, home = [], []
    try:
        layers = json.loads(info) if info else []
    except ValueError:
        return [], []
    for layer in layers if isinstance(layers, list) else []:
        if not isinstance(layer, list) or not layer or str(layer[0]) not in ("1", "2"):
            continue
        for entry in layer[1:]:
            number, _, rest = str(entry).partition(";")
            if len(points := _pairs(rest)) < 3:
                continue
            if str(layer[0]) == "1":
                home.append(points)
            elif number.isdigit():
                rooms.append((int(number), points))
    return rooms, home


def _filled(
    shapes: Iterable[tuple[int, list[Point]]], left: float, top: float, width: int, height: int, base: int = OUTSIDE
) -> array:
    labels = array("h", [base]) * (width * height)
    for label, points in shapes:
        fill_polygon(labels, width, height, [(x - left, y - top) for x, y in points], label)
    return labels


def build(source: EcovacsSource, previous: BuiltMap | None = None) -> BuiltMap | None:
    """The map of an Ecovacs robot (executor). `extra`: what else the SVG has, and the corner of the map."""
    if (drawing := read_drawing(source.svg, source.angle)) is None:
        return None
    outlined, home = _outlines(source.info)
    vector = bool(outlined or home) and drawing.image is None
    if not vector:
        if drawing.image is None:
            return None
        outlined = [(number, points) for number, _, text in source.rooms if len(points := _pairs(text)) > 2]
    rooms = number_rooms(number for number, _ in outlined)
    label_of = {number: label for label, number in rooms.items()}
    shapes = [(label_of[number], points) for number, points in outlined]
    if vector:
        every = [point for points in [*home, *(points for _, points in outlined)] for point in points]
        left, top = int(min(x for x, _ in every)) - MARGIN, int(min(y for _, y in every)) - MARGIN
        width = int(max(x for x, _ in every)) - left + MARGIN
        height = int(max(y for _, y in every)) - top + MARGIN
        if width > MAX_SIDE or height > MAX_SIDE:
            return None
        # Without rooms, the home is one
        labels: Any = _filled(shapes or [(FLOOR, points) for points in home], left, top, width, height)
    else:
        from PIL import Image  # part of Home Assistant; loaded only for these robots, in the executor

        left, top, png = drawing.image
        with Image.open(io.BytesIO(png)) as image:
            if image.mode != "P" or image.width > MAX_SIDE or image.height > MAX_SIDE:
                return None
            (width, height), pixels = image.size, image.tobytes()
        inside = _filled(shapes, left, top, width, height)
        kinds = [
            WALL if value == PIXEL_WALL else FLOOR if value in PIXEL_FLOORS or value > 5 else OUTSIDE
            for value in range(256)
        ]
        labels = [
            room if kinds[value] == FLOOR and room else kinds[value] for value, room in zip(pixels, inside, strict=True)
        ]
    names = {number: name.strip() for number, name, _ in source.rooms if name.strip()}
    grid = pixel_grid(labels, width, height, MM_PER_PIXEL, vector=vector)
    return built_map(grid, previous, rooms, names, (drawing, left, top))


def live(built: BuiltMap) -> dict[str, Any]:
    """The moving part, from the SVG."""
    drawing, left, top = built.extra
    grid = built.grid

    def spot(point: Point | None) -> dict[str, float] | None:
        if point is None or not all(map(math.isfinite, point)):
            return None
        x, y = image_point(grid, point[0] - left, point[1] - top)
        return {"x": x, "y": y}

    def line(points: list[Point]) -> list[float]:
        return image_line(grid, ((x - left, y - top) for x, y in points))

    return live_part(
        built,
        spot(drawing.robot),
        charger=spot(drawing.charger),
        path=[line(points) for points in drawing.path],
        virtual_walls=[line(points) for points in drawing.walls],
        no_go=[line(points) for kind, points in drawing.zones if kind == "v"],
        no_mop=[line(points) for kind, points in drawing.zones if kind == "m"],
    )


class EcovacsReader:
    """The map of an Ecovacs robot."""

    platform = ECOVACS

    def __init__(self, entity_id: str, image: str, device: Any) -> None:
        self.entity_id = entity_id
        self.image = image
        self.device = device

    @classmethod
    def find(cls, hass: HomeAssistant, entity_id: str) -> EcovacsReader | None:
        if (found := map_image(hass, entity_id)) is None:
            return None
        device = _device(hass, found[0])
        if getattr(device, "map", None) is None or getattr(device, "events", None) is None:
            return None
        return cls(entity_id, found[1], device)

    def follow(self, hass: HomeAssistant, on_update: Callable[[], None]) -> Callable[[], None]:
        @callback
        def changed(_: Event) -> None:
            on_update()

        # The image says when its picture changed, at most once a second
        return async_track_state_change_event(hass, [self.image], changed)

    async def async_source(self, hass: HomeAssistant) -> EcovacsSource | None:
        return await hass.async_add_executor_job(read_source, self.device)

    async def async_read(self, hass: HomeAssistant, store: MapStore) -> tuple[dict[str, Any], dict[str, Any]] | None:
        if (source := await self.async_source(hass)) is None:
            return None
        built = await store.async_get(hass, f"{ECOVACS}:{self.entity_id}", source, build)
        return (payload(built, source.angle), live(built)) if built else None
