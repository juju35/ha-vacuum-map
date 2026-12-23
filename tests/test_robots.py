"""Narwal, Valetudo and Ecovacs robots: their maps turned into the same payload as a Roborock map."""

from __future__ import annotations

import base64
import gzip
import sys
import tracemalloc
from datetime import timedelta
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.vacuum_map import ecovacs, narwal, valetudo
from custom_components.vacuum_map.const import DOMAIN
from custom_components.vacuum_map.geometry import FLOOR, OUTSIDE, WALL
from custom_components.vacuum_map.pixel_map import MapStore, payload, pixel_grid

from .robot_maps import (
    HEIGHT,
    WIDTH,
    CachedMapInfoEvent,
    FakeDeebot,
    FakeNarwalCoordinator,
    MapInfoEvent,
    RoomsEvent,
    ecovacs_info,
    ecovacs_svg,
    home,
    narwal_pixels,
    narwal_state,
    valetudo_map,
    valetudo_png,
)


def _at(built, x: int, y: int) -> int:
    return built.grid.labels[y * built.grid.width + x]


def _rooms(geometry: dict[str, Any]) -> list[tuple[int, str]]:
    return [(room["id"], room["name"]) for room in geometry["rooms"]]


def test_pixel_grid() -> None:
    grid = pixel_grid([1, 1, 2, 2], 2, 2, 100)
    assert (grid.width, grid.height) == (4, 4)
    assert grid.labels == [1] * 8 + [2] * 8
    assert grid.to_image(1, 0.5) == (2, 1)
    # No room yet: the whole floor is one
    assert pixel_grid([FLOOR, WALL], 2, 1, 50).labels == [1, WALL]
    assert pixel_grid([1], 2, 2, 50) is None  # cut short
    assert pixel_grid([1] * 2001, 2001, 1, 50) is None  # more than 100 m


# --- Narwal


def test_narwal_pixels() -> None:
    built = narwal.build(narwal.read_pixels(narwal_state().map_data))
    assert (built.grid.width, built.grid.height) == (WIDTH, HEIGHT)
    assert (_at(built, 1, 1), _at(built, 0, 0), _at(built, 5, 5), _at(built, 15, 5)) == (OUTSIDE, WALL, 1, 2)
    assert _rooms(payload(built)) == [(1, "Living room"), (2, "Room 2")]
    # 60 mm a pixel, as the robots send it
    built = narwal.build(narwal.read_pixels(narwal_state(resolution=60).map_data))
    assert built.grid.width == round(WIDTH * 1.2)


def _doorway(built) -> list[int]:
    """The wall between the two rooms, from the top to the bottom."""
    return [_at(built, 11, y) for y in range(1, HEIGHT - 1)]


@pytest.mark.parametrize(
    ("resolution", "unit"), [(50, 1), (60, 1), (60, 60 / 100), (60, 60 / 10)], ids=["pixels", "60 mm", "dm", "cm"]
)
def test_narwal_doors_are_opened(resolution: int, unit: float) -> None:
    """A robot may mark the border of its rooms across the doorways too: the doors it lists are opened, whatever the
    unit it gives them in."""
    rows = home()
    for y in (4, 5, 6):
        rows[y][11] = -1
    # The door is 3 pixels of the 12th column, rows 4 to 6 from the top: 5 to 7 from the bottom, plus the map's origin
    ends = [{"1": (11 - 100) * unit, "2": (y - 55) * unit} for y in (5, 7)]
    state = narwal_state(compressed_map=narwal_pixels(rows), resolution=resolution)
    closed = narwal.build(narwal.read_pixels(state.map_data))
    state.map_data.raw = {"11": {"1": 1, "2": 2, "3": ends[0], "4": ends[1]}}
    opened = narwal.build(narwal.read_pixels(state.map_data))
    if resolution == 50:
        assert set(_doorway(closed)) == {WALL}
        assert [y for y, label in enumerate(_doorway(opened), start=1) if label > 0] == [4, 5, 6]
    assert sum(label > 0 for label in opened.grid.labels) > sum(label > 0 for label in closed.grid.labels)


def test_narwal_doors_that_fit_nothing_are_left() -> None:
    state = narwal_state()
    plain = narwal.build(narwal.read_pixels(state.map_data)).grid.digest
    far = {"1": 1, "2": 2, "3": [{"1": 9000.0, "2": 9000.0}, {"1": 9001.0, "2": 9000.0}]}
    for raw in ({}, {"11": 5}, {"11": [far]}, {"11": [{"1": 1, "2": 2}]}, {"11": [{"3": {"1": b"x", "2": 1}}]}):
        state.map_data.raw = raw
        assert narwal.build(narwal.read_pixels(state.map_data)).grid.digest == plain, raw


