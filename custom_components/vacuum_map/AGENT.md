# Vacuum Map Integration — Agent Context

## Purpose
Home Assistant custom integration that turns the maps of the official Roborock integration into vectors and draws them in its own Lovelace card (`frontend/vacuum-map-card.js`), served by the integration itself. Domain `vacuum_map`, single config entry, nothing to enter.

## Architecture

```
custom_components/vacuum_map/
├── __init__.py      # Card static path and dashboard resource, WebSocket commands, ends the subscriptions when Roborock unloads
├── geometry.py      # Pure Python: raw map → labelled grid (rooms, floor, walls) → simplified polygons; geometry payload
├── dreame.py        # Reads the Dreame Vacuum coordinators (duck typed): pixel_type → Grid (50 mm), names, live payload, DreameCache
├── eufy.py          # Reads the Eufy Clean coordinators (duck typed, private `_map_data`): pixels + room mask → Grid, live payload, EufyCache
├── roomba_plus.py   # Roomba+ room outlines + calibration → Grid, RoombaFollower (path, dock)
├── source.py        # Reads the Roborock V1 coordinators (duck typed, no python-roborock import), GeometryCache, live payload
├── websocket.py     # vacuum_map/maps, vacuum_map/subscribe
├── diagnostics.py   # Rooms and wall rings per map, and the raw maps (gzip, base64) to reproduce a rendering
├── config_flow.py   # One step, aborts without a Roborock entry
├── const.py         # DOMAIN, VERSION (card cache-buster), CARD_URL
└── frontend/vacuum-map-card.js   # Vanilla JS card and editor, no dependency
```

## Data
- Source: `entry.runtime_data.v1` of every loaded `roborock` entry; per coordinator `properties_api.home.home_map_content[map_flag]` (`raw_api_response` = unpacked raw map, `map_data` = parsed objects) and `properties_api.maps.current_map`. Room names from `home._rooms_trait.room_map`, as RoborockCustomMap does. The vacuum entity is matched to its coordinator through the device identifiers.
- Dreame Vacuum: `hass.data["dreame_vacuum"][entry_id].device.status` — `current_map` (live: robot, path), `map_data_list` / `device.get_map(index)` (saved maps, `map_index` 1…). `MapData.pixel_type` is a numpy uint8 array indexed [x, y], y up (1-99 room = segment id, 100+id room wall, 255/251 wall, 249-254 floor), `dimensions` in mm (left, top, grid_size). `combined_pixel_type` / `combined_dimensions` first when set (as Dreame Vacuum's renderer). Pixels copied in the event loop (`tobytes`), grid built in the executor, rebuilt only when the pixels' digest or the dimensions change. Objects shifted like the renderer on lidar robots (grid/2, or `object_shift`); the app's `rotation` sent with the geometry (the card's option wins); obstacles skipped only for `BLOCKED_ROOM`; `DreameCache` cleared when Dreame Vacuum unloads. The coordinator's listeners fire on every property change: an event is sent only when the geometry id or the live part changed.
- Eufy Clean: `hass.data["robovac_mqtt"][entry_id]["coordinators"]`, matched by `device_id`. `_map_data` (private): `raw_pixels` (2 bits a pixel, LSB first), `room_pixels` (`room_id << 2 | type`) with its own size and origin, row 0 at the bottom, cm. Room ids start at 0 on some robots and 0 is the outside of a grid: grid labels are the room id + 1, the payload gives the room id back. The robot and path come from `p2p.state` (cm, local connection) or `_robot_pixel` / `_robot_trail` / `_dock_pixel` (map pixels, MQTT). Positions change without the coordinator's listeners: the subscription also follows the dispatcher signal `robovac_mqtt_<device_id>_map_updated`. When the map and its room mask have different origins, the mask goes where the origins say, or the other way (as Eufy Clean's renderer does) only when walls and floors clearly match better. `RobotTrack` converts the MQTT dock and trail to cm as they come (`EufyCache.follow`, from the setup on), since the map's origin moves when it grows.
- Coordinates sent to the card: map image pixels (1 px = 50 mm), y down. `Grid.to_image` converts the vacuum's mm.
- Geometry is rebuilt only when the image block changes (blake2b digest); the robot, path and zones (`live`) are sent at every coordinator update whose raw map object changed.
- Subscription events: `{map, geometry?, live}`; `{reset: true}` when the integration or Roborock unloads (the card subscribes again).

## Card
- Draws an SVG (floor, rooms, zones, path, walls, obstacles, robot) with HTML labels and the dock on top, positioned in % of the view box. Rotation is applied to the coordinates (`_tp`).
- Between two updates the robot travels the new part of the path (`_anim`), over ~95 % of the last interval between updates.
- Header like the other ha-* cards: 40 px round badge tinted with the vacuum state, status pill on the right.

## Release
Bump manifest.json, const.py `VERSION` and `VACUUM_MAP_CARD_VERSION`, add the CHANGELOG.md section, push to main: the Release workflow publishes `vacuum_map.zip`.
