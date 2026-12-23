"""Eufy Clean robots: the map its integration decoded, turned into the same payload as a Roborock map."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vacuum_map import eufy as module
from custom_components.vacuum_map.const import DATA_EUFY, DOMAIN
from custom_components.vacuum_map.eufy import RobotTrack, build_grid, live_payload, payload, read_pixels
from custom_components.vacuum_map.geometry import FLOOR, OUTSIDE, WALL, vectorize

from .eufy_maps import (
    HEIGHT,
    ORIGIN,
    WIDTH,
    FakeEufyCoordinator,
    apartment,
    local_state,
    map_data,
    mask,
    realtime,
)

ENTITY = "vacuum.s1"
SIGNAL = "robovac_mqtt_eufy1_map_updated"


def _at(grid, x: int, y: int) -> int:
    return grid.labels[y * grid.width + x]


def test_room_mask_alone_from_room_zero() -> None:
    """An S1 Pro: its rooms are numbered from 0, which is the outside of a grid; the card gets Eufy's numbers."""
    grid = build_grid(read_pixels(map_data()))
    assert (grid.width, grid.height) == (WIDTH, HEIGHT)
    assert _at(grid, 1, 1) == OUTSIDE  # the top left corner: rows are turned top-down
    assert (_at(grid, 5, 5), _at(grid, 15, 5)) == (1, 2)
    assert _at(grid, 0, 0) == WALL and _at(grid, 11, 2) == WALL
    geometry = payload(vectorize(grid), {0: "Living Room"})
    assert [(room["id"], room["name"]) for room in geometry["rooms"]] == [(0, "Living Room"), (1, "Room 2")]
    # A position is that of the centre of a pixel: the map's origin is that of its bottom left one
    assert grid.to_image(ORIGIN[0] * 10, ORIGIN[1] * 10) == pytest.approx((0.5, HEIGHT - 0.5))


def test_rooms_without_a_list_start_at_one() -> None:
    """No room listed: byte 0 is empty space, as Eufy Clean draws it."""
    data = map_data(room_names={}, room_pixels=mask(apartment(), shift=1))
    assert set(vectorize(build_grid(read_pixels(data))).rooms) == {2, 3}
    grid = build_grid(read_pixels(map_data(room_names={})))
    assert (_at(grid, 5, 5), _at(grid, 15, 5)) == (FLOOR, 2)


def test_realtime_pixels_with_the_rooms_of_the_mask() -> None:
    rows = apartment()
    rows[5][5] = (0, 1)  # furniture seen since the rooms were saved
    data = map_data(raw_pixels=realtime(rows))
    grid = build_grid(read_pixels(data))
    assert (_at(grid, 4, 5), _at(grid, 5, 5), _at(grid, 15, 5), _at(grid, 1, 1)) == (1, WALL, 2, OUTSIDE)
    # No room mask yet (first clean): the whole floor is one room
    data = map_data(raw_pixels=realtime(rows), room_pixels=None, room_names={})
    grid = build_grid(read_pixels(data))
    assert (_at(grid, 4, 5), _at(grid, 15, 5), _at(grid, 0, 0)) == (1, 1, WALL)
    assert list(vectorize(grid).rooms) == [1]