def test_narwal_coordinates() -> None:
    coordinate = narwal._coordinate
    assert coordinate(1.5) == 1.5 and coordinate(-3) == -3 and coordinate((1 << 64) - 89) == -89
    assert coordinate(0x3FC00000) == 1.5  # the bits of a float
    assert coordinate(True) is None and coordinate("1") is None and coordinate(float("nan")) is None


def test_narwal_unusable_maps() -> None:
    assert narwal.read_pixels(None) is None
    assert narwal.read_pixels(narwal_state(compressed_map=b"").map_data) is None
    assert narwal.read_pixels(narwal_state(width=0).map_data) is None
    assert narwal.build(narwal.read_pixels(narwal_state(compressed_map=b"no zlib").map_data)) is None


# --- Valetudo


def test_valetudo_map() -> None:
    built = valetudo.build(valetudo_png(valetudo_map()))
    assert (built.grid.width, built.grid.height) == (WIDTH, HEIGHT)
    assert (_at(built, 1, 1), _at(built, 0, 0), _at(built, 5, 5), _at(built, 15, 5)) == (OUTSIDE, WALL, 1, 2)
    assert _rooms(payload(built)) == [(16, "Living room"), (17, "Room 17")]
    live = valetudo.live(built)
    assert live["robot"] == {"x": 15.0, "y": 5.0, "a": 90}  # towards the top
    assert live["charger"] == {"x": 2.0, "y": 9.0}
    assert live["room"] == 17
    assert live["path"] == [[2.0, 9.0, 8.0, 9.0, 8.0, 5.0]]  # where it goes next is not its path
    assert live["virtual_walls"] == [[12.0, 2.0, 18.0, 2.0]]
    assert live["no_go"] == [[2.0, 2.0, 4.0, 2.0, 4.0, 4.0, 2.0, 4.0]]
    assert live["no_mop"] == [[5.0, 2.0, 7.0, 2.0, 7.0, 4.0, 5.0, 4.0]]
    assert live["obstacles"] == [{"x": 6.0, "y": 6.0, "type": "Shoes 87%"}]


def test_valetudo_segments_without_a_number() -> None:
    data = valetudo_map()
    data["layers"][1]["metaData"] = {"segmentId": "kitchen"}
    assert _rooms(payload(valetudo.build(valetudo_png(data)))) == [(17, "Room 17"), (18, "Room 18")]


def test_valetudo_pixels_of_before() -> None:
    """Each pixel rather than runs of them; a floor without segments is one room."""
    pixels = [v for y in range(10) for x in range(10) for v in (x + 5, y + 5)]
    data = valetudo_map(layers=[{"type": "floor", "metaData": {}, "pixels": pixels}])
    built = valetudo.build(valetudo_png(data))
    assert (built.grid.width, built.grid.height) == (10, 10) and set(built.grid.labels) == {1}


def test_valetudo_unusable_pictures() -> None:
    assert valetudo.build(b"\x89PNG\r\n\x1a\n") is None  # the placeholder without a map
    assert valetudo.build(b"nothing") is None
    assert valetudo.build(valetudo_png(valetudo_map(layers=[]))) is None
    assert (
        valetudo.build(valetudo_png(valetudo_map(layers=[{"type": "wall", "compressedPixels": ["a", 1, 1]}]))) is None
    )


def test_valetudo_map_too_large_is_refused_before_it_is_made() -> None:
    far = {"type": "segment", "metaData": {"segmentId": "1"}, "compressedPixels": [0, 0, 1, 7999, 7999, 1]}
    tracemalloc.start()
    assert valetudo.build(valetudo_png(valetudo_map(layers=[far]))) is None
    assert tracemalloc.get_traced_memory()[1] < 10_000_000
    tracemalloc.stop()


def test_valetudo_broken_positions_are_left_out() -> None:
    data = valetudo_map()
    data["entities"] = [{"type": "robot_position", "points": [float("nan"), 1]}, {"type": "path", "points": "ab"}]
    live = valetudo.live(valetudo.build(valetudo_png(data)))
    assert live["robot"] is None and live["path"] == []


