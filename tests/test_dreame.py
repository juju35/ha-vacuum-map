"""Dreame Vacuum robots: the map its integration decoded, turned into the same payload as a Roborock map."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vacuum_map.const import DOMAIN
from custom_components.vacuum_map.dreame import DreamePixels, build_grid, read_pixels
from custom_components.vacuum_map.geometry import FLOOR, WALL, vectorize

from .dreame_maps import FakeDreameCoordinator, apartment, map_data, pixels, point

ENTITY = "vacuum.l10s"


def test_grid_reads_the_pixels_y_up_at_50_mm() -> None:
    grid = build_grid(read_pixels(map_data()))
    assert (grid.width, grid.height) == (22, 12)
    rows = apartment()
    # Top-down like the screen; rooms by segment id, a room's wall (100 + id) and 255 as walls, 254 as floor
    assert grid.labels[1 * 22 + 1] == 1 and grid.labels[1 * 22 + 12] == 2
    assert grid.labels[0] == WALL and grid.labels[5 * 22 + 21] == WALL and rows[5][21] == 102
    assert grid.labels[2 * 22 + 2] == FLOOR
    # (100 mm - left -500) / 50 = 12; 12 - (200 - top -300) / 50 = 2
    assert grid.to_image(100, 200) == pytest.approx((12, 2))
    geometry = vectorize(grid)
    assert set(geometry.rooms) == {1, 2}
    assert geometry.walls
    assert geometry.areas == {1: 0.3, 2: 0.2}  # the speck of floor is filled into the living room


def test_other_grid_sizes_are_resampled() -> None:
    """A map of 100 mm pixels is drawn at 50 mm a pixel, as the cleaning and the areas expect."""
    data = map_data()
    data.dimensions.grid_size = 100
    grid = build_grid(read_pixels(data))
    assert (grid.width, grid.height) == (44, 24)
    assert grid.to_image(100, 200) == pytest.approx((12, 14))
    assert vectorize(grid).areas[1] == pytest.approx(1.2, abs=0.2)


def test_unusable_pixels() -> None:
    assert read_pixels(map_data(empty_map=True)) is None
    assert read_pixels(map_data(pixel_type=None)) is None
    # Dimensions that do not match the array
    data = map_data()
    data.dimensions.width = 30
    assert read_pixels(data) is None
    # More than 100 m across is not drawn
    assert build_grid(DreamePixels(bytes(2001 * 2), 2001, 2, 50, 0, 0)) is None


@pytest.fixture
def dreame(hass: HomeAssistant):
    # The real integration needs numpy, python-miio…: mark it as set up, the fake entry stands for it
    hass.config.components.add("dreame_vacuum")
    entry = MockConfigEntry(domain="dreame_vacuum", title="Dreame")
    entry.add_to_hass(hass)
    coordinator = FakeDreameCoordinator()
    hass.data.setdefault("dreame_vacuum", {})[entry.entry_id] = coordinator
    entry.mock_state(hass, ConfigEntryState.LOADED)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("dreame_vacuum", "m")}
    )
    er.async_get(hass).async_get_or_create(
        "vacuum", "dreame_vacuum", "m", config_entry=entry, device_id=device.id, suggested_object_id="l10s"
    )
    coordinator.entry = entry
    yield coordinator
    # Unloading the fake entry at teardown would import the real integration
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.fixture
async def setup(hass: HomeAssistant, dreame: FakeDreameCoordinator) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Vacuum Map")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_config_flow_accepts_dreame_alone(hass: HomeAssistant, dreame: FakeDreameCoordinator) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"


async def test_maps_are_the_saved_maps(hass: HomeAssistant, hass_ws_client, setup, dreame) -> None:
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/maps", "entity_id": ENTITY})
    msg = await client.receive_json()
    assert msg["result"] == [
        {"map": 1, "name": "Ground floor", "current": True},
        {"map": 2, "name": "First floor", "current": False},
    ]
    # A map not saved yet (no saved map, the robot maps a new home): one map
    dreame.saved.clear()
    dreame.current.map_index = None
    await client.send_json({"id": 2, "type": f"{DOMAIN}/maps", "entity_id": ENTITY})
    assert (await client.receive_json())["result"] == [{"map": 0, "name": "", "current": True}]


async def _subscribe(client, **extra: Any) -> dict[str, Any]:
    await client.send_json({"id": 5, "type": f"{DOMAIN}/subscribe", "entity_id": ENTITY, **extra})
    msg = await client.receive_json()
    assert msg["success"], msg
    return (await client.receive_json())["event"]


async def test_subscribe_sends_geometry_then_live_updates(hass: HomeAssistant, hass_ws_client, setup, dreame) -> None:
    client = await hass_ws_client(hass)
    event = await _subscribe(client)
    assert event["map"] == 1
    geometry = event["geometry"]
    assert geometry["size"] == [22, 12]
    assert [(room["id"], room["name"], room.get("icon")) for room in geometry["rooms"]] == [
        (1, "Living Room", "mdi:sofa"),
        (2, "Room 2", None),  # no room type: no icon, the card guesses one from the name
    ]
    live = event["live"]
    assert live["robot"] == {"x": 12.0, "y": 2.0, "a": 90}
    assert live["charger"] == {"x": 4.0, "y": 8.0, "a": 0}
    assert live["room"] == 1
    # S starts a vacuum line, L carries it on, W starts a line both vacuumed and mopped
    assert live["path"] == [[10.0, 6.0, 12.0, 6.0, 12.0, 2.0], [14.0, 2.0, 16.0, 2.0]]
    assert live["mop_path"] == [[14.0, 2.0, 16.0, 2.0]]
    assert live["no_go"] == [[10.0, 6.0, 12.0, 6.0, 12.0, 4.0, 10.0, 4.0]]
    assert live["virtual_walls"] == [[10.0, 6.0, 10.0, 2.0]]
    assert live["obstacles"] == [{"x": 11.0, "y": 5.0, "type": "Sock"}]

    # The robot moves, same pixels: the live part only
    dreame.current.robot_position = point(150, 200, 0)
    dreame.notify()
    event = (await client.receive_json())["event"]
    assert "geometry" not in event
    assert event["live"]["robot"]["x"] == 13.0

    # Nothing of the map changed (another property of the robot): nothing sent; a room renamed: the geometry again
    dreame.notify()
    dreame.current.segments[2] = type(dreame.current.segments[1])(name="Kitchen", type=0, icon="mdi:home-outline")
    dreame.notify()
    event = (await client.receive_json())["event"]
    assert [room["name"] for room in event["geometry"]["rooms"]] == ["Living Room", "Kitchen"]

    # New pixels (a new map frame): the geometry again
    rows = apartment()
    rows[4][11] = 255  # the door closed
    dreame.current.pixel_type = pixels(rows)
    dreame.notify()
    event = (await client.receive_json())["event"]
    assert event["geometry"]["size"] == [22, 12]

    await client.send_json({"id": 6, "type": "unsubscribe_events", "subscription": 5})
    assert (await client.receive_json())["success"]
    assert dreame.listeners == []


async def test_relocating_robot_is_not_placed(hass: HomeAssistant, hass_ws_client, setup, dreame) -> None:
    dreame.device.status.located = False
    client = await hass_ws_client(hass)
    live = (await _subscribe(client))["live"]
    assert live["robot"] is None and live["path"] == [] and live["room"] is None
    assert live["charger"] is not None


async def test_saved_map_has_no_robot(hass: HomeAssistant, hass_ws_client, setup, dreame) -> None:
    client = await hass_ws_client(hass)
    event = await _subscribe(client, map=2)
    assert event["map"] == 2
    assert event["geometry"]["rooms"]
    assert event["live"]["robot"] is None and event["live"]["path"] == []


async def test_unload_resets_subscriptions(hass: HomeAssistant, hass_ws_client, setup, dreame) -> None:
    client = await hass_ws_client(hass)
    await _subscribe(client)
    dreame.entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange
    from homeassistant.helpers.dispatcher import async_dispatcher_send

    async_dispatcher_send(hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, dreame.entry)
    assert (await client.receive_json())["event"] == {"reset": True}
    assert dreame.listeners == []
    # An unloaded Dreame entry: its vacuum has no map
    await client.send_json({"id": 7, "type": f"{DOMAIN}/maps", "entity_id": ENTITY})
    assert (await client.receive_json())["error"]["code"] == "not_found"
    dreame.entry.mock_state(hass, ConfigEntryState.LOADED)


async def test_diagnostics(hass: HomeAssistant, setup, dreame) -> None:
    from custom_components.vacuum_map.diagnostics import async_get_config_entry_diagnostics

    data = await async_get_config_entry_diagnostics(hass, setup)
    robot = data["dreame"][0]
    assert robot["current_map"] == 1
    first = robot["maps"][0]
    assert first["live"] and first["size"] == [22, 12] and first["rooms"] == {1: 1, 2: 1}
    assert first["dimensions"] == [-500, -300, 22, 12, 50]
    assert first["pixels_gzip_base64"]


def test_obstacles_in_a_room_are_kept() -> None:
    """Dreame Vacuum gives each obstacle its room's segment id: only a blocked room is left out."""
    from custom_components.vacuum_map.dreame import live_payload

    data = map_data()
    live = live_payload(build_grid(read_pixels(data)), data, True, True)
    assert live["obstacles"] == [{"x": 11.0, "y": 5.0, "type": "Sock"}]


