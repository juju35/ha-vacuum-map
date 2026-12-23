"""Maps of the robots that run Valetudo (https://valetudo.cloud), over the MQTT integration of Home Assistant.

Valetudo publishes its map to a camera it adds to the robot's device (« Map data »): a placeholder PNG whose `zTXt`
chunk « ValetudoMap » is the map, as deflated JSON — made for map cards. This module reads what that camera last
received; nothing is asked of the robot. The camera's state does not change with its picture: it is looked at every
`live_interval` seconds (options) while a card is open.

The JSON (version 2 of Valetudo's map format): `pixelSize` (cm), `layers` (`type` floor, wall or segment;
`compressedPixels`: x, y, count of each run; `metaData.segmentId`, `metaData.name`), `entities` (`type`, `points` in cm,
`metaData.angle` in degrees clockwise from the top, `metaData.label`). y goes down, from the top left corner.
"""

from __future__ import annotations

import json
import math
import zlib
from collections.abc import Callable
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later

from .const import DATA_LIVE, DOMAIN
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

VALETUDO = "valetudo"
MQTT = "mqtt"
MANUFACTURER = "Valetudo"
# Pixels of a map (finer than 5 cm, a large home has more)
MAX_PIXELS = 4000 * 4000
CHUNK = b"ValetudoMap\x00\x00"


def is_valetudo(device: dr.DeviceEntry | None) -> bool:
    return device is not None and device.manufacturer == MANUFACTURER


def has_valetudo(hass: HomeAssistant) -> bool:
    """Whether a robot running Valetudo is known to Home Assistant."""
    registry = dr.async_get(hass)
    return any(
        is_valetudo(device)
        for entry in hass.config_entries.async_entries(MQTT)
        for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
    )


def map_camera(hass: HomeAssistant, entity_id: str) -> str | None:
    """The camera that receives the map of a vacuum."""
    registry = er.async_get(hass)
    entry = registry.async_get(entity_id)
    if entry is None or entry.platform != MQTT or entry.domain != "vacuum" or entry.device_id is None:
        return None
    if not is_valetudo(dr.async_get(hass).async_get(entry.device_id)):
        return None
    cameras = [
        e for e in er.async_entries_for_device(registry, entry.device_id) if e.platform == MQTT and e.domain == "camera"
    ]
    cameras.sort(key=lambda e: "mapdata" not in e.unique_id.lower())
    return cameras[0].entity_id if cameras else None


def extract(image: bytes) -> dict[str, Any] | None:
    """The map in a picture of the camera (the map alone too: what Valetudo's own map topic carries)."""
    packed = image
    if image[:8] == b"\x89PNG\r\n\x1a\n":
        position = 8
        while position + 8 <= len(image):
            length = int.from_bytes(image[position : position + 4], "big")
            data = image[position + 8 : position + 8 + length]
            if image[position + 4 : position + 8] == b"zTXt" and data.startswith(CHUNK):
                packed = data[len(CHUNK) :]
                break
            position += 12 + length
        else:
            return None
    try:
        data = json.loads(zlib.decompressobj().decompress(packed, MAX_BYTES))
    except (zlib.error, ValueError):
        return None
    return data if isinstance(data, dict) else None


def without_names(image: bytes) -> bytes | None:
    """The map of a picture, for the diagnostics: the names of its rooms and what its obstacles are left out."""
    if (data := extract(image)) is None:
        return None
    for item in [*(data.get("layers") or []), *(data.get("entities") or [])]:
        for key in ("name", "label", "image", "id"):
            _meta(item).pop(key, None)
    return json.dumps(data).encode()


def _runs(layer: Any) -> list[tuple[int, int, int]]:
    """The runs of pixels of a layer: x, y, count."""
    values = layer.get("compressedPixels") or []
    if not values:  # as before Valetudo 2022.05: each pixel
        pixels = layer.get("pixels") or []
        return [(int(x), int(y), 1) for x, y in zip(pixels[::2], pixels[1::2], strict=False)]
    return [(int(x), int(y), int(count)) for x, y, count in zip(values[::3], values[1::3], values[2::3], strict=False)]


def _meta(item: Any) -> dict[str, Any]:
    meta = item.get("metaData") if isinstance(item, dict) else None
    return meta if isinstance(meta, dict) else {}


