# ha-vacuum-map

<!-- ha-marketplace:exclude-start -->
[![Marketplace](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![Marketplace Validation](https://github.com/juju35/ha-vacuum-map/actions/workflows/hacs.yml/badge.svg)](https://github.com/juju35/ha-vacuum-map/actions/workflows/hacs.yml)
[![Validate](https://github.com/juju35/ha-vacuum-map/actions/workflows/validate.yml/badge.svg)](https://github.com/juju35/ha-vacuum-map/actions/workflows/validate.yml)
[![Lint](https://github.com/juju35/ha-vacuum-map/actions/workflows/lint.yml/badge.svg)](https://github.com/juju35/ha-vacuum-map/actions/workflows/lint.yml)
[![Release](https://img.shields.io/github/v/release/juju35/ha-vacuum-map)](https://github.com/juju35/ha-vacuum-map/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/juju35/ha-vacuum-map/blob/main/LICENSE)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/julienstep9)
<!-- ha-marketplace:exclude-end -->

<p align="center"><img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/custom_components/vacuum_map/brand/icon.png" alt="Vacuum Map" width="120"></p>

<p align="center">💛 <b>Free and open source.</b> Support my work with a coffee or a <a href="https://github.com/juju35/ha-vacuum-map">star on GitHub ⭐</a><br>
<a href="https://buymeacoffee.com/julienstep9"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="36"></a></p>

<p align="center">
  <a href="https://www.roborock.com/"><img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/roborock.png" alt="Roborock" width="64"></a>&nbsp;&nbsp;
  <a href="https://www.irobot.com/"><img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/irobot.png" alt="iRobot" width="64"></a>&nbsp;&nbsp;
  <a href="https://www.dreametech.com/"><img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/dreame.png" alt="Dreame" width="64"></a>&nbsp;&nbsp;
  <a href="https://www.eufy.com/"><img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/eufy.png" alt="Eufy" width="64"></a>&nbsp;&nbsp;
  <a href="https://www.narwal.com/"><img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/narwal.png" alt="Narwal" width="64"></a>&nbsp;&nbsp;
  <a href="https://www.ecovacs.com/"><img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/ecovacs.png" alt="Ecovacs" width="64"></a>&nbsp;&nbsp;
  <a href="https://valetudo.cloud"><img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/valetudo.svg" alt="Valetudo" width="64"></a>
</p>

Home Assistant integration and Lovelace card that draw a **clean, live map of your Roborock, iRobot (Roomba+), Dreame, Eufy, Narwal, Ecovacs or Valetudo vacuum**: rooms with their name and an icon, walls and doors, the dock, no-go zones, and the robot travelling its path in real time — instead of the pixelated map image. With Roomba+: rooms, walls, the dock where the robot last docked and its path; no doors, zones or obstacles.

[![Open your Home Assistant instance and open a repository inside the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=juju35&repository=ha-vacuum-map&category=integration)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/map-dark.png">
  <img alt="Vacuum Map card" src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/map.png" width="480">
</picture>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/map-3d-dark.png">
  <img alt="Vacuum Map card, 3D view" src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/map-3d.png" width="480">
</picture>

### Animated header

| State | Light | Dark |
|---|---|---|
| Cleaning | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-cleaning.gif" alt="cleaning animation" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-cleaning-dark.gif" alt="cleaning animation dark" width="400"> |
| Returning to dock | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-returning.gif" alt="returning animation" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-returning-dark.gif" alt="returning animation dark" width="400"> |
| Error | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-error.gif" alt="error animation" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-error-dark.gif" alt="error animation dark" width="400"> |
| Roomba Combo j9+ cleaning (`model`) | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-roomba-cleaning.gif" alt="Roomba Combo j9+ cleaning animation" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-roomba-cleaning-dark.gif" alt="Roomba Combo j9+ cleaning animation dark" width="400"> |
| Roomba Combo j9+ returning to its Clean Base (`model`) | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-roomba-returning.gif" alt="Roomba Combo j9+ returning animation" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-roomba-returning-dark.gif" alt="Roomba Combo j9+ returning animation dark" width="400"> |
| Braava jet m6 cleaning (`model`) | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-braava-cleaning.gif" alt="Braava jet m6 cleaning animation" width="400"> | <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-braava-cleaning-dark.gif" alt="Braava jet m6 cleaning animation dark" width="400"> |

The header follows the model of the vacuum, or the one chosen with the `model` option (a few Roborock models, an iRobot, a Eufy and a Narwal one, docked and cleaning):

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-models-dark.png">
  <img alt="Header with a few Roborock, iRobot, Eufy and Narwal models" src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/screenshots/header-models.png" width="480">
</picture>

## Supported integrations

| Integration | Vacuums |
|---|---|
| <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/roborock.png" alt="" width="16"> [Roborock](https://www.home-assistant.io/integrations/roborock/) (official) | Roborock vacuums with a map in the Roborock app (S, Q, Qrevo, Saros series…) |
| <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/irobot.png" alt="" width="16"> [Roomba+](https://github.com/johnnyh1975/ha_roomba_plus) (custom, 4.2.20 or newer) | iRobot Roomba and Braava robots with a room map in Roomba+ (j7, j9, i7, s9, Combo…) |
| <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/dreame.png" alt="" width="16"> [Dreame Vacuum](https://github.com/Tasshack/dreame-vacuum) (custom) | Dreame robots with a map in Dreame Vacuum (L10s, X40, X50, L20…), and the Xiaomi / Mijia robots it supports |
| <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/eufy.png" alt="" width="16"> [Eufy Clean](https://github.com/jeppesens/eufy-clean) (custom, `robovac_mqtt`, 1.13.1 or newer) | Eufy robots with a map in Eufy Clean (Omni S1 Pro, X10 Pro Omni, X8, L60, E and C series…) — new, tested on simulated maps only |
| <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/narwal.png" alt="" width="16"> [Narwal](https://github.com/sjmotew/NarwalIntegration) (custom, `narwal`) | Narwal robots with a map in Narwal (Flow, Flow 2, Freo Z10 Ultra, Freo Z10 Pro / Turbo, Freo X10 Pro, Freo 20, JX…) — new, tested on simulated maps only |
| <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/ecovacs.png" alt="" width="16"> [Ecovacs](https://www.home-assistant.io/integrations/ecovacs/) (official) | Ecovacs DEEBOT robots with a map image in Ecovacs — new, tested on recorded maps, not on a robot |
| <img src="https://raw.githubusercontent.com/juju35/ha-vacuum-map/main/images/valetudo.svg" alt="" width="16"> [Valetudo](https://valetudo.cloud) over [MQTT](https://www.home-assistant.io/integrations/mqtt/) (official) | Robots that run Valetudo (Roborock, Dreame, Viomi…), with its Home Assistant autodiscovery on — new, tested on simulated maps only |

With Roomba+, the rooms come from the outlines of its room map (`image.<robot>_rooms_map`, its `rooms` and `calibration_points` attributes), with the names and icons set in Roomba+, and the robot from its device tracker (`map_x_mm` / `map_y_mm`): the card draws them the same way, walls and 3D view included. Each room is numbered by its Roomba+ region id (the `region_id` of each room in the `rooms` attribute, for the `rooms` option) when every room has a distinct one, otherwise by its order: its number stays the same when it is renamed. Vacuum Map follows every Roomba+ robot from its own setup, card open or not: the path is the positions the robot went through since its mission started (kept across restarts, the last 5,000 points, until the next pass records its first position), the dock where it last stood docked. A position Roomba+ had to ask the robot for (`position_source: request`, a Roomba j7+ for instance) is drawn with Roomba+ 4.8.0 or newer, which says its `frame`: it is drawn when that is the frame of the room map (`cloud_map` while Roomba+ has not aligned its room map with the robot's frame yet, `alignment_pending: true`, then `pose`); in any other case (no `frame`, or another frame) the robot, its path and its dock are not shown rather than drawn in the wrong place; the current room is then the one Roomba+ names in the tracker's `room` attribute, which also wins over the room under the robot during a mission. Rooms given without calibration points use the last calibration seen. A room map more than 50 m across is not drawn (logged once). Roomba+ shows one map, so the `map` option does not apply; it gives no no-go zones, virtual walls or obstacles. Nothing more is read from the robot or the cloud.

With Dreame Vacuum, the map is the one that integration already decoded (read from its coordinator, no entity to enable): its pixel grid of rooms, walls and floor is traced like a Roborock map, with the room names of the Dreame app (or of the room type) and the icon of the room type. Each room is numbered by its segment id, the id of Dreame Vacuum's room cleaning. The live map gives the robot (on its dock when docked), its vacuum and mop paths, the dock, no-go and no-mop zones, virtual walls and obstacles; while the robot is relocating, it and its path are not shown. Saved maps (multi-floor) are numbered as in Dreame Vacuum (1, 2…) for the `map` option, a saved map the robot is not on showing no robot. The map is updated whenever Dreame Vacuum gets a new one from the cloud (while cleaning). The map turns as set in the Dreame app, unless `rotation` is set. Nothing more is read from the robot or the cloud.

With Eufy Clean, the map is the one that integration already decoded (read from its coordinator, no entity to enable), whether it comes from Eufy's MQTT or from the local connection of the S1 Pro: rooms with the names of the Eufy app, walls and floor, the dock, the robot (on its dock when docked) and its path, no-go and no-mop zones and virtual walls. Each room is numbered by its Eufy room id, from 0 on some robots (S1 Pro): there, a room without a name is called one more than its id, « Room 1 » for room 0. Its limits are those of what Eufy Clean receives:

- the map comes once the robot has cleaned, or once the map was edited in the Eufy app; without it, the card has nothing to draw; until the app has divided it into rooms, the whole floor is drawn as one;
- a robot followed through Tuya's cloud has no map, nor has an older RoboVac without mapping;
- over MQTT, the obstacles and the direction of the robot are not known, and the dock is the place where the robot last docked; Eufy Clean records both the dock and the path in pixels of its map, which Vacuum Map converts as they come, card open or not: what was recorded before Vacuum Map started may be off if the map grew since;
- only the active map is available: the `map` option does not apply, and the card follows the map the robot is on.

Eufy Clean has no public access to its decoded map: should a later version of it store it otherwise, the card shows no map until Vacuum Map is updated. Nothing more is read from the robot or the cloud.

With Narwal, the map is the one that integration holds: rooms (names of the Narwal app, or of the room type), walls and floor, the dock, the robot (on its dock when docked) and the path of the current clean, about every 1.5 seconds; the furniture placed in the app is shown with `show_obstacles`. Each room is numbered by its Narwal room id. The map turns as set in Narwal's options, unless `rotation` is set. Narwal marks the borders of rooms: the doorways are opened from the doors listed in its map. Narwal gives no no-go zones nor virtual walls, and no live position for the Freo Z Ultra.

With Ecovacs, the map comes from the picture of the robot's map image (`image.<robot>_map`), which has to stay enabled: rooms with the names of the Ecovacs app, walls, the dock, the robot and its path, virtual walls, no-go and no-mop zones. Each room is numbered by its Ecovacs room id. The map turns as in the Ecovacs app, unless `rotation` is set. The direction of the robot and obstacles are not given.

With Valetudo, the map is the one Valetudo sends to its camera (`camera.<robot>_map_data`), which has to stay enabled: segments with their names, walls and floor, the dock, the robot and its path, no-go and no-mop areas, virtual walls and obstacles. Each room is numbered by its segment id. As that camera does not say when its picture changes, it is read every `live_interval` seconds (the option of Vacuum Map, 1 by default) while a card is open; nothing is asked of the robot.

These three have one map, the active one: the `map` option does not apply.

## Features

- **Vector map**: the outline of each room, the floor and the walls are traced from the map and simplified, so the edges are clean at any size
- **Room names and icons**: the names of the Roborock app (or of the app of the other robots, or of Roomba+ and Dreame Vacuum, with their icons), with an icon guessed from the name (bedroom, kitchen, bathroom…, in many languages); name, icon and color can be changed per room
- **Live robot**: between two map updates (Roborock, about every 30 s while cleaning; with Roomba+ at each update of its tracker), the robot travels the new part of its path instead of jumping, and the path grows behind it
- The room being cleaned stands out, the others are dimmed
- Dock, no-go and no-mop zones, virtual walls and, optionally, obstacles (depending on what the integration gives, see [Supported integrations](#supported-integrations); Roomba+ gives the dock only, as the place the robot last docked)
- Names too wide for a small room show the icon alone (the name stays as a tooltip)
- **3D view**: walls raised from the map, floors in their colors, the robot moving on its path; drag to turn around, right-drag, shift-drag or two fingers to move the map, pinch or wheel to zoom, double-click to come back to the default view (three.js, loaded only for the 3D view)
- **Saved 3D view**: the save button (bottom right of the 3D view) keeps the current rotation, tilt, zoom and position on this device, restored at every load — handy for a wall tablet; the reset button forgets it. `camera_3d` sets a default view for every device
- **Illustrated header**: the map of a home on the wall, where the robot goes round while it cleans, and the vacuum drawn before it (the same pictures as ha-vacuum-card: robot with or without its dock or Clean Base, by model — Roborock, Dreame, Eufy, Narwal, Ecovacs, and iRobot Roomba / Braava with Roomba+ —, or the model chosen with `model`), animated by its state — out cleaning, sliding back to its dock, docked, error; the icon color follows the state; day and night following the Home Assistant theme
- **Full screen** button: the map at its largest, in 2D or 3D
- Rotation by 90° steps, visual editor
- **Little traffic**: the map is the one the official Roborock integration already fetches (with Roomba+, the outlines of its room map and the robot's position from its tracker); only while a card is open on a vacuum cleaning on the local network is its map content read every second (configurable), never through the cloud
- **Card bundled with the integration**, added automatically to the dashboard resources
- Light and dark themes
- English, French, German, Spanish, Italian, Dutch, European Portuguese, Polish, Romanian, Danish, Swedish, Bulgarian, Russian, Ukrainian, Hungarian, Slovak, Czech, Slovenian, Latvian, Greek and Serbian (Cyrillic and Latin), auto-detected

## Prerequisites

- Home Assistant 2025.12.1 or newer
- The official **Roborock** integration set up, with the map of your vacuum available, or the **Roomba+** custom integration (4.2.20 or newer) with the room map of your robot, or the **Dreame Vacuum**, **Eufy Clean** (1.13.1 or newer) or **Narwal** custom integration with the map of your robot, or the official **Ecovacs** integration with its map image enabled, or a robot running **Valetudo** added through **MQTT**

## Installation

<!-- ha-marketplace:exclude-start -->
### Via the Marketplace (recommended)

[![Add to the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=juju35&repository=ha-vacuum-map&category=integration)

Or manually:

1. Open **Settings → Marketplace → Add from link** (top right; this needs a GitHub account connected)
2. Add `https://github.com/juju35/ha-vacuum-map` — Type: **Integration**
3. Open **Vacuum Map** and click **Install**
4. Restart Home Assistant

### Manual

1. Download `vacuum_map.zip` from the [latest release](https://github.com/juju35/ha-vacuum-map/releases/latest)
2. Unzip it into `/config/custom_components/vacuum_map/`
3. Restart Home Assistant
<!-- ha-marketplace:exclude-end -->

### Removal

Remove the cards from your dashboards, delete the entry in **Settings → Devices & services → Vacuum Map** (this also removes the card resource), then uninstall the integration in **Settings → Marketplace** and restart.

## Configuration

[![Add the integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=vacuum_map)

**Settings → Devices & services → Add integration → Vacuum Map**. There is nothing to enter: the integration follows every vacuum of the [supported integrations](#supported-integrations).

### Card

```yaml
type: custom:vacuum-map-card
entity: vacuum.saros_20
```

| Option | Default | Description |
|---|---|---|
| `entity` | — | The vacuum, of one of the [supported integrations](#supported-integrations) (required) |
| `title` | vacuum name | Card title |
| `map` | selected map | Map number, for a Roborock or Dreame vacuum with several floors (the others show one map) |
| `rotation` | `0` (Dreame, Narwal, Ecovacs: the app's) | `0`, `90`, `180` or `270` degrees (clockwise) |
| `show_labels` | `true` | Room names and icons |
| `show_path` | `true` | Path of the current or last cleaning |
| `show_zones` | `true` | No-go and no-mop zones, virtual walls (all but Roomba+ and Narwal) |
| `show_obstacles` | `false` | Obstacles seen by the vacuum (Roborock, Dreame, Valetudo, Eufy on its local connection), furniture (Narwal) |
| `view` | `2d` | `2d` or `3d`: the view shown when the card opens |
| `show_view_toggle` | `true` | **2D / 3D** button on the map |
| `show_camera_buttons` | `true` | **Save view** / **Reset view** buttons on the 3D view: the view saved is kept in this browser, per vacuum and map, and wins over `camera_3d` |
| `camera_3d` | start view | Default 3D view for every device (YAML only): `rotation` (degrees from the start view), `tilt` (degrees from straight above, 7–77), `zoom` (0.5–4), `pan_x` / `pan_y` (point looked at moved by a fraction of the map width, ±0.6) |
| `show_fullscreen` | `true` | Full screen button (top left of the map with the illustrated header, in the header otherwise) |
| `illustration` | `true` | Animated illustrated header: the vacuum (with its dock when it has one) before the map of a home, its state shown by the icon color and the picture; `false` keeps the classic header |
| `animations` | `true` | The animations and the transitions: `false` stops everything that moves in this card, as the reduced motion setting of the system does for all of them |
| `illustration_theme` | auto | `day` or `night`; `auto` (default) follows the Home Assistant theme: night with a dark theme, day with a light theme |
| `model` | `auto` | Robot drawn in the header: `auto` (from the model of the vacuum's device) or a Roborock or Dreame model id, a Eufy product code, a Narwal or Ecovacs model name or an iRobot SKU to draw that model, e.g. `roborock.vacuum.a75` (Qrevo), `roborock.vacuum.a143` (Saros 10R), `dreame.vacuum.r2228o` (L10s Ultra), `t2080a` (Eufy Omni S1 Pro), `flow 2` (Narwal Flow 2), `deebot x1 omni`, `c975020` (Roomba Combo j9+) — the visual editor lists the Roborock, iRobot, Dreame, Eufy, Narwal and Ecovacs models by name; any iRobot SKU works in YAML, other values are ignored |
| `max_height` | `70vh` | Maximum height of the map (CSS length) |
| `rooms` | — | Per room, by number (Roborock or Dreame segment id, Roomba+ region id, Eufy, Narwal or Ecovacs room id, Valetudo segment id) or by name: `name`, `icon` (replaces the Roomba+ or Dreame icon), `color`, `hidden` (hides the label); a room renamed here gets an icon guessed from its new name unless `icon` is set |
| `embedded` | `false` | The map alone, without card background nor header, for a card that shows it inside its own |

```yaml
type: custom:vacuum-map-card
entity: vacuum.saros_20
rotation: 90
camera_3d:
  rotation: -30
  tilt: 40
  zoom: 1.3
  pan_x: 0.1
rooms:
  16:
    icon: mdi:bed-king
    color: "#e8c46a"
  Toilets:
    hidden: true
```

### In ha-vacuum-card

[ha-vacuum-card](https://github.com/juju35/ha-vacuum-card) draws this map in its map section instead of the map picture (Roborock robots, and Roomba+ and Dreame Vacuum robots with ha-vacuum-card 2.24.0 or later, Eufy Clean, Narwal and Ecovacs robots with 2.28.1 or later; for a Valetudo robot, ha-vacuum-card shows another map card), as soon as Vacuum Map is installed: nothing to configure. Vacuum Map tells it which integrations it draws (the `platforms` of its element), so an older Vacuum Map leaves a Roomba+, Dreame or Eufy robot's picture in place.

## How it works

The official Roborock integration downloads the map of each vacuum and refreshes it about every 30 seconds while it cleans. Vacuum Map reads that map in Home Assistant and, while a card is open on a vacuum cleaning on the local network, reads the whole map once when a cleaning starts, then the map content alone (robot, path, zones) every second — one local request at a time, never through the cloud — so that the robot moves almost live. The interval is an option of the integration (Settings → Devices & services → Vacuum Map → Configure, 1 to 30 s). It then turns its pixels into vectors. It first cleans them up: furniture and specks inside a room become part of it, walls are a band around the rooms (even in front of a window the vacuum saw through), and what lies beyond the rooms is left out. Each room and the walls then become simplified polygons. The card subscribes to a vacuum through the WebSocket command `vacuum_map/subscribe`: it receives the rooms once, then only the moving part (robot, path, zones) at each update.

With Roomba+, there is no map image to read: Roomba+ already gives the outline of each room in millimetres and three calibration points on its room map. Vacuum Map draws those outlines on a grid of the same scale (50 mm a pixel), in the orientation of Roomba+'s picture, and traces them the same way (walls as a band around the rooms), so the card cannot tell the two apart. The robot comes from the device tracker's `map_x_mm` / `map_y_mm`, sent to the card at each change once Roomba+ has aligned its map; the path is kept by the integration from the positions the robot goes through while it cleans.

With Dreame Vacuum, the map is a grid of pixels like a Roborock one, decoded by Dreame Vacuum: each pixel is a room (its segment id), a wall or floor. Vacuum Map takes it as it is (a map of another grid size is resampled to 50 mm a pixel), so it goes through the same cleaning and tracing; the robot, its path and the zones come from the same map, in millimetres. The rooms are traced again only when the map's pixels change.

With Eufy Clean, the map is also a grid of pixels (walls and floor), with a second one that says which room each belongs to; the S1 Pro sends the second one alone. Vacuum Map merges them — the rooms stay those last saved in the Eufy app while the robot extends its map — then cleans and traces the result the same way.

Narwal and Valetudo maps are grids of pixels too, of 60 mm for Narwal. Ecovacs robots send either pixels, whose rooms come from their outlines, or the outlines of the rooms alone.

To report a rendering issue, attach the diagnostics of the integration (**Settings → Devices & services → Vacuum Map → ⋮ → Download diagnostics**): they hold the raw Roborock map, which reproduces the rendering exactly, for each Roomba+ robot the room outlines and calibration points of its room map, and for each other robot what its map is drawn from (no room names). All are a floor plan of your home: share them only if you are fine with that.

## Development

```bash
npm install --no-save --no-package-lock acorn@8.19.0
node scripts/build-frontend.mjs                      # assembles the card from src/ into frontend/ (screenshots, local install)
pip install -r requirements_test.txt && pytest       # integration tests
node --test test/*.test.mjs                          # card tests
python scripts/screenshots.py                        # screenshots/ (stills and header GIFs, needs ffmpeg) from a made-up apartment (scripts/demo_map.py)
```

The card is plain JavaScript written as ES modules in `src/vacuum-map-card/` (entry `index.js`, translations one file per language in `i18n/`); `scripts/build-frontend.mjs` assembles them into the single classic script served by the integration, `frontend/vacuum-map-card.js`, which is not committed (the release zip carries it). The 3D view uses a subset of three.js, `frontend/vendor/three.min.js`, rebuilt with `npm install --no-save three esbuild && node scripts/build-three.mjs`.

### Releasing

1. Bump the version in `custom_components/vacuum_map/manifest.json`, `VERSION` in `const.py` and `VACUUM_MAP_CARD_VERSION` in `src/vacuum-map-card/header.js`
2. Add a `## <version>` section at the top of [CHANGELOG.md](https://github.com/juju35/ha-vacuum-map/blob/main/CHANGELOG.md)
3. Merge to `main`, then run the **Release** workflow by hand (`gh workflow run release.yml`): it creates the tag and the GitHub release with `vacuum_map.zip` and the changelog section as notes

## Translations

The integration and the card auto-detect the language from your Home Assistant settings. Currently supported:

| Language | Code |
|---|---|
| English | `en` |
| Français | `fr` |
| Deutsch | `de` |
| Español | `es` |
| Italiano | `it` |
| Nederlands | `nl` |
| Português (Portugal); pt-BR uses the European Portuguese texts | `pt`, `pt-BR` |
| Polski | `pl` |
| Română | `ro` |
| Dansk | `da` |
| Svenska | `sv` |
| Български | `bg` |
| Русский | `ru` |
| Українська | `uk` |
| Magyar | `hu` |
| Slovenčina | `sk` |
| Čeština | `cs` |
| Slovenščina | `sl` |
| Latviešu | `lv` |
| Ελληνικά | `el` |
| Српски | `sr` |
| Srpski (latinica) | `sr-Latn` |

Contributions for additional languages are welcome!

## License

[MIT](https://github.com/juju35/ha-vacuum-map/blob/main/LICENSE)

## Support

If you find this project useful, you can support its development:

<a href="https://buymeacoffee.com/julienstep9"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" height="50"></a>