@pytest.mark.parametrize("sign", [1, -1])
def test_map_grown_since_the_rooms_were_saved(sign: int) -> None:
    """The map got 6 columns at its left and 3 rows at its bottom: the rooms stay on their floor, whichever way the
    mask's origin is given."""
    rows = [[(60, 0)] * 6 + row for row in apartment()] + [[(60, 0)] * (WIDTH + 6)] * 3
    data = map_data(
        raw_pixels=realtime(rows),
        width=WIDTH + 6,
        height=HEIGHT + 3,
        origin_x=ORIGIN[0] - sign * 30,
        origin_y=ORIGIN[1] - sign * 15,
    )
    grid = build_grid(read_pixels(data))
    expected = build_grid(read_pixels(map_data(raw_pixels=realtime(apartment()))))
    assert [_at(grid, x + 6, y) for y in range(HEIGHT) for x in range(WIDTH)] == expected.labels


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("columns", [4, 7, 14])
def test_map_grown_with_little_of_the_home_seen(columns: int, sign: int) -> None:
    """The robot has only been in the first columns: its walls tell where the rooms are, those not seen yet stay."""
    seen = [[pixel if x < columns else (60, 0) for x, pixel in enumerate(row)] for row in apartment()]
    data = map_data(
        raw_pixels=realtime([[(60, 0)] * 2 + row for row in seen]), width=WIDTH + 2, origin_x=ORIGIN[0] - sign * 10
    )
    grid = build_grid(read_pixels(data))
    expected = build_grid(read_pixels(map_data()))
    assert [_at(grid, x + 2, y) for y in range(HEIGHT) for x in range(WIDTH)] == expected.labels


def test_dock_and_trail_stay_in_place_when_the_map_grows() -> None:
    robot = FakeEufyCoordinator()
    track = RobotTrack()
    track.update(robot)
    # 4 columns more at the left, with two new points: one in pixels of the map before, one of the map now
    rows = [[(60, 0)] * 4 + row for row in apartment()]
    left = ORIGIN[0] - 20
    robot._map_data = map_data(
        room_pixels=mask(rows), width=WIDTH + 4, room_outline_width=WIDTH + 4, origin_x=left, room_outline_origin_x=left
    )
    robot._robot_trail += [(12, 8), (16, 7)]
    robot._robot_pixel = (16, 7)
    live = live_payload(build_grid(read_pixels(robot._map_data)), robot, track)
    assert live["charger"] == {"x": 6.5, "y": 9.5}  # 2.5 before
    assert live["path"] == [[12.5, 7.5, 16.5, 7.5, 16.5, 2.5, 16.5, 3.5, 16.5, 4.5]]
    assert live["robot"] == {"x": 16.5, "y": 4.5}
    # A new cleaning, docked elsewhere: started again, in pixels of the map now
    robot._robot_trail = [(5, 5), (8, 5)]
    robot._dock_pixel = (5, 5)
    live = live_payload(build_grid(read_pixels(robot._map_data)), robot, track)
    assert live["path"] == [[5.5, 6.5, 8.5, 6.5]] and live["charger"] == {"x": 5.5, "y": 6.5}


def test_local_path_goes_on() -> None:
    """Only the new points are read, and what was sent before does not change."""
    state = local_state()
    robot = FakeEufyCoordinator(p2p=SimpleNamespace(state=state))
    grid = build_grid(read_pixels(robot._map_data))
    track = RobotTrack()
    before = live_payload(grid, robot, track)
    sent = [line[:] for line in before["path"]]
    state.path += [(10, 5, 1), (10, 10, 1)]
    after = live_payload(grid, robot, track)
    assert before["path"] == sent and after["path"] != sent
    whole = live_payload(grid, robot)
    assert (after["path"], after["mop_path"]) == (whole["path"], whole["mop_path"])
    state.path = [(0, 0, 0x10), (5, 0, 0)]
    assert live_payload(grid, robot, track)["path"] == [[10.5, 5.5, 11.5, 5.5]]


def test_rooms_without_a_name() -> None:
    """Numbered from 1: called by their number, the one of the `rooms` option."""
    data = map_data(room_names={}, room_pixels=mask(apartment(), shift=1))
    geometry = payload(vectorize(build_grid(read_pixels(data))), {})
    assert [(room["id"], room["name"]) for room in geometry["rooms"]] == [(1, "Room 1"), (2, "Room 2")]