def build(image: bytes, previous: BuiltMap | None = None) -> BuiltMap | None:
    """The map in a picture of the camera (executor). `extra`: its entities, the size of a pixel and the corner of what
    is drawn of it."""
    if (data := extract(image)) is None:
        return None
    try:
        pixel_cm = float(data.get("pixelSize") or 5)
        layers = [
            (str(layer.get("type")), _meta(layer), runs)
            for layer in data.get("layers") or []
            if isinstance(layer, dict) and (runs := _runs(layer))
        ]
    except (TypeError, ValueError):
        return None
    if not layers or pixel_cm <= 0:
        return None
    every = [run for _, _, runs in layers for run in runs]
    left, top = min(x for x, _, _ in every), min(y for _, y, _ in every)
    width, height = max(x + count for x, _, count in every) - left, max(y for _, y, _ in every) - top + 1
    if not fits(width, height, pixel_cm * 10) or width * height > MAX_PIXELS:
        return None

    # Segments by their number; one without a usable number takes one that is free
    segments = [(meta, runs) for kind, meta, runs in layers if kind == "segment"]
    given = [int(s) if (s := str(meta.get("segmentId", ""))).isdigit() else None for meta, _ in segments]
    free = max((number for number in given if number is not None), default=0)
    numbers = [number if number is not None else (free := free + 1) for number in given]
    rooms = number_rooms(numbers)
    label_of = {number: label for label, number in rooms.items()}

    labels = [OUTSIDE] * (width * height)

    def draw(runs: list[tuple[int, int, int]], label: int) -> None:
        for x, y, count in runs:
            start = (y - top) * width + x - left
            labels[start : start + count] = [label] * count

    for kind, _, runs in layers:
        if kind == "floor":
            draw(runs, FLOOR)
    for number, (_, runs) in zip(numbers, segments, strict=True):
        draw(runs, label_of[number])
    for kind, _, runs in layers:
        if kind == "wall":
            draw(runs, WALL)
    names = {
        number: str(name).strip()
        for number, (meta, _) in zip(numbers, segments, strict=True)
        if (name := meta.get("name")) and str(name).strip()
    }
    entities = [entity for entity in data.get("entities") or [] if isinstance(entity, dict)]
    grid = pixel_grid(labels, width, height, pixel_cm * 10)
    return built_map(grid, previous, rooms, names, (entities, pixel_cm, left, top))


def _points(entity: dict[str, Any], pixel_cm: float, left: int, top: int) -> list[tuple[float, float]]:
    values = entity.get("points")
    try:
        numbers = [float(value) for value in values or []]
    except (TypeError, ValueError):
        return []
    if not all(map(math.isfinite, numbers)):
        return []
    pairs = zip(numbers[::2], numbers[1::2], strict=False)
    return [(x / pixel_cm - left, y / pixel_cm - top) for x, y in pairs]


def live(built: BuiltMap) -> dict[str, Any]:
    """The moving part, from the entities of the map."""
    grid = built.grid
    entities, *placing = built.extra
    robot = charger = None
    lines: dict[str, list[list[float]]] = {"path": [], "no_go": [], "no_mop": [], "virtual_walls": []}
    obstacles = []
    for entity in entities:
        if not (points := _points(entity, *placing)):
            continue
        kind = entity.get("type")
        x, y = image_point(grid, *points[0])
        if kind == "robot_position":
            robot = {"x": x, "y": y}
            if isinstance(angle := _meta(entity).get("angle"), (int, float)):
                robot["a"] = (90 - angle) % 360  # counterclockwise from the right
        elif kind == "charger_location":
            charger = {"x": x, "y": y}
        elif kind == "obstacle":
            label = _meta(entity).get("label")
            obstacles.append({"x": x, "y": y, "type": str(label) if label else None})
        elif kind == "path" and len(points) > 1:
            lines["path"].append(image_line(grid, points))
        elif kind == "virtual_wall" and len(points) == 2:
            lines["virtual_walls"].append(image_line(grid, points))
        elif kind in ("no_go_area", "no_mop_area") and len(points) > 2:
            lines[kind.removesuffix("_area")].append(image_line(grid, points))
    return live_part(built, robot, charger=charger, obstacles=obstacles, **lines)


class ValetudoReader:
    """The map of a robot that runs Valetudo."""

    platform = VALETUDO

    def __init__(self, entity_id: str, camera: str) -> None:
        self.entity_id = entity_id
        self.camera = camera
        self._image: bytes | None = None

    @classmethod
    def find(cls, hass: HomeAssistant, entity_id: str) -> ValetudoReader | None:
        camera = map_camera(hass, entity_id)
        return cls(entity_id, camera) if camera else None

    def follow(self, hass: HomeAssistant, on_update: Callable[[], None]) -> Callable[[], None]:
        live = hass.data[DOMAIN][DATA_LIVE]
        cancel: list[Callable[[], None]] = []

        @callback
        def look(_: Any) -> None:
            on_update()
            wait()

        @callback
        def wait() -> None:
            # The option is read each time: a change applies at once
            cancel[:] = [async_call_later(hass, live.interval, look)]

        @callback
        def remove() -> None:
            for stop in cancel:
                stop()

        wait()
        return remove

    async def async_image(self, hass: HomeAssistant) -> bytes | None:
        """What the camera last received. Read from the entity: the camera integration's own function needs libraries
        this one does not."""
        component = hass.data.get("camera")
        entity = component.get_entity(self.camera) if hasattr(component, "get_entity") else None
        image = await entity.async_camera_image() if entity is not None else None
        return image if isinstance(image, bytes) and image else None

    async def async_read(self, hass: HomeAssistant, store: MapStore) -> tuple[dict[str, Any], dict[str, Any]] | None:
        image = await self.async_image(hass)
        if image is None or image == self._image:
            return None
        self._image = image
        built = await store.async_get(hass, f"{VALETUDO}:{self.entity_id}", image, build)
        if built is None:
            return None
        return payload(built), live(built)
