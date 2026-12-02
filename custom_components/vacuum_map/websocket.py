"""WebSocket commands of the card: list the maps of a vacuum, follow one map live."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_state_change_event

from .const import DATA_CACHE, DATA_LIVE, DATA_ROOMBA, DATA_SUBSCRIPTIONS, DOMAIN
from .geometry import geometry_payload, vectorize
from .roomba_plus import RoombaFollower, RoombaRef, build_grid, roomba_for_entity
from .roomba_plus import live_payload as roomba_live_payload
from .source import (
    GeometryCache,
    coordinator_for_entity,
    current_map_flag,
    freshest_content,
    list_maps,
    live_payload,
    room_names,
)

_LOGGER = logging.getLogger(__name__)


@callback
def async_register(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_maps)
    websocket_api.async_register_command(hass, ws_subscribe)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/maps", vol.Required("entity_id"): cv.entity_id})
@callback
def ws_maps(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """The maps of a Roborock vacuum, the selected one first (a Roomba+ robot has one: the map it shows)."""
    if (coordinator := coordinator_for_entity(hass, msg["entity_id"])) is None:
        if roomba_for_entity(hass, msg["entity_id"]) is not None:
            connection.send_result(msg["id"], [{"map": 0, "name": "", "current": True}])
            return
        connection.send_error(msg["id"], "not_found", "No Roborock map for this entity")
        return
    current = current_map_flag(coordinator)
    maps = [
        {"map": ref.map_flag, "name": ref.name, "current": ref.map_flag == current} for ref in list_maps(coordinator)
    ]
    maps.sort(key=lambda item: not item["current"])
    connection.send_result(msg["id"], maps)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/subscribe",
        vol.Required("entity_id"): cv.entity_id,
        vol.Optional("map"): vol.Coerce(int),
    }
)
@websocket_api.async_response
async def ws_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Send the map, then every change of it: the geometry only when it changed, the live part each time."""
    if DOMAIN not in hass.data:
        connection.send_error(msg["id"], "not_loaded", "Vacuum Map is not set up")
        return
    if (coordinator := coordinator_for_entity(hass, msg["entity_id"])) is None:
        if (ref := roomba_for_entity(hass, msg["entity_id"])) is not None:
            await _async_subscribe_roomba(hass, connection, msg, ref)
            return
        connection.send_error(msg["id"], "not_found", "No Roborock map for this entity")
        return
    cache: GeometryCache = hass.data[DOMAIN][DATA_CACHE]
    fixed_map = msg.get("map")
    state = {"geometry": None, "raw": None, "busy": False, "again": False}

    async def _async_send_once() -> None:
        map_flag = fixed_map if fixed_map is not None else current_map_flag(coordinator)
        content = freshest_content(coordinator, map_flag) if map_flag is not None else None
        raw = getattr(content, "raw_api_response", None)
        map_data = getattr(content, "map_data", None)
        if raw is None or map_data is None or raw is state["raw"]:
            return
        state["raw"] = raw
        key = (str(getattr(coordinator, "duid_slug", id(coordinator))), map_flag)
        if (result := await cache.async_get(hass, key, raw)) is None:
            return
        grid, geometry = result
        event: dict[str, Any] = {"map": map_flag, "live": live_payload(grid, map_data)}
        if geometry.digest != state["geometry"]:
            event["geometry"] = geometry_payload(geometry, room_names(coordinator))
            state["geometry"] = geometry.digest
        connection.send_message(websocket_api.event_message(msg["id"], event))

    _async_push = _pusher(state, _async_send_once, msg["entity_id"])

    @callback
    def _on_update() -> None:
        hass.async_create_task(_async_push(), eager_start=True)

    remove_coordinator = coordinator.async_add_listener(_on_update)
    remove_live = hass.data[DOMAIN][DATA_LIVE].add(coordinator, _on_update)

    @callback
    def remove_listener() -> None:
        remove_coordinator()
        remove_live()

    _register_end(hass, connection, msg, state, remove_listener)
    await _async_push()


def _pusher(
    state: dict[str, Any], send_once: Callable[[], Awaitable[None]], entity_id: str
) -> Callable[[], Awaitable[None]]:
    """Send the map once at a time: an update arriving while the previous one is computed sends it again after."""

    async def _async_push() -> None:
        if state["busy"]:
            state["again"] = True
            return
        state["busy"] = True
        try:
            while True:
                state["again"] = False
                await send_once()
                if not state["again"]:
                    break
        except Exception:
            _LOGGER.exception("Could not build the map of %s", entity_id)
        finally:
            state["busy"] = False

    return _async_push


def _register_end(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    state: dict[str, Any],
    remove_listener: Any,
) -> None:
    """Close the subscription with the card, or tell the card to subscribe again when the integration unloads."""
    subscriptions: set = hass.data[DOMAIN][DATA_SUBSCRIPTIONS]

    @callback
    def _close() -> None:
        if state.get("closed"):
            return
        state["closed"] = True
        remove_listener()
        subscriptions.discard(_end)

    @callback
    def _end() -> None:
        _close()
        connection.send_message(websocket_api.event_message(msg["id"], {"reset": True}))

    subscriptions.add(_end)
    connection.subscriptions[msg["id"]] = _close
    connection.send_result(msg["id"])


async def _async_subscribe_roomba(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any], ref: RoombaRef
) -> None:
    """A Roomba+ robot: the rooms of its room map, the robot from its tracker, sent again when either changes."""
    follower: RoombaFollower = hass.data[DOMAIN][DATA_ROOMBA]
    follower.follow(ref)
    state: dict[str, Any] = {"geometry": None, "source": None, "grid": None, "busy": False, "again": False}

    async def _async_send_once() -> None:
        image = hass.states.get(ref.rooms_map)
        attributes = dict(image.attributes) if image is not None else {}
        source = (attributes.get("rooms"), attributes.get("calibration_points"))
        if source != state["source"]:
            state["source"] = source
            built = await hass.async_add_executor_job(build_grid, attributes)
            state["grid"] = None
            if built is not None:
                grid, names, icons = built
                if grid.digest != state["geometry"] or names != state.get("names") or icons != state.get("icons"):
                    geometry = await hass.async_add_executor_job(vectorize, grid)
                    state["payload"] = geometry_payload(geometry, names, icons)
                    state["geometry"], state["names"], state["icons"] = None, names, icons
                state["grid"] = grid
        if (grid := state["grid"]) is None:
            return
        event: dict[str, Any] = {"map": 0, "live": roomba_live_payload(hass, ref, grid, follower)}
        if grid.digest != state["geometry"]:
            event["geometry"] = state["payload"]
            state["geometry"] = grid.digest
        connection.send_message(websocket_api.event_message(msg["id"], event))

    _async_push = _pusher(state, _async_send_once, msg["entity_id"])

    @callback
    def _on_change(_: Event) -> None:
        hass.async_create_task(_async_push(), eager_start=True)

    watched = [ref.rooms_map, ref.vacuum] + ([ref.tracker] if ref.tracker else [])
    remove = async_track_state_change_event(hass, watched, _on_change)
    _register_end(hass, connection, msg, state, remove)
    await _async_push()