def test_combined_pixels_first() -> None:
    """A cleaning frame merged with its saved map: Dreame Vacuum draws `combined_*`, even on a frame of no pixels."""
    whole = SimpleNamespace(left=-500, top=-300, width=22, height=12, grid_size=50)
    data = map_data(
        empty_map=True,
        pixel_type=pixels([[0, 0], [0, 0]]),
        dimensions=SimpleNamespace(left=0, top=0, width=2, height=2, grid_size=50),
        combined_pixel_type=pixels(apartment()),
        combined_dimensions=whole,
    )
    copy = read_pixels(data)
    assert copy is not None and (copy.width, copy.height, copy.left, copy.top) == (22, 12, -500.0, -300.0)
    assert set(vectorize(build_grid(copy)).rooms) == {1, 2}
    # Without a combined map, an empty frame is not drawn
    data.combined_pixel_type = None
    assert read_pixels(data) is None


def test_rotation_of_the_dreame_app() -> None:
    """The app turns the map counterclockwise, the card's option clockwise."""
    from custom_components.vacuum_map.dreame import card_rotation, geometry_id, payload

    assert [card_rotation(map_data(rotation=r)) for r in (0, 90, 180, 270, None, 45)] == [0, 270, 180, 90, 0, 0]
    geometry = vectorize(build_grid(read_pixels(map_data())))
    assert payload(geometry, {}, {}, 270)["rotation"] == 270
    assert geometry_id(geometry, {}, {}, 0) != geometry_id(geometry, {}, {}, 270)


