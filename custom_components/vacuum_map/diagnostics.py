"""Diagnostics: what the card receives, and the raw maps to reproduce a rendering issue."""

from __future__ import annotations

import base64
import gzip
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from . import dreame, eufy
from .const import DATA_EUFY, DATA_MAPS, DOMAIN
from .ecovacs import ECOVACS, EcovacsReader, unnamed
from .geometry import parse_grid, vectorize
from .narwal import NARWAL, NarwalReader
from .roomba_plus import ROOMBA_PLUS, build_map, read_source, roomba_for_entity
from .source import current_map_flag, list_maps, map_content, roborock_coordinators
from .valetudo import MQTT, ValetudoReader, without_names


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    devices = []
    for coordinator in roborock_coordinators(hass):
        maps = []
        for ref in list_maps(coordinator):
            content = map_content(coordinator, ref.map_flag)
            raw = getattr(content, "raw_api_response", None)
            item: dict[str, Any] = {"map": ref.map_flag, "has_raw": raw is not None}
            if raw is not None:
                grid = await hass.async_add_executor_job(parse_grid, raw)
                if grid is not None:
                    geometry = await hass.async_add_executor_job(vectorize, grid)
                    item["size"] = [grid.width, grid.height]
                    item["rooms"] = {number: len(rings) for number, rings in geometry.rooms.items()}
                    item["wall_rings"] = len(geometry.walls)
                # The floor plan only, no name: lets the card be tested on this map
                item["raw_gzip_base64"] = base64.b64encode(gzip.compress(raw)).decode()
            maps.append(item)
        devices.append({"current_map": current_map_flag(coordinator), "maps": maps})
    return {
        "devices": devices,
        "roomba_plus": await _async_roomba_plus(hass),
        "dreame": await _async_dreame(hass),
        "eufy": await _async_eufy(hass),
        "others": await _async_others(hass),
    }