async def test_a_broken_map_is_not_drawn(hass: HomeAssistant, caplog) -> None:
    """An error in what was sent is no error in the logs: told once, then nothing until another map comes."""
    store = MapStore()
    broken = valetudo_png(valetudo_map(pixelSize=float("nan")))
    source = ecovacs.EcovacsSource('<svg><image href="data:image/png;base64,AAAA"/></svg>', b"", (), 0)
    for _ in range(2):
        assert await store.async_get(hass, "valetudo:vacuum.a", broken, valetudo.build) is None
        assert await store.async_get(hass, "ecovacs:vacuum.b", source, ecovacs.build) is None
    assert [r.levelname for r in caplog.records if "cannot be drawn" in r.message] == ["WARNING"] * 2
    assert not [r for r in caplog.records if r.levelname == "ERROR"]
    assert await store.async_get(hass, "valetudo:vacuum.a", valetudo_png(valetudo_map()), valetudo.build)


# --- Ecovacs


@pytest.fixture
def deebot_library(monkeypatch) -> None:
    """deebot-client, as the integration loaded it."""
    events, maps, util = ModuleType("events"), ModuleType("maps"), ModuleType("util")
    events.RoomsEvent = RoomsEvent
    maps.MapInfoEvent, maps.CachedMapInfoEvent = MapInfoEvent, CachedMapInfoEvent
    util.decompress_base64_data = base64.b64decode
    monkeypatch.setitem(sys.modules, "deebot_client.events", events)
    monkeypatch.setitem(sys.modules, "deebot_client.events.map", maps)
    monkeypatch.setitem(sys.modules, "deebot_client.rs.util", util)


def test_ecovacs_pixels(deebot_library) -> None:
    source = ecovacs.read_source(FakeDeebot())
    built = ecovacs.build(source)
    assert (built.grid.width, built.grid.height) == (WIDTH, HEIGHT)
    assert (_at(built, 1, 1), _at(built, 0, 0), _at(built, 5, 5), _at(built, 15, 5)) == (OUTSIDE, WALL, 1, 2)
    assert _rooms(payload(built)) == [(5, "Living room"), (8, "Kitchen")]
    live = ecovacs.live(built)
    assert live["robot"] == {"x": 15.0, "y": 5.0} and live["room"] == 8
    assert live["charger"] == {"x": 2.0, "y": 9.0}
    # Tenths of 100 mm, y up: (-40, -15) is (-8, 3); « m » starts another line
    assert live["path"] == [[2.0, 9.0, 8.0, 9.0, 8.0, 5.0], [9.0, 4.0, 11.0, 5.0]]
    assert live["virtual_walls"] == [[12.0, 2.0, 18.0, 2.0]]
    assert live["no_mop"] == [[2.0, 2.0, 4.0, 2.0, 4.0, 4.0, 2.0, 4.0]]


def test_ecovacs_outlines_turned_by_the_app(deebot_library) -> None:
    robot = FakeDeebot()
    robot.svg = ecovacs_svg(picture=False, turned=True)
    robot.last[MapInfoEvent] = MapInfoEvent(info=base64.b64encode(ecovacs_info()).decode())
    robot.last[CachedMapInfoEvent] = CachedMapInfoEvent(
        maps=[SimpleNamespace(using=False, angle=180), SimpleNamespace(using=True, angle=90)]
    )
    source = ecovacs.read_source(robot)
    assert source.angle == 90
    built = ecovacs.build(source)
    geometry = payload(built, source.angle)
    assert _rooms(geometry) == [(5, "Living room"), (8, "Kitchen")] and geometry["rotation"] == 90
    live = ecovacs.live(built)
    # The same places as in the unturned map, 4 pixels of margin around it
    assert live["robot"] == {"x": 19.0, "y": 9.0} and live["room"] == 8
    assert live["no_mop"][0][:4] == [6.0, 6.0, 8.0, 6.0]


def test_ecovacs_without_rooms(deebot_library) -> None:
    robot = FakeDeebot()
    robot.last.clear()
    assert _rooms(payload(ecovacs.build(ecovacs.read_source(robot)))) == [(1, "Room 1")]
    robot.svg = None
    assert ecovacs.read_source(robot) is None
    robot.svg = "<svg"
    assert ecovacs.build(ecovacs.read_source(robot)) is None
    # The library changed: no map, no error
    assert ecovacs.read_source(SimpleNamespace()) is None


def test_path_lines() -> None:
    lines = ecovacs.path_lines
    assert lines("M45.58 176.12l-26.8-0.18") == [[(45.58, 176.12), pytest.approx((18.78, 175.94))]]
    assert lines("M0 0h2-1v3 1") == [[(0, 0), (2, 0), (1, 0), (1, 3), (1, 4)]]
    assert lines("M0 0l1 1z") == [[(0, 0), (1, 1)]]
    assert lines("M0 0C1 1 2 2 3 3") == [[(0, 0)]]  # a curve: not one of these paths
    assert lines("5 5") == []


# --- Through Home Assistant


