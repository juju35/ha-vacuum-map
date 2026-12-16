"""Roomba+ robots: rooms drawn from the outlines of its room map, the robot and its path from its tracker."""

from __future__ import annotations

import asyncio
import copy
import json
from pathlib import Path
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vacuum_map import roomba_plus as rp
from custom_components.vacuum_map.const import DOMAIN
from custom_components.vacuum_map.geometry import vectorize
from custom_components.vacuum_map.roomba_plus import build_grid, calibration, read_source

VACUUM = "vacuum.roomba"
ROOMS_MAP = "image.roomba_rooms_map"
TRACKER = "device_tracker.roomba"

# Roomba+'s picture: 1 px = 20 mm, y up in the robot's frame, down in the picture
CALIBRATION = [
    {"vacuum": {"x": 0, "y": 0}, "map": {"x": 100, "y": 200}},
    {"vacuum": {"x": 1000, "y": 0}, "map": {"x": 150, "y": 200}},
    {"vacuum": {"x": 0, "y": 1000}, "map": {"x": 100, "y": 150}},
]
ROOMS = {
    "Living room": {
        "room_id": "living_room",
        "region_id": "1",
        "name": "Living room",
        "outline": [[0, 0], [4000, 0], [4000, 3000], [0, 3000]],
        "x": 2000,
        "y": 1500,
        "icon": "mdi:sofa",
    },
    "Kitchen": {
        "room_id": "kitchen",
        "region_id": "2",
        "name": "Kitchen",
        "outline": [[4000, 0], [6000, 0], [6000, 3000], [4000, 3000]],
        "x": 5000,
        "y": 1500,
        "icon": "mdi:fridge",
    },
}


def test_calibration_solves_the_three_points() -> None:
    a, b, c, d, e, f = calibration(CALIBRATION)
    assert (round(a, 6), round(b, 6), round(c, 6)) == (0.05, 0, 100)
    assert (round(d, 6), round(e, 6), round(f, 6)) == (0, -0.05, 200)
    assert calibration(CALIBRATION[:2]) is None
    # Three points on a line place nothing
    assert calibration([{"vacuum": {"x": i, "y": i}, "map": {"x": i, "y": i}} for i in range(3)]) is None


def _grid(attributes: dict[str, Any]):
    source = read_source(attributes)
    return build_grid(source) if source is not None else None


def test_build_grid_draws_the_outlines_at_50_mm_a_pixel() -> None:
    grid, names, icons = _grid({"rooms": ROOMS, "calibration_points": CALIBRATION})
    assert names == {1: "Living room", 2: "Kitchen"}
    assert icons == {1: "mdi:sofa", 2: "mdi:fridge"}
    # 6 m × 3 m at 50 mm a pixel, and 4 px around for the walls
    assert (grid.width, grid.height) == (128, 68)
    # The robot's frame is y up: 1 m right and 1 m up from the corner of the living room
    assert grid.to_image(1000, 1000) == pytest.approx((24, 44))
    geometry = vectorize(grid)
    assert geometry.areas == {1: 12.0, 2: 6.0}
    assert geometry.walls and set(geometry.rooms) == {1, 2}
    assert geometry.centers[1] == (43.5, 33.5)


def test_build_grid_without_calibration_or_rooms() -> None:
    grid, _, _ = _grid({"rooms": ROOMS})
    # mm as they are, y up: same shape
    assert (grid.width, grid.height) == (128, 68)
    assert read_source({"rooms": {}}) is None
    assert read_source({"rooms": {"x": {"outline": [[0, 0], [1, 1]]}}}) is None
    assert read_source({}) is None
    # A broken attribute does not draw a huge map: more than 50 m across
    huge = {"Big": {"outline": [[0, 0], [60000, 0], [60000, 60000]]}}
    assert _grid({"rooms": huge}) is None


