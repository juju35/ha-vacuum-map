"""WebSocket commands of the card: list the maps of a vacuum, follow one map live."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_state_change_event

from . import dreame, eufy
from .const import DATA_CACHE, DATA_DREAME, DATA_EUFY, DATA_LIVE, DATA_ROOMBA, DATA_SUBSCRIPTIONS, DOMAIN
from .geometry import geometry_payload
from .roomba_plus import RoombaFollower, RoombaRef, read_source, roomba_for_entity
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
    """The maps of a Roborock or Dreame vacuum, the selected one first (a Roomba+ or Eufy
    robot has one: the map it shows)."""
    if (coordinator := coordinator_for_entity(hass, msg["entity_id"])) is None:
        if (dreame_coordinator := dreame.coordinator_for_entity(hass, msg["entity_id"])) is not None:
            connection.send_result(msg["id"], dreame.list_maps(dreame_coordinator))
            return
        if roomba_for_entity(hass, msg["entity_id"]) is not None:
            connection.send_result(msg["id"], [{"map": 0, "name": "", "current": True}])
            return
        eufy_coordinator = eufy.coordinator_for_entity(hass, msg["entity_id"])
        if eufy_coordinator is not None and eufy.receives_map(eufy_coordinator):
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
        if (dreame_coordinator := dreame.coordinator_for_entity(hass, msg["entity_id"])) is not None:
            await _async_subscribe_dreame(hass, connection, msg, dreame_coordinator)
            return
        eufy_coordinator = eufy.coordinator_for_entity(hass, msg["entity_id"])
        if eufy_coordinator is not None and eufy.receives_map(eufy_coordinator):
            await _async_subscribe_eufy(hass, connection, msg, eufy_coordinator)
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
        if state.get("closed"):
            return  # closed while the map was computed
        grid, geometry = result
        event: dict[str, Any] = {"map": map_flag, "live": live_payload(grid, map_data)}
        if geometry.digest != state["geometry"]:
            event["geometry"] = geometry_payload(geometry, room_names(coordinator))
            state["geometry"] = geometry.digest
        connection.send_message(websocket_api.event_message(msg["id"], event))

    _async_push = _pusher(state, _async_send_once, msg["entity_id"])
    _on_update = _updater(hass, _async_push)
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


def _updater(hass: HomeAssistant, push: Callable[[], Awaitable[None]]) -> Callable[[], None]:
    """A listener that sends the map again (at once: eager)."""

    @callback
    def _on_update() -> None:
        hass.async_create_task(push(), eager_start=True)

    return _on_update


def _register_end(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    state: dict[str, Any],
    remove_listener: Any,
    platform: str = "roborock",
) -> None:
    """Close the subscription with the card, or tell the card to subscribe again when the integration it follows (or
    this one) unloads, or when the entities it follows change."""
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

    _end.platform = platform  # type: ignore[attr-defined]
    _end.entity_id = msg["entity_id"]  # type: ignore[attr-defined]
    subscriptions.add(_end)
    connection.subscriptions[msg["id"]] = _close
    connection.send_result(msg["id"])


async def _async_subscribe_roomba(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any], ref: RoombaRef
) -> None:
    """A Roomba+ robot: the rooms of its room map, the robot from its tracker, sent again when either changes."""
    follower: RoombaFollower = hass.data[DOMAIN][DATA_ROOMBA]
    # Followed from the registry (with its mission sensor and room map), never from what this card knows
    follower.ensure(ref.vacuum)
    state: dict[str, Any] = {"geometry": None, "busy": False, "again": False, "attributes": None, "source": None}

    async def _async_send_once() -> None:
        image = hass.states.get(ref.rooms_map)
        if image is None:
            return
        # Read in the event loop into plain tuples (the executor never sees the state's own objects), once per new
        # attributes: a state's attributes are replaced, never changed in place, when the room map changes
        if image.attributes is not state["attributes"]:
            state["attributes"], state["source"] = image.attributes, read_source(image.attributes)
        if (source := state["source"]) is None:
            return  # no room map yet, or unavailable: the card keeps what it has
        result = await follower.async_map(ref.vacuum, source)
        if result is None or state.get("closed"):
            return
        grid, payload = result
        follower.catch_up(ref.vacuum)
        event: dict[str, Any] = {"map": 0, "live": roomba_live_payload(hass, ref, grid, follower, source)}
        if payload["id"] != state["geometry"]:
            event["geometry"] = payload
            state["geometry"] = payload["id"]
        connection.send_message(websocket_api.event_message(msg["id"], event))

    _async_push = _pusher(state, _async_send_once, msg["entity_id"])

    @callback
    def _on_change(_: Event) -> None:
        hass.async_create_task(_async_push(), eager_start=True)

    watched = [ref.rooms_map, ref.vacuum] + ([ref.tracker] if ref.tracker else [])
    remove = async_track_state_change_event(hass, watched, _on_change)
    _register_end(hass, connection, msg, state, remove, platform="roomba_plus")
    await _async_push()


async def _async_subscribe_dreame(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any], coordinator: Any
) -> None:
    """A Dreame Vacuum robot: the map its integration decoded, sent again at each update of its coordinator (the
    geometry when the map, its room names or icons changed, the live part when it changed)."""
    cache: dreame.DreameCache = hass.data[DOMAIN][DATA_DREAME]
    fixed_map = msg.get("map")
    state: dict[str, Any] = {"geometry": None, "live": None, "busy": False, "again": False}

    async def _async_send_once() -> None:
        map_flag = fixed_map if fixed_map is not None else dreame.current_map_flag(coordinator)
        map_data, live = dreame.map_for(coordinator, map_flag)
        if map_data is None:
            return
        key = (msg["entity_id"], map_flag)
        if (result := await cache.async_get(hass, key, map_data, coordinator)) is None or state.get("closed"):
            return
        grid, geometry = result
        live_part = dreame.live_payload(
            grid, map_data, live, dreame.located(coordinator), live and dreame.docked(coordinator)
        )
        names, icons = dreame.room_names(map_data)
        rotation = dreame.card_rotation(map_data)
        geometry_id = dreame.geometry_id(geometry, names, icons, rotation)
        if geometry_id == state["geometry"] and live_part == state["live"]:
            return  # another property of the robot changed, not its map
        event: dict[str, Any] = {"map": map_flag, "live": live_part}
        if geometry_id != state["geometry"]:
            event["geometry"] = dreame.payload(geometry, names, icons, rotation)
            state["geometry"] = geometry_id
        state["live"] = live_part
        connection.send_message(websocket_api.event_message(msg["id"], event))

    _async_push = _pusher(state, _async_send_once, msg["entity_id"])
    _on_update = _updater(hass, _async_push)
    remove = coordinator.async_add_listener(_on_update)
    _register_end(hass, connection, msg, state, remove, platform=dreame.DREAME)
    await _async_push()


async def _async_subscribe_eufy(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any], coordinator: Any
) -> None:
    """A Eufy Clean robot: the map its integration decoded, sent again at each update of it or of its coordinator (the
    geometry when the map or its room names changed, the live part when it changed)."""
    cache: eufy.EufyCache = hass.data[DOMAIN][DATA_EUFY]
    state: dict[str, Any] = {"geometry": None, "live": None, "busy": False, "again": False}

    async def _async_send_once() -> None:
        result = await cache.async_get(hass, msg["entity_id"], eufy.map_data_of(coordinator))
        if result is None or state.get("closed"):
            return
        grid, geometry = result
        if not geometry.rooms:
            return  # nothing mapped yet
        live = eufy.live_payload(grid, coordinator, cache.track(coordinator))
        payload = eufy.payload(geometry, eufy.room_names(coordinator))
        if payload["id"] == state["geometry"] and live == state["live"]:
            return  # another property of the robot changed, not its map
        event: dict[str, Any] = {"map": 0, "live": live}
        if payload["id"] != state["geometry"]:
            event["geometry"] = payload
            state["geometry"] = payload["id"]
        state["live"] = live
        connection.send_message(websocket_api.event_message(msg["id"], event))

    _async_push = _pusher(state, _async_send_once, msg["entity_id"])
    _on_update = _updater(hass, _async_push)
    remove_coordinator = coordinator.async_add_listener(_on_update)
    remove_signal = async_dispatcher_connect(hass, eufy.map_signal(coordinator), _on_update)

    @callback
    def remove_listener() -> None:
        remove_coordinator()
        remove_signal()

    _register_end(hass, connection, msg, state, remove_listener, platform=eufy.EUFY)
    await _async_push()