async def _async_roomba_plus(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Each Roomba+ robot: the outlines and calibration of its room map (no room name), and what is drawn from them."""
    robots = []
    for entry in list(er.async_get(hass).entities.values()):
        if (
            entry.platform != ROOMBA_PLUS
            or entry.domain != "vacuum"
            or (ref := roomba_for_entity(hass, entry.entity_id)) is None
        ):
            continue
        attributes = dict(state.attributes) if (state := hass.states.get(ref.rooms_map)) is not None else {}
        rooms = attributes.get("rooms") if isinstance(attributes.get("rooms"), dict) else {}
        item: dict[str, Any] = {
            "calibration_points": attributes.get("calibration_points"),
            "alignment_pending": attributes.get("alignment_pending"),
            "outlines": [room.get("outline") for room in rooms.values() if isinstance(room, dict)],
            "has_tracker_position": ref.tracker is not None
            and (tracker := hass.states.get(ref.tracker)) is not None
            and "map_x_mm" in tracker.attributes,
        }
        source = read_source(attributes)
        if source is not None and (built := await hass.async_add_executor_job(build_map, source)) is not None:
            grid, payload = built
            item["size"] = [grid.width, grid.height]
            item["rooms"] = {room["id"]: len(room["rings"]) for room in payload["rooms"]}
            item["wall_rings"] = len(payload["walls"])
        robots.append(item)
    return robots


async def _async_dreame(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Each Dreame Vacuum robot: its maps' pixels and dimensions (no room name), and what is drawn from them."""
    robots = []
    for entity_id in dreame.dreame_vacuums(hass):
        if (coordinator := dreame.coordinator_for_entity(hass, entity_id)) is None:
            continue
        maps = []
        for ref in dreame.list_maps(coordinator):
            map_data, live = dreame.map_for(coordinator, ref["map"])
            item: dict[str, Any] = {"map": ref["map"], "live": live, "has_pixels": False}
            if (pixels := dreame.read_pixels(map_data)) is not None:
                item.update(
                    has_pixels=True,
                    dimensions=[pixels.left, pixels.top, pixels.width, pixels.height, pixels.grid_size],
                    # The floor plan only, no name: lets the card be tested on this map
                    pixels_gzip_base64=base64.b64encode(gzip.compress(pixels.data)).decode(),
                )
                if (built := await hass.async_add_executor_job(dreame.build_map, pixels)) is not None:
                    grid, geometry = built
                    item["size"] = [grid.width, grid.height]
                    item["rooms"] = {number: len(rings) for number, rings in geometry.rooms.items()}
                    item["wall_rings"] = len(geometry.walls)
            maps.append(item)
        robots.append({"current_map": dreame.current_map_flag(coordinator), "maps": maps})
    return robots


def _live_summary(live: dict[str, Any]) -> dict[str, Any]:
    return {
        "robot": live["robot"],
        "charger": live["charger"],
        "path_points": sum(len(line) // 2 for line in live["path"]),
        "zones": len(live["no_go"]) + len(live["no_mop"]) + len(live["virtual_walls"]),
        "obstacles": len(live["obstacles"]),
    }


def _packed(data: bytes) -> str:
    return base64.b64encode(gzip.compress(data)).decode()


async def _async_eufy(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Each Eufy Clean robot: the pixels and dimensions of its map (no room name), and what is drawn from them."""
    robots = []
    for entity_id in eufy.eufy_vacuums(hass):
        if (coordinator := eufy.coordinator_for_entity(hass, entity_id)) is None:
            continue
        item: dict[str, Any] = {
            "model": getattr(coordinator, "device_model", None),
            "connection": getattr(coordinator, "connection_type", None),
            "receives_map": eufy.receives_map(coordinator),
            "activity": getattr(getattr(coordinator, "data", None), "activity", None),
            "has_map": False,
        }
        robots.append(item)
        if (pixels := eufy.read_pixels(eufy.map_data_of(coordinator))) is None:
            continue
        item.update(
            has_map=True,
            dimensions=[pixels.width, pixels.height, *pixels.origin, pixels.resolution],
            mask_dimensions=[pixels.mask_width, pixels.mask_height, *pixels.mask_origin],
            room_ids=sorted(pixels.rooms),
            # The floor plan only, no name: lets the card be tested on this map
            pixels_gzip_base64=_packed(pixels.raw),
            mask_gzip_base64=_packed(pixels.mask),
        )
        if (built := await hass.async_add_executor_job(eufy.build_map, pixels)) is not None:
            grid, geometry = built
            item["size"] = [grid.width, grid.height]
            item["rooms"] = {number - 1: len(rings) for number, rings in geometry.rooms.items()}
            item["wall_rings"] = len(geometry.walls)
            item["live"] = _live_summary(
                eufy.live_payload(grid, coordinator, hass.data[DOMAIN][DATA_EUFY].track(coordinator))
            )
    return robots


async def _async_raw(hass: HomeAssistant, reader: Any) -> dict[str, Any] | None:
    """What the map of a robot is drawn from, without its room names."""
    if isinstance(reader, NarwalReader):
        if (pixels := reader.source()) is None:
            return None
        return {
            "dimensions": [pixels.width, pixels.height, pixels.resolution],
            "room_ids": [number for number, _ in pixels.names],
            "origin": list(pixels.origin),
            # As the robot sends them: how is not documented
            "doors": repr(reader.raw_doors())[:4000],
            "pixels_gzip_base64": _packed(pixels.data),
        }
    if isinstance(reader, ValetudoReader):
        image = await reader.async_image(hass)
        raw = await hass.async_add_executor_job(without_names, image) if image else None
        return {"map_gzip_base64": _packed(raw)} if raw else None
    if (source := await reader.async_source(hass)) is None:
        return None
    return {
        "angle": source.angle,
        "room_ids": [number for number, _, _ in source.rooms],
        "source_gzip_base64": _packed(unnamed(source)),
    }


async def _async_others(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Each Narwal, Valetudo and Ecovacs robot: what its map is drawn from (no room name), and what is drawn."""
    kinds = {NARWAL: NarwalReader, MQTT: ValetudoReader, ECOVACS: EcovacsReader}
    robots = []
    for entry in list(er.async_get(hass).entities.values()):
        if entry.domain != "vacuum" or entry.disabled_by is not None or (kind := kinds.get(entry.platform)) is None:
            continue
        reader = kind.find(hass, entry.entity_id)
        if reader is None and entry.platform == MQTT:
            continue  # another MQTT vacuum
        item: dict[str, Any] = {"platform": kind.platform, "readable": reader is not None, "has_map": False}
        robots.append(item)
        if reader is None or (raw := await _async_raw(hass, reader)) is None:
            continue
        item.update(has_map=True, **raw)
        if (result := await reader.async_read(hass, hass.data[DOMAIN][DATA_MAPS])) is None:
            continue
        geometry, live = result
        item["size"] = geometry["size"]
        item["rooms"] = {room["id"]: len(room["rings"]) for room in geometry["rooms"]}
        item["wall_rings"] = len(geometry["walls"])
        item["live"] = _live_summary(live)
    return robots