def test_room_numbers_are_the_region_ids() -> None:
    """Renamed or reordered rooms keep their number: the Roomba+ region id, when every room has a distinct one."""
    reordered = {
        "Kitchen": {**ROOMS["Kitchen"], "region_id": "17"},
        "Lounge": {**ROOMS["Living room"], "name": "Lounge", "region_id": 4},
    }
    _, names, icons = _grid({"rooms": reordered, "calibration_points": CALIBRATION})
    assert names == {17: "Kitchen", 4: "Lounge"}
    assert icons == {17: "mdi:fridge", 4: "mdi:sofa"}
    # A missing, repeated or unusable region id: numbered by rank instead
    for bad in (None, "1", "x", 0, 10**6, True):
        rooms = {"A": {**ROOMS["Living room"], "region_id": "1"}, "B": {**ROOMS["Kitchen"], "region_id": bad}}
        _, names, _ = _grid({"rooms": rooms})
        assert names == {1: "Living room", 2: "Kitchen"}, bad


def test_overlapping_and_crossed_outlines() -> None:
    # Overlapping rooms: the later one wins where they overlap; both are drawn
    overlap = {
        "A": {"name": "A", "region_id": 1, "outline": [[0, 0], [2000, 0], [2000, 2000], [0, 2000]]},
        "B": {"name": "B", "region_id": 2, "outline": [[1000, 0], [3000, 0], [3000, 2000], [1000, 2000]]},
    }
    geometry = vectorize(_grid({"rooms": overlap})[0])
    assert geometry.areas == {1: 2.0, 2: 4.0}
    # A crossed outline (bow tie) is filled even-odd: its two triangles, no error
    bowtie = {"X": {"name": "X", "outline": [[0, 0], [2000, 2000], [2000, 0], [0, 2000]]}}
    grid, _, _ = _grid({"rooms": bowtie})
    assert 0 < vectorize(grid).areas[1] < 4.0
    # A concave room (L-shaped)
    ell = {"L": {"name": "L", "outline": [[0, 0], [3000, 0], [3000, 1000], [1000, 1000], [1000, 3000], [0, 3000]]}}
    assert vectorize(_grid({"rooms": ell})[0]).areas[1] == 5.0


def test_limits_on_hostile_attributes() -> None:
    """At most 5,000 points in all and 100 rooms: a huge attribute is cut, quickly."""
    import time

    zigzag = [[i * 9, (i % 2) * 49000] for i in range(5000)]
    rooms = {f"R{i}": {"name": f"R{i}", "outline": zigzag} for i in range(150)}
    source = read_source({"rooms": rooms})
    assert sum(len(room[3]) for room in source.rooms) <= 5000
    assert len(source.rooms) <= 100
    started = time.monotonic()
    _grid({"rooms": rooms})
    assert time.monotonic() - started < 20


def test_read_source_copies_the_attributes() -> None:
    """The source is plain tuples, equal for equal attributes (the cache key), independent of the state's objects."""
    rooms = copy.deepcopy(ROOMS)
    first = read_source({"rooms": rooms, "calibration_points": CALIBRATION})
    assert first == read_source({"rooms": ROOMS, "calibration_points": CALIBRATION})
    hash(first)
    rooms["Kitchen"]["outline"].append([5000, 1000])  # changed in place afterwards
    assert first != read_source({"rooms": rooms, "calibration_points": CALIBRATION})


@pytest.fixture
def roomba(hass: HomeAssistant):
    hass.config.components.add("roomba_plus")
    entry = MockConfigEntry(domain="roomba_plus", title="Roomba")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    device = dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, identifiers={("roomba_plus", "b1")})
    registry = er.async_get(hass)
    for domain, object_id in (("vacuum", "roomba"), ("image", "roomba_rooms_map"), ("device_tracker", "roomba")):
        registry.async_get_or_create(
            domain,
            "roomba_plus",
            f"b1_{object_id}",
            config_entry=entry,
            device_id=device.id,
            suggested_object_id=object_id,
        )
    hass.states.async_set(VACUUM, "docked")
    hass.states.async_set(ROOMS_MAP, "2026-12-02T10:00:00", {"rooms": ROOMS, "calibration_points": CALIBRATION})
    hass.states.async_set(TRACKER, "home", {"map_x_mm": 200, "map_y_mm": 200})
    yield entry
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.fixture
async def setup(hass: HomeAssistant, roomba: MockConfigEntry) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Vacuum Map")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_config_flow_with_roomba_plus(hass: HomeAssistant, roomba: MockConfigEntry) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"