def test_docked_robot_without_position_is_on_its_dock() -> None:
    from custom_components.vacuum_map.dreame import live_payload

    data = map_data(robot_position=None, optimized_charger_position=point(900, 900, 0))
    grid = build_grid(read_pixels(data))
    # The dock that goes with the pixels drawn, not the optimized map's
    assert live_payload(grid, data, True, True)["charger"] == {"x": 4.0, "y": 8.0, "a": 0}
    assert live_payload(grid, data, True, True)["robot"] is None
    assert live_payload(grid, data, True, True, docked=True)["robot"] == {"x": 4.0, "y": 8.0, "a": 0}
    data.docked = True
    assert live_payload(grid, data, True, True)["robot"] == {"x": 4.0, "y": 8.0, "a": 0}
    # Not on a saved map, nor while relocating; "no position" (32767) is none
    assert live_payload(grid, data, False, True)["robot"] is None
    assert live_payload(grid, data, True, False)["robot"] is None
    data.robot_position = point(32767, 32767, 0)
    assert live_payload(grid, data, True, True)["robot"] == {"x": 4.0, "y": 8.0, "a": 0}


def test_objects_moved_like_dreame_vacuum_renderer() -> None:
    """Lidar robots: objects half a pixel off the pixels, or a whole one on the axes the rotation shifts."""
    from custom_components.vacuum_map.dreame import object_shift

    def coordinator(**capability: bool) -> SimpleNamespace:
        return SimpleNamespace(device=SimpleNamespace(capability=SimpleNamespace(**capability)))

    data = map_data()
    assert object_shift(None, data, 50) == (0.0, 0.0)
    assert object_shift(coordinator(lidar_navigation=False), data, 50) == (0.0, 0.0)
    assert object_shift(coordinator(lidar_navigation=True), data, 50) == (25.0, 25.0)
    shifted = coordinator(lidar_navigation=True, object_shift=True)
    assert object_shift(shifted, data, 50) == (50.0, 50.0)
    assert object_shift(shifted, map_data(rotation=90), 50) == (50.0, 0.0)
    assert object_shift(shifted, map_data(rotation=180), 50) == (0.0, 0.0)
    assert object_shift(shifted, map_data(rotation=270), 50) == (0.0, 50.0)
    grid = build_grid(read_pixels(data, (25.0, 25.0)))
    assert grid.to_image(100, 200) == pytest.approx((12.5, 1.5))