def test_mask_larger_than_the_map_is_cut() -> None:
    """A room mask that starts before the map and ends after it: read at the right place."""
    rows = [row[4:18] for row in apartment()[2:10]]
    data = map_data(raw_pixels=realtime(rows), width=14, height=8, origin_x=ORIGIN[0] + 20, origin_y=ORIGIN[1] + 10)
    grid = build_grid(read_pixels(data))
    expected = build_grid(read_pixels(map_data()))
    assert grid.labels == [_at(expected, x + 4, y + 2) for y in range(8) for x in range(14)]


def test_other_resolutions_are_resampled() -> None:
    data = map_data(resolution=10)
    grid = build_grid(read_pixels(data))
    assert (grid.width, grid.height) == (WIDTH * 2, HEIGHT * 2)
    assert grid.to_image(ORIGIN[0] * 10, ORIGIN[1] * 10) == pytest.approx((1, HEIGHT * 2 - 1))


def test_unusable_maps() -> None:
    assert read_pixels(None) is None
    assert read_pixels(SimpleNamespace(width=3)) is None  # another shape of map: none drawn, no error
    assert read_pixels(map_data(width=0)) is None
    assert read_pixels(map_data(room_pixels=None)) is None
    assert read_pixels(map_data(room_pixels=b"\x02")) is None  # cut short
    assert build_grid(read_pixels(map_data(width=2001))) is None


def test_live_over_mqtt() -> None:
    robot = FakeEufyCoordinator()
    grid = build_grid(read_pixels(robot._map_data))
    live = live_payload(grid, robot)
    assert live["robot"] == {"x": 12.5, "y": 2.5}
    assert live["charger"] == {"x": 2.5, "y": 9.5}
    assert live["room"] == 1
    assert live["path"] == [[8.5, 7.5, 12.5, 7.5, 12.5, 2.5]]
    # (0, 0) cm is 10 pixels right and 6 up of the origin's pixel
    assert live["no_go"] == [[10.5, 5.5, 12.5, 5.5, 12.5, 3.5, 10.5, 3.5]]
    assert live["virtual_walls"] == [[10.5, 5.5, 10.5, 1.5]]
    assert live["mop_path"] == live["no_mop"] == live["obstacles"] == []
    robot.data.activity = "docked"
    live = live_payload(grid, robot)
    assert live["robot"] == live["charger"] and live["room"] == 0  # room 0, not « no room »
    robot._robot_pixel = robot._dock_pixel = None
    robot._robot_trail = []
    live = live_payload(grid, robot)
    assert live["robot"] is None and live["charger"] is None and live["room"] is None and live["path"] == []


def test_live_over_the_local_connection() -> None:
    robot = FakeEufyCoordinator(p2p=SimpleNamespace(state=local_state()), _robot_pixel=None, _robot_trail=[])
    grid = build_grid(read_pixels(robot._map_data))
    live = live_payload(grid, robot)
    assert live["robot"] == {"x": 12.5, "y": 2.5, "a": 90.0}
    assert live["charger"] == {"x": 2.5, "y": 9.5, "a": 0.0}
    assert live["path"] == [[10.5, 5.5, 12.5, 5.5, 12.5, 2.5, 14.5, 2.5, 16.5, 2.5], [10.5, 4.5, 11.5, 4.5]]
    assert live["mop_path"] == [[12.5, 5.5, 12.5, 2.5, 14.5, 2.5]]
    assert live["obstacles"] == [{"x": 11.5, "y": 4.5, "type": "Pet waste"}]
    robot.data.charging = True
    assert live_payload(grid, robot)["robot"] == live["charger"]
    # Points too far apart are not joined
    robot.p2p.state = local_state(path=[(0, 0, 0), (10, 0, 0), (90, 0, 0), (100, 0, 0)])
    assert len(live_payload(grid, robot)["path"]) == 2


def test_a_coordinator_of_another_shape_gives_no_robot() -> None:
    """Private attributes renamed by a later Eufy Clean: the map without its robot, never an error."""
    grid = build_grid(read_pixels(map_data()))
    live = live_payload(grid, SimpleNamespace(device_id="x"))
    assert live["robot"] is None and live["path"] == [] and live["no_go"] == []
    assert module.map_data_of(SimpleNamespace()) is None
    assert module.room_names(SimpleNamespace()) == {}