async def test_maps(hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry) -> None:
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/maps", "entity_id": VACUUM})
    msg = await client.receive_json()
    assert msg["result"] == [{"map": 0, "name": "", "current": True}]


async def _event(client) -> dict[str, Any]:
    return (await client.receive_json())["event"]


async def test_subscribe_rooms_robot_and_path(hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry) -> None:
    client = await hass_ws_client(hass)
    await client.send_json({"id": 5, "type": f"{DOMAIN}/subscribe", "entity_id": VACUUM})
    assert (await client.receive_json())["success"]
    event = await _event(client)
    geometry = event["geometry"]
    assert [room["name"] for room in geometry["rooms"]] == ["Living room", "Kitchen"]
    assert [room["icon"] for room in geometry["rooms"]] == ["mdi:sofa", "mdi:fridge"]
    assert geometry["size"] == [128, 68]
    live = event["live"]
    # Docked at (200, 200) mm: the robot is there, and so is the dock
    assert live["robot"] == {"x": 8.0, "y": 60.0}
    assert live["charger"] == {"x": 8.0, "y": 60.0}
    assert live["room"] == 1
    assert live["path"] == []

    # It starts cleaning and moves to the kitchen: the path follows, the geometry is not sent again
    hass.states.async_set(VACUUM, "cleaning")
    await _event(client)
    hass.states.async_set(TRACKER, "not_home", {"map_x_mm": 5000, "map_y_mm": 1000})
    event = await _event(client)
    assert "geometry" not in event
    assert event["live"]["room"] == 2
    assert event["live"]["path"] == [[8.0, 60.0, 104.0, 44.0]]
    assert event["live"]["charger"] == {"x": 8.0, "y": 60.0}

    # A new room map: the geometry again
    rooms = dict(ROOMS)
    rooms.pop("Kitchen")
    hass.states.async_set(ROOMS_MAP, "2026-12-02T11:00:00", {"rooms": rooms, "calibration_points": CALIBRATION})
    event = await _event(client)
    assert [room["name"] for room in event["geometry"]["rooms"]] == ["Living room"]


async def test_new_cleaning_starts_a_new_path(hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry) -> None:
    client = await hass_ws_client(hass)
    await client.send_json({"id": 5, "type": f"{DOMAIN}/subscribe", "entity_id": VACUUM})
    await client.receive_json()
    await _event(client)
    for entity, state, attributes in (
        (VACUUM, "cleaning", {}),
        (TRACKER, "not_home", {"map_x_mm": 1000, "map_y_mm": 1000}),
        (VACUUM, "docked", {}),
        (VACUUM, "cleaning", {}),
    ):
        hass.states.async_set(entity, state, attributes)
        await hass.async_block_till_done()
    follower = hass.data[DOMAIN]["roomba"]
    assert follower.path(VACUUM) == [1000.0, 1000.0]