async def test_same_pixels_in_a_new_array_are_not_rebuilt(hass: HomeAssistant, monkeypatch) -> None:
    from custom_components.vacuum_map import dreame as module

    built = []
    real = module.build_map
    monkeypatch.setattr(module, "build_map", lambda *args: built.append(1) or real(*args))
    cache = module.DreameCache()
    data = map_data()
    first = await cache.async_get(hass, ("vacuum.x", 1), data)
    data.pixel_type = pixels(apartment())  # a new frame, the same map
    assert await cache.async_get(hass, ("vacuum.x", 1), data) is first
    assert len(built) == 1
    rows = apartment()
    rows[4][11] = 255
    data.pixel_type = pixels(rows)
    assert await cache.async_get(hass, ("vacuum.x", 1), data) is not first
    assert len(built) == 2
    # The shift of the objects is part of the grid: a lidar robot's map is built for it
    lidar = SimpleNamespace(device=SimpleNamespace(capability=SimpleNamespace(lidar_navigation=True)))
    assert await cache.async_get(hass, ("vacuum.x", 1), data, lidar) is not None
    assert len(built) == 3
    cache.clear()
    await cache.async_get(hass, ("vacuum.x", 1), data, lidar)
    assert len(built) == 4


async def test_dreame_unload_purges_the_cache(hass: HomeAssistant, hass_ws_client, setup, dreame) -> None:
    from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange
    from homeassistant.helpers.dispatcher import async_dispatcher_send

    from custom_components.vacuum_map.const import DATA_DREAME

    client = await hass_ws_client(hass)
    await _subscribe(client)
    cache = hass.data[DOMAIN][DATA_DREAME]
    assert cache._cache
    dreame.entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    async_dispatcher_send(hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, dreame.entry)
    assert (await client.receive_json())["event"] == {"reset": True}
    assert not cache._cache
    dreame.entry.mock_state(hass, ConfigEntryState.LOADED)


async def test_subscribe_sends_the_app_rotation_and_a_docked_robot(
    hass: HomeAssistant, hass_ws_client, setup, dreame
) -> None:
    dreame.current.rotation = 90
    dreame.current.robot_position = None
    dreame.device.status.docked = True
    client = await hass_ws_client(hass)
    event = await _subscribe(client)
    assert event["geometry"]["rotation"] == 270
    assert event["live"]["robot"] == {"x": 4.0, "y": 8.0, "a": 0}
    # A new array of the same pixels: nothing sent again
    dreame.current.pixel_type = pixels(apartment())
    dreame.notify()
    dreame.current.rotation = 0
    dreame.notify()
    event = (await client.receive_json())["event"]
    assert event["geometry"]["rotation"] == 0


async def test_the_map_follows_the_right_to_read_the_vacuum(
    hass: HomeAssistant, hass_ws_client, hass_admin_user, setup, dreame
) -> None:
    client = await hass_ws_client(hass)
    hass_admin_user.groups = []
    for policy, allowed in (({"entity_ids": {"light.other": True}}, False), ({"entity_ids": {ENTITY: True}}, True)):
        hass_admin_user.mock_policy({"entities": policy})
        for command in ("maps", "subscribe"):
            await client.send_json_auto_id({"type": f"{DOMAIN}/{command}", "entity_id": ENTITY})
            answer = await client.receive_json()
            assert answer["success"] is allowed, command