def _add(hass: HomeAssistant, entry, domain: str, unique_id: str, name: str, device_id: str, **extra) -> None:
    er.async_get(hass).async_get_or_create(
        domain, entry.domain, unique_id, config_entry=entry, device_id=device_id, suggested_object_id=name, **extra
    )


@pytest.fixture
def robots(hass: HomeAssistant, deebot_library):
    """One robot of each, their real integrations being only marked as set up."""
    entries = {}
    for domain in ("narwal", "mqtt", "ecovacs"):
        hass.config.components.add(domain)
        entries[domain] = MockConfigEntry(domain=domain, title=domain, options={"map_rotation": 90})
        entries[domain].add_to_hass(hass)
        entries[domain].mock_state(hass, ConfigEntryState.LOADED)
    devices = {
        domain: dr.async_get(hass).async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(domain, "bot1")},
            manufacturer="Valetudo" if domain == "mqtt" else domain,
        )
        for domain, entry in entries.items()
    }
    narwal_robot, deebot = FakeNarwalCoordinator(), FakeDeebot()
    entries["narwal"].runtime_data = narwal_robot
    entries["ecovacs"].runtime_data = SimpleNamespace(devices=[FakeDeebot("other"), deebot])
    for domain, entry in entries.items():
        _add(hass, entry, "vacuum", "bot1", domain, devices[domain].id)
    _add(hass, entries["mqtt"], "camera", "bot1_MapData_map-data-hass", "robot_map", devices["mqtt"].id)
    _add(hass, entries["ecovacs"], "image", "bot1_map", "deebot_map", devices["ecovacs"].id, translation_key="map")

    async def picture() -> bytes | None:
        return camera.image

    camera = SimpleNamespace(image=valetudo_png(valetudo_map()), async_camera_image=picture)
    hass.data["camera"] = SimpleNamespace(get_entity={"camera.robot_map": camera}.get)
    yield SimpleNamespace(entries=entries, narwal=narwal_robot, deebot=deebot, camera=camera)
    hass.data.pop("camera")
    for entry in entries.values():
        entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


@pytest.fixture
async def setup(hass: HomeAssistant, robots) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Vacuum Map")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _subscribe(client, entity_id: str) -> dict[str, Any]:
    await client.send_json({"id": 5, "type": f"{DOMAIN}/subscribe", "entity_id": entity_id})
    msg = await client.receive_json()
    assert msg["success"], msg
    return (await client.receive_json())["event"]


async def test_config_flow_accepts_valetudo_alone(hass: HomeAssistant) -> None:
    async def start() -> str:
        return (await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"}))["type"]

    entry = MockConfigEntry(domain="mqtt")
    entry.add_to_hass(hass)
    dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, identifiers={("mqtt", "lamp")})
    assert await start() == "abort"  # MQTT is no vacuum
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("mqtt", "robot")}, manufacturer="Valetudo"
    )
    assert await start() == "form"


@pytest.mark.parametrize("domain", ["narwal", "mqtt", "ecovacs"])
async def test_one_map_each(hass: HomeAssistant, hass_ws_client, setup, domain: str) -> None:
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/maps", "entity_id": f"vacuum.{domain}"})
    assert (await client.receive_json())["result"] == [{"map": 0, "name": "", "current": True}]


async def test_narwal_live(hass: HomeAssistant, hass_ws_client, setup, robots) -> None:
    client = await hass_ws_client(hass)
    event = await _subscribe(client, "vacuum.narwal")
    assert event["geometry"]["rotation"] == 90  # the one of Narwal's own camera
    live = event["live"]
    assert live["robot"] == {"x": 15.5, "y": 6.5, "a": 90.0} and live["room"] == 2
    assert live["charger"] == {"x": 2.5, "y": 9.5}
    assert live["path"] == [[10.5, 6.5, 20.5, 6.5], [20.5, 1.5, 30.5, 1.5]]
    assert live["obstacles"] == [{"x": 5.5, "y": 6.5, "type": "Double Bed"}]
    robots.narwal.client.state.map_display_data.robot_x = -86.0
    robots.narwal.notify()
    event = (await client.receive_json())["event"]
    assert "geometry" not in event and event["live"]["robot"]["x"] == 14.5
    # Docked: told by the vacuum alone
    hass.states.async_set("vacuum.narwal", "docked")
    event = (await client.receive_json())["event"]
    assert event["live"]["robot"] == {"x": 2.5, "y": 9.5}
    rows = home()
    rows[5][5] = -1
    robots.narwal.client.state.map_data.compressed_map = narwal_pixels(rows)
    robots.narwal.client.state.map_data.rooms[1].display_name = "Kitchen"
    robots.narwal.notify()
    event = (await client.receive_json())["event"]
    assert _rooms(event["geometry"]) == [(1, "Living room"), (2, "Kitchen")]
    await client.send_json({"id": 6, "type": "unsubscribe_events", "subscription": 5})
    assert (await client.receive_json())["success"]
    assert robots.narwal.listeners == []