async def test_diagnostics(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    from custom_components.vacuum_map.diagnostics import async_get_config_entry_diagnostics

    robot = (await async_get_config_entry_diagnostics(hass, setup))["roomba_plus"][0]
    assert robot["size"] == [128, 68]
    assert robot["rooms"] == {1: 1, 2: 1}
    assert robot["has_tracker_position"] is True
    assert len(robot["outlines"]) == 2


async def test_path_is_followed_without_a_card(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """Followed from the setup: a card opened mid-cleaning gets the whole path."""
    for entity, state, attributes in (
        (VACUUM, "cleaning", {}),
        (TRACKER, "not_home", {"map_x_mm": 1000, "map_y_mm": 1000}),
        (TRACKER, "not_home", {"map_x_mm": 1010, "map_y_mm": 1000}),  # under 50 mm: not kept
    ):
        hass.states.async_set(entity, state, attributes)
        await hass.async_block_till_done()
    assert hass.data[DOMAIN]["roomba"].path(VACUUM) == [200.0, 200.0, 1000.0, 1000.0]


async def test_tracker_enabled_later_is_followed(hass: HomeAssistant, roomba: MockConfigEntry) -> None:
    registry = er.async_get(hass)
    registry.async_update_entity(TRACKER, disabled_by=er.RegistryEntryDisabler.USER)
    entry = MockConfigEntry(domain=DOMAIN, title="Vacuum Map")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    follower = hass.data[DOMAIN]["roomba"]
    hass.states.async_set(VACUUM, "cleaning")
    await hass.async_block_till_done()
    hass.states.async_set(TRACKER, "not_home", {"map_x_mm": 1000, "map_y_mm": 1000})
    await hass.async_block_till_done()
    assert follower.path(VACUUM) == []  # the tracker is not followed while disabled
    registry.async_update_entity(TRACKER, disabled_by=None)
    await hass.async_block_till_done()
    hass.states.async_set(TRACKER, "not_home", {"map_x_mm": 2000, "map_y_mm": 1000})
    await hass.async_block_till_done()
    assert follower.path(VACUUM)[-2:] == [2000.0, 1000.0]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def _subscribed(hass: HomeAssistant, hass_ws_client) -> tuple[Any, dict[str, Any]]:
    client = await hass_ws_client(hass)
    await client.send_json({"id": 5, "type": f"{DOMAIN}/subscribe", "entity_id": VACUUM})
    assert (await client.receive_json())["success"]
    return client, await _event(client)


async def test_name_or_icon_change_sends_the_geometry_again(
    hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry
) -> None:
    client, _ = await _subscribed(hass, hass_ws_client)
    rooms = copy.deepcopy(ROOMS)
    rooms["Kitchen"]["icon"] = "mdi:stove"
    hass.states.async_set(ROOMS_MAP, "2026-12-02T11:00:00", {"rooms": rooms, "calibration_points": CALIBRATION})
    event = await _event(client)
    assert [room.get("icon") for room in event["geometry"]["rooms"]] == ["mdi:sofa", "mdi:stove"]
    rooms = copy.deepcopy(rooms)  # new attributes, as Roomba+ gives them (Home Assistant keeps equal ones)
    rooms["Kitchen"]["name"] = "Cuisine"
    hass.states.async_set(ROOMS_MAP, "2026-12-02T12:00:00", {"rooms": rooms, "calibration_points": CALIBRATION})
    event = await _event(client)
    assert [room["name"] for room in event["geometry"]["rooms"]] == ["Living room", "Cuisine"]
    # The same rooms again (a new picture): live part only
    hass.states.async_set(ROOMS_MAP, "2026-12-02T13:00:00", {"rooms": rooms, "calibration_points": CALIBRATION})
    assert "geometry" not in await _event(client)


async def test_room_map_unavailable_then_back(hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry) -> None:
    client, first = await _subscribed(hass, hass_ws_client)
    hass.states.async_set(ROOMS_MAP, "unavailable", {})
    hass.states.async_set(TRACKER, "not_home", {"map_x_mm": 1000, "map_y_mm": 1000})
    hass.states.async_set(ROOMS_MAP, "2026-12-02T11:00:00", {"rooms": ROOMS, "calibration_points": CALIBRATION})
    event = await _event(client)
    # Nothing sent while it was unavailable; back with the same rooms: no geometry again, the robot where it is now
    assert "geometry" not in event
    assert event["live"]["robot"] == {"x": 24.0, "y": 44.0}
    assert first["geometry"]


async def test_alignment_pending_keeps_the_last_calibration(
    hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry
) -> None:
    client, first = await _subscribed(hass, hass_ws_client)
    # Roomba+ drops its calibration while it aligns the map again: same orientation, nothing to send again
    hass.states.async_set(ROOMS_MAP, "2026-12-02T11:00:00", {"rooms": ROOMS, "alignment_pending": True})
    event = await _event(client)
    assert "geometry" not in event
    # The rooms are not in the robot's frame until the alignment is done: nothing is placed meanwhile
    assert first["live"]["robot"] is not None
    assert (event["live"]["robot"], event["live"]["charger"], event["live"]["path"]) == (None, None, [])
    hass.states.async_set(ROOMS_MAP, "2026-12-02T12:00:00", {"rooms": ROOMS, "alignment_pending": False})
    event = await _event(client)
    assert event["live"]["robot"] == first["live"]["robot"]


# A Roomba J9+ with Roomba+ 4.6.13 (issue #29): alignment pending, the position asked for, the room named by Roomba+
J9 = json.loads((Path(__file__).parent / "fixtures" / "roomba_plus_j9.json").read_text(encoding="utf-8"))
J9_CLEANING = {"x_mm": -1070, "y_mm": 2090, "map_x_mm": 2090, "map_y_mm": -1070, "position_source": "request"}


async def test_j9_robot_is_not_placed_until_aligned(
    hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry
) -> None:
    client, _ = await _subscribed(hass, hass_ws_client)
    hass.states.async_set(ROOMS_MAP, "2026-12-02T11:00:00", copy.deepcopy(J9))
    event = await _event(client)
    rooms = {room["id"]: room["name"] for room in event["geometry"]["rooms"]}
    assert rooms == {1: "Salon", 2: "Salle à manger", 5: "Cuisine", 6: "Vestibule", 7: "Salle de bains"}
    hass.states.async_set(VACUUM, "cleaning")
    await _event(client)
    hass.states.async_set(TRACKER, "not_home", {**J9_CLEANING, "room": "Salle de bains", "next_room": None})
    event = await _event(client)
    # Its position lies outside every room: not shown, nor its path; the room is the one Roomba+ names
    assert (event["live"]["robot"], event["live"]["path"]) == (None, [])
    assert event["live"]["room"] == 7
    # Only the start, where the robot was placed before: the position asked for is not kept
    assert hass.data[DOMAIN]["roomba"].path(VACUUM) == [200.0, 200.0]
    # A room Roomba+ names that the map does not have: no room
    hass.states.async_set(TRACKER, "not_home", {**J9_CLEANING, "room": "Garage"})
    assert (await _event(client))["live"]["room"] is None


async def test_named_room_wins_over_the_position(hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry) -> None:
    client, first = await _subscribed(hass, hass_ws_client)
    assert first["live"]["room"] == 1
    hass.states.async_set(TRACKER, "home", {"map_x_mm": 200, "map_y_mm": 200, "room": "Kitchen"})
    event = await _event(client)
    assert event["live"]["robot"] == first["live"]["robot"]
    assert event["live"]["room"] == 2


async def test_unsubscribe_and_roomba_plus_unload(
    hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry, roomba: MockConfigEntry
) -> None:
    from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange
    from homeassistant.helpers.dispatcher import async_dispatcher_send

    client, _ = await _subscribed(hass, hass_ws_client)
    await client.send_json({"id": 6, "type": "unsubscribe_events", "subscription": 5})
    assert (await client.receive_json())["success"]
    # No more events once unsubscribed
    hass.states.async_set(TRACKER, "not_home", {"map_x_mm": 1000, "map_y_mm": 1000})
    await hass.async_block_till_done()

    await client.send_json({"id": 7, "type": f"{DOMAIN}/subscribe", "entity_id": VACUUM})
    assert (await client.receive_json())["success"]
    assert (await client.receive_json())["id"] == 7
    # Roomba+ unloads: the card is told to subscribe again
    roomba.mock_state(hass, ConfigEntryState.NOT_LOADED)
    async_dispatcher_send(hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, roomba)
    assert (await client.receive_json())["event"] == {"reset": True}


async def test_unload_stops_following(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    follower = hass.data[DOMAIN]["roomba"]
    assert await hass.config_entries.async_unload(setup.entry_id)
    hass.states.async_set(VACUUM, "cleaning")
    hass.states.async_set(TRACKER, "not_home", {"map_x_mm": 3000, "map_y_mm": 1000})
    await hass.async_block_till_done()
    assert follower.path(VACUUM) == []


async def test_a_new_mission_starts_a_new_path(hass: HomeAssistant, roomba: MockConfigEntry) -> None:
    """Roomba+'s mission start time: a new value is a new mission, whatever the vacuum went through in between."""
    registry = er.async_get(hass)
    device_id = registry.async_get(VACUUM).device_id
    registry.async_get_or_create(
        "sensor",
        "roomba_plus",
        "b1_mission_start_time",
        config_entry=roomba,
        device_id=device_id,
        suggested_object_id="roomba_mission_start_time",
        translation_key="mission_start_time",
    )
    mission = "sensor.roomba_mission_start_time"
    hass.states.async_set(mission, "2026-12-02T08:00:00+00:00")
    entry = MockConfigEntry(domain=DOMAIN, title="Vacuum Map")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    follower = hass.data[DOMAIN]["roomba"]
    for entity, state, attributes in (
        (VACUUM, "cleaning", {}),
        (TRACKER, "not_home", {"map_x_mm": 1000, "map_y_mm": 1000}),
        (VACUUM, "error", {}),  # stuck, then back to cleaning: the same mission, the same path
        (VACUUM, "cleaning", {}),
    ):
        hass.states.async_set(entity, state, attributes)
        await hass.async_block_till_done()
    assert follower.path(VACUUM) == [200.0, 200.0, 1000.0, 1000.0]
    hass.states.async_set(mission, "2026-12-02T10:00:00+00:00")  # a new mission, even from an error
    await hass.async_block_till_done()
    assert follower.path(VACUUM) == [1000.0, 1000.0]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_a_removed_robot_is_forgotten(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    follower = hass.data[DOMAIN]["roomba"]
    for entity, state, attributes in (
        (VACUUM, "cleaning", {}),
        (TRACKER, "not_home", {"map_x_mm": 1000, "map_y_mm": 1000}),
    ):
        hass.states.async_set(entity, state, attributes)
        await hass.async_block_till_done()
    assert follower.path(VACUUM)
    er.async_get(hass).async_remove(VACUUM)
    await hass.async_block_till_done()
    assert follower.path(VACUUM) == []
    assert follower.dock(VACUUM) is None


async def test_tracker_renamed_resubscribes_its_cards(
    hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry
) -> None:
    client, _ = await _subscribed(hass, hass_ws_client)
    er.async_get(hass).async_update_entity(TRACKER, new_entity_id="device_tracker.roomba_renamed")
    await hass.async_block_till_done()
    assert (await client.receive_json())["event"] == {"reset": True}


async def test_only_the_cards_of_the_unloaded_integration_resubscribe(
    hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry
) -> None:
    from custom_components.vacuum_map import _end_subscriptions

    client, _ = await _subscribed(hass, hass_ws_client)
    _end_subscriptions(hass, platform="roborock")  # a Roborock entry unloads: not this Roomba+ card
    hass.states.async_set(TRACKER, "not_home", {"map_x_mm": 1000, "map_y_mm": 1000})
    assert "live" in await _event(client)
    _end_subscriptions(hass, platform="roomba_plus")
    assert (await client.receive_json())["event"] == {"reset": True}


async def test_a_room_map_too_large_is_logged_once(
    hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry, caplog: pytest.LogCaptureFixture
) -> None:
    huge = {"Big": {"name": "Big", "outline": [[0, 0], [60000, 0], [60000, 60000], [0, 60000]]}}
    hass.states.async_set(ROOMS_MAP, "2026-12-02T11:00:00", {"rooms": huge})
    client = await hass_ws_client(hass)
    await client.send_json({"id": 5, "type": f"{DOMAIN}/subscribe", "entity_id": VACUUM})
    assert (await client.receive_json())["success"]
    hass.states.async_set(TRACKER, "not_home", {"map_x_mm": 1000, "map_y_mm": 1000})
    # The drawing runs in the executor: wait for it rather than for one turn of the loop
    for _ in range(100):
        await hass.async_block_till_done()
        if "is not drawn" in caplog.text:
            break
        await asyncio.sleep(0.01)
    hass.states.async_set(TRACKER, "not_home", {"map_x_mm": 2000, "map_y_mm": 1000})
    await hass.async_block_till_done()
    await asyncio.sleep(0.05)
    assert caplog.text.count("is not drawn") == 1


async def test_only_a_vacuum_is_a_roomba(hass: HomeAssistant, roomba: MockConfigEntry) -> None:
    from custom_components.vacuum_map.roomba_plus import roomba_for_entity

    assert roomba_for_entity(hass, VACUUM) is not None
    assert roomba_for_entity(hass, ROOMS_MAP) is None
    assert roomba_for_entity(hass, TRACKER) is None


async def _add_mission_sensor(hass: HomeAssistant, roomba: MockConfigEntry) -> str:
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor",
        "roomba_plus",
        "b1_mission_start_time_2",
        config_entry=roomba,
        device_id=registry.async_get(VACUUM).device_id,
        suggested_object_id="roomba_mission_start",
        translation_key="mission_start_time",
    )
    hass.states.async_set("sensor.roomba_mission_start", "2026-12-02T08:00:00+00:00")
    return "sensor.roomba_mission_start"


async def test_an_open_card_keeps_the_mission_sensor(
    hass: HomeAssistant, hass_ws_client, roomba: MockConfigEntry
) -> None:
    """A card opening follows the robot as the registry gives it: the mission sensor stays followed, the other cards
    are not told to subscribe again."""
    mission = await _add_mission_sensor(hass, roomba)
    entry = MockConfigEntry(domain=DOMAIN, title="Vacuum Map")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    first, _ = await _subscribed(hass, hass_ws_client)
    second = await hass_ws_client(hass)
    await second.send_json({"id": 9, "type": f"{DOMAIN}/subscribe", "entity_id": VACUUM})
    assert (await second.receive_json())["success"]
    await second.receive_json()
    follower = hass.data[DOMAIN]["roomba"]
    for entity, state, attributes in (
        (VACUUM, "cleaning", {}),
        (TRACKER, "not_home", {"map_x_mm": 1000, "map_y_mm": 1000}),
        (mission, "2026-12-02T10:00:00+00:00", {}),  # a new mission while the cards are open
    ):
        hass.states.async_set(entity, state, attributes)
        await hass.async_block_till_done()
    assert follower.path(VACUUM) == [1000.0, 1000.0]
    for client in (first, second):
        events = []
        while True:
            try:
                events.append(await asyncio.wait_for(client.receive_json(), 0.2))
            except TimeoutError:
                break
        assert {"reset": True} not in [e.get("event") for e in events]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_room_map_renamed_resubscribes_its_cards(
    hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry
) -> None:
    client, _ = await _subscribed(hass, hass_ws_client)
    er.async_get(hass).async_update_entity(ROOMS_MAP, new_entity_id="image.roomba_plan")
    await hass.async_block_till_done()
    assert (await client.receive_json())["event"] == {"reset": True}


async def test_a_removed_robot_ends_its_cards(hass: HomeAssistant, hass_ws_client, setup: MockConfigEntry) -> None:
    client, _ = await _subscribed(hass, hass_ws_client)
    er.async_get(hass).async_remove(VACUUM)
    await hass.async_block_till_done()
    assert (await client.receive_json())["event"] == {"reset": True}
    follower = hass.data[DOMAIN]["roomba"]
    assert VACUUM not in follower._maps


async def test_unrelated_registry_changes_do_not_refresh(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    follower = hass.data[DOMAIN]["roomba"]
    calls = []
    follower.refresh = lambda: calls.append(1)  # type: ignore[method-assign]
    registry = er.async_get(hass)
    registry.async_get_or_create("sensor", "other", "x1", suggested_object_id="kitchen_temperature")
    registry.async_update_entity("sensor.kitchen_temperature", name="Kitchen")  # not a change that matters
    await hass.async_block_till_done()
    assert calls == []


async def test_two_cards_draw_the_map_once(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    from custom_components.vacuum_map import roomba_plus

    follower = hass.data[DOMAIN]["roomba"]
    source = roomba_plus.read_source({"rooms": ROOMS, "calibration_points": CALIBRATION})
    built = []
    original = roomba_plus.build_map

    def counting(src):
        built.append(1)
        return original(src)

    roomba_plus.build_map = counting
    try:
        first, second = await asyncio.gather(follower.async_map(VACUUM, source), follower.async_map(VACUUM, source))
    finally:
        roomba_plus.build_map = original
    assert built == [1]
    assert first is second


def _live(hass: HomeAssistant) -> dict:
    """What a card would receive now."""
    ref = rp.roomba_for_entity(hass, VACUUM)
    source = rp.read_source(hass.states.get(ROOMS_MAP).attributes)
    return rp.live_payload(hass, ref, rp.build_grid(source)[0], hass.data[DOMAIN]["roomba"], source)


async def test_a_requested_position_is_placed_in_its_frame(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """A Roomba j7+ gives no pose of its own: Roomba+ asks for it and says which frame the position is in."""
    hass.states.async_set(VACUUM, "cleaning")
    await hass.async_block_till_done()
    where = {"map_x_mm": 1000, "map_y_mm": 1000, "position_source": "request"}
    # (frame given, alignment pending) -> shown: `cloud_map` fits the rooms while pending, `pose` once aligned
    for frame, pending, shown in (
        ("cloud_map", True, True),
        ("pose", True, False),
        ("pose", False, True),
        ("cloud_map", False, False),
        (None, False, False),  # no frame (Roomba+ before it gave one): still not placed
    ):
        hass.states.async_set(ROOMS_MAP, "x", {"rooms": ROOMS, "alignment_pending": pending})
        hass.states.async_set(TRACKER, "not_home", {**where, **({"frame": frame} if frame else {})})
        await hass.async_block_till_done()
        assert (_live(hass)["robot"] is not None) is shown, (frame, pending)
    # Roomba+ 4.8.0 and later says the frame of the rooms map itself, which wins over the alignment flag
    for rooms_frame, frame, shown in (
        ("cloud_map", "cloud_map", True),
        ("pose", "cloud_map", False),
        ("pose", "pose", True),
    ):
        hass.states.async_set(ROOMS_MAP, "x", {"rooms": ROOMS, "alignment_pending": False, "frame": rooms_frame})
        hass.states.async_set(TRACKER, "not_home", {**where, "frame": frame})
        await hass.async_block_till_done()
        assert (_live(hass)["robot"] is not None) is shown, (rooms_frame, frame)


async def test_the_path_stays_until_the_next_pass_and_survives_a_restart(
    hass: HomeAssistant, roomba: MockConfigEntry, hass_storage: dict
) -> None:
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor",
        "roomba_plus",
        "b1_mission_start_time",
        config_entry=roomba,
        device_id=registry.async_get(VACUUM).device_id,
        suggested_object_id="roomba_mission_start_time",
        translation_key="mission_start_time",
    )
    mission = "sensor.roomba_mission_start_time"
    hass.states.async_set(
        ROOMS_MAP, "x", {"rooms": ROOMS, "calibration_points": CALIBRATION, "alignment_pending": True}
    )
    hass.states.async_set(mission, "2026-12-13T08:00:00+00:00")
    entry = MockConfigEntry(domain=DOMAIN, title="Vacuum Map")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    where = {"position_source": "request", "frame": "cloud_map"}

    async def put(entity: str, state: str, attributes: dict | None = None) -> None:
        hass.states.async_set(entity, state, attributes or {})
        await hass.async_block_till_done()

    await put(VACUUM, "cleaning")
    for x in (1000, 2000, 3000):
        await put(TRACKER, "not_home", {"map_x_mm": x, "map_y_mm": 1000, **where})
    drawn = _live(hass)["path"]
    assert drawn
    # Stopped: the mission is over and the tracker no longer gives a position, the path stays
    await put(VACUUM, "idle")
    await put(mission, "unknown")
    await put(TRACKER, "home")
    assert _live(hass)["path"] == drawn
    # Home Assistant restarts: it is written when it stops, and read back when the integration starts
    hass.bus.async_fire("homeassistant_final_write")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass_storage["vacuum_map.roomba_paths"]["data"][VACUUM]["path"]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _live(hass)["path"] == drawn
    # The next pass keeps it until its first position
    await put(mission, "2026-12-14T08:00:00+00:00")
    await put(VACUUM, "cleaning")
    assert _live(hass)["path"] == drawn
    await put(TRACKER, "not_home", {"map_x_mm": 500, "map_y_mm": 500, **where})
    assert hass.data[DOMAIN]["roomba"].path(VACUUM) == [500.0, 500.0]
    assert await hass.config_entries.async_unload(entry.entry_id)