@pytest.fixture
def eufy(hass: HomeAssistant):
    # The real integration is not installed: mark it as set up, the fake entry stands for it
    hass.config.components.add("robovac_mqtt")
    entry = MockConfigEntry(domain="robovac_mqtt", title="Eufy")
    entry.add_to_hass(hass)
    coordinator = FakeEufyCoordinator()
    other = FakeEufyCoordinator("eufy2", receives_map=False, connection_type="cloud", _map_data=None)
    hass.data.setdefault("robovac_mqtt", {})[entry.entry_id] = {"coordinators": [other, coordinator]}
    entry.mock_state(hass, ConfigEntryState.LOADED)
    for device_id, name in (("eufy1", "s1"), ("eufy2", "old")):
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={("robovac_mqtt", device_id)}
        )
        er.async_get(hass).async_get_or_create(
            "vacuum", "robovac_mqtt", device_id, config_entry=entry, device_id=device.id, suggested_object_id=name
        )
    coordinator.entry = entry
    yield coordinator
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.fixture
async def setup(hass: HomeAssistant, eufy: FakeEufyCoordinator) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Vacuum Map")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_config_flow_accepts_eufy_alone(hass: HomeAssistant, eufy: FakeEufyCoordinator) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"


async def test_maps(hass: HomeAssistant, hass_ws_client, setup, eufy) -> None:
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/maps", "entity_id": ENTITY})
    assert (await client.receive_json())["result"] == [{"map": 0, "name": "", "current": True}]
    # A robot followed through Tuya's cloud: no map ever comes
    for number, command in ((2, "maps"), (3, "subscribe")):
        await client.send_json({"id": number, "type": f"{DOMAIN}/{command}", "entity_id": "vacuum.old"})
        assert (await client.receive_json())["error"]["code"] == "not_found"


async def _subscribe(client, **extra: Any) -> dict[str, Any]:
    await client.send_json({"id": 5, "type": f"{DOMAIN}/subscribe", "entity_id": ENTITY, **extra})
    msg = await client.receive_json()
    assert msg["success"], msg
    return (await client.receive_json())["event"]


async def test_subscribe_sends_geometry_then_live_updates(hass: HomeAssistant, hass_ws_client, setup, eufy) -> None:
    client = await hass_ws_client(hass)
    event = await _subscribe(client)
    assert event["map"] == 0
    assert [(room["id"], room["name"]) for room in event["geometry"]["rooms"]] == [(0, "Living Room"), (1, "Kitchen")]
    assert event["live"]["robot"] == {"x": 12.5, "y": 2.5}

    # The robot moves: Eufy Clean says so by its dispatcher signal, not by its coordinator
    eufy._robot_pixel = (13, 9)
    async_dispatcher_send(hass, SIGNAL)
    event = (await client.receive_json())["event"]
    assert "geometry" not in event
    assert event["live"]["robot"]["x"] == 13.5

    # Nothing of the map changed: nothing sent; docked, told by the coordinator: the robot on its dock
    eufy.notify()
    eufy.data.activity = "docked"
    eufy.notify()
    event = (await client.receive_json())["event"]
    assert event["live"]["robot"] == event["live"]["charger"]

    # A room renamed, then new pixels: the geometry again
    eufy._map_data = map_data(room_names={0: "Living Room", 1: "Dining room"})
    async_dispatcher_send(hass, SIGNAL)
    event = (await client.receive_json())["event"]
    assert [room["name"] for room in event["geometry"]["rooms"]] == ["Living Room", "Dining room"]
    rows = apartment()
    rows[4][11] = rows[5][11] = rows[6][11] = (62, 1)
    eufy._map_data = map_data(room_pixels=mask(rows))
    async_dispatcher_send(hass, SIGNAL)
    assert "geometry" in (await client.receive_json())["event"]

    await client.send_json({"id": 6, "type": "unsubscribe_events", "subscription": 5})
    assert (await client.receive_json())["success"]
    assert eufy.listeners == []