async def test_valetudo_live(hass: HomeAssistant, hass_ws_client, setup, robots) -> None:
    """The camera says nothing when its picture changes: it is looked at every second."""
    client = await hass_ws_client(hass)
    event = await _subscribe(client, "vacuum.mqtt")
    assert _rooms(event["geometry"]) == [(16, "Living room"), (17, "Room 17")]
    data = valetudo_map()
    data["entities"][1]["points"] = [(400 + 8) * 5, (300 + 5) * 5]
    robots.camera.image = valetudo_png(data)
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    event = (await client.receive_json())["event"]
    assert "geometry" not in event and event["live"]["robot"]["x"] == 8.0


async def test_valetudo_follows_a_change_of_the_interval(hass: HomeAssistant, hass_ws_client, setup, robots) -> None:
    client = await hass_ws_client(hass)
    await _subscribe(client, "vacuum.mqtt")
    looked = []

    async def picture() -> bytes:
        looked.append(1)
        return robots.camera.image

    robots.camera.async_camera_image = picture
    hass.config_entries.async_update_entry(setup, options={"live_interval": 30})
    now = dt_util.utcnow()
    for seconds, times in ((2, 1), (12, 1), (40, 2)):
        async_fire_time_changed(hass, now + timedelta(seconds=seconds))
        await hass.async_block_till_done()
        assert len(looked) == times, seconds


async def test_valetudo_camera_without_a_map_yet(hass: HomeAssistant, hass_ws_client, setup, robots) -> None:
    picture, robots.camera.image = robots.camera.image, None
    client = await hass_ws_client(hass)
    await client.send_json({"id": 5, "type": f"{DOMAIN}/subscribe", "entity_id": "vacuum.mqtt"})
    assert (await client.receive_json())["success"]
    robots.camera.image = picture
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    assert "geometry" in (await client.receive_json())["event"]


async def test_ecovacs_live(hass: HomeAssistant, hass_ws_client, setup, robots) -> None:
    client = await hass_ws_client(hass)
    event = await _subscribe(client, "vacuum.ecovacs")
    assert _rooms(event["geometry"]) == [(5, "Living room"), (8, "Kitchen")]
    robots.deebot.svg = ecovacs_svg(robot=(-4, -1))
    hass.states.async_set("image.deebot_map", "2026-12-23T10:00:00")
    event = (await client.receive_json())["event"]
    assert "geometry" not in event and event["live"]["room"] == 5


async def test_ecovacs_needs_its_map_image(hass: HomeAssistant, hass_ws_client, setup, robots) -> None:
    er.async_get(hass).async_update_entity("image.deebot_map", disabled_by=er.RegistryEntryDisabler.USER)
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/subscribe", "entity_id": "vacuum.ecovacs"})
    assert (await client.receive_json())["error"]["code"] == "not_found"


@pytest.mark.parametrize("domain", ["narwal", "ecovacs"])
async def test_unload_resets_the_cards(hass: HomeAssistant, hass_ws_client, setup, robots, domain: str) -> None:
    client = await hass_ws_client(hass)
    await _subscribe(client, f"vacuum.{domain}")
    entry = robots.entries[domain]
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    async_dispatcher_send(hass, SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntryChange.UPDATED, entry)
    assert (await client.receive_json())["event"] == {"reset": True}
    await client.send_json({"id": 7, "type": f"{DOMAIN}/maps", "entity_id": f"vacuum.{domain}"})
    assert (await client.receive_json())["error"]["code"] == "not_found"


async def test_diagnostics_have_no_names(hass: HomeAssistant, setup, robots) -> None:
    from custom_components.vacuum_map.diagnostics import async_get_config_entry_diagnostics

    found = {r["platform"]: r for r in (await async_get_config_entry_diagnostics(hass, setup))["others"]}
    assert set(found) == {"narwal", "valetudo", "ecovacs"}
    for platform, robot in found.items():
        assert robot["has_map"] and robot["size"] == [WIDTH, HEIGHT] and len(robot["rooms"]) == 2, platform
        assert robot["live"]["path_points"] >= 3
        packed = next(value for key, value in robot.items() if key.endswith("_gzip_base64"))
        raw = gzip.decompress(base64.b64decode(packed))
        for text in (str(robot).encode(), raw):
            assert b"Living room" not in text and b"Kitchen" not in text and b"Shoes" not in text