async def test_map_arriving_after_the_card(hass: HomeAssistant, hass_ws_client, setup, eufy) -> None:
    """No map before the first clean: the card waits, and gets it when it comes."""
    eufy._map_data = None
    client = await hass_ws_client(hass)
    await client.send_json({"id": 5, "type": f"{DOMAIN}/subscribe", "entity_id": ENTITY})
    assert (await client.receive_json())["success"]
    eufy._map_data = map_data()
    async_dispatcher_send(hass, SIGNAL)
    assert "geometry" in (await client.receive_json())["event"]


async def test_followed_without_a_card(hass: HomeAssistant, setup, eufy) -> None:
    track = hass.data[DOMAIN][DATA_EUFY].track(eufy)
    assert len(track.trail) == 3
    eufy._robot_trail.append((12, 8))
    async_dispatcher_send(hass, SIGNAL)
    await hass.async_block_till_done()
    assert len(track.trail) == 4
    # Unloaded: no longer followed, and again once loaded
    for state, points in ((ConfigEntryState.NOT_LOADED, 4), (ConfigEntryState.LOADED, 6)):
        eufy.entry.mock_state(hass, state)
        async_dispatcher_send(hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, eufy.entry)
        await hass.async_block_till_done()
        eufy._robot_trail.append((12, 7))
        async_dispatcher_send(hass, SIGNAL)
        await hass.async_block_till_done()
        assert len(track.trail) == points


async def test_unload_resets_subscriptions_and_the_cache(hass: HomeAssistant, hass_ws_client, setup, eufy) -> None:
    client = await hass_ws_client(hass)
    await _subscribe(client)
    cache = hass.data[DOMAIN][DATA_EUFY]
    assert cache._cache
    eufy.entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    async_dispatcher_send(hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, eufy.entry)
    assert (await client.receive_json())["event"] == {"reset": True}
    assert eufy.listeners == [] and not cache._cache
    await client.send_json({"id": 7, "type": f"{DOMAIN}/maps", "entity_id": ENTITY})
    assert (await client.receive_json())["error"]["code"] == "not_found"
    eufy.entry.mock_state(hass, ConfigEntryState.LOADED)


async def test_same_pixels_are_not_rebuilt(hass: HomeAssistant, monkeypatch) -> None:
    built = []
    real = module.build_map
    monkeypatch.setattr(module, "build_map", lambda *args: built.append(1) or real(*args))
    cache = module.EufyCache()
    first = await cache.async_get(hass, ENTITY, map_data())
    assert await cache.async_get(hass, ENTITY, map_data()) is first
    assert len(built) == 1
    # One more room listed: its pixels are no longer plain floor
    await cache.async_get(hass, ENTITY, map_data(room_names={0: "Living Room"}))
    assert len(built) == 2


async def test_diagnostics(hass: HomeAssistant, setup, eufy) -> None:
    from custom_components.vacuum_map.diagnostics import async_get_config_entry_diagnostics

    robots = {robot["connection"]: robot for robot in (await async_get_config_entry_diagnostics(hass, setup))["eufy"]}
    assert robots["cloud"]["has_map"] is False and robots["cloud"]["receives_map"] is False
    robot = robots["mqtt"]
    assert robot["model"] == "T2351" and robot["size"] == [WIDTH, HEIGHT] and robot["rooms"] == {0: 1, 1: 1}
    assert robot["dimensions"] == [WIDTH, HEIGHT, *ORIGIN, 5] and robot["room_ids"] == [0, 1]
    assert robot["mask_gzip_base64"] and robot["live"]["path_points"] == 3
    assert "Living Room" not in str(robot)
