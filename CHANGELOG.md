# Changelog

## 1.15.0 - 2027-01-01

### Features
- **`animations: false`**: stops everything that moves in one card, its animations and its transitions, and keeps its states and its buttons. In YAML and in the visual editor, for the card. Nothing changes without it, and the reduced motion setting of the system still stops them everywhere.

### Performance
- The JavaScript files of the release are minified: they are about a quarter smaller, so dashboards download and read them faster. Nothing else changes.

## 1.14.3 - 2026-12-29

### Performance
- The card and its 3D view open faster the first time after an update, away from home above all: Home Assistant now sends the files of the integration compressed, 200 KB instead of 750 KB

## 1.14.2 - 2026-12-27

### Fixes
- With the classic header (`illustration: false`), a page scrolled to its end no longer moves up when the card places its status pill again.
- The header is updated in place: when the vacuum enters another room, the picture's animations go on instead of starting over.

## 1.14.1 - 2026-12-24

### Fixes
- The map is only sent to the users who may read the vacuum. Nothing changes for the usual users and administrators.

## 1.14.0 - 2026-12-23

### Features
- Narwal: the maps of the Narwal custom integration (sjmotew/NarwalIntegration) are drawn — rooms, walls, the dock, the robot and its path, the furniture of the app with `show_obstacles`.
- Ecovacs: the maps of the official Ecovacs integration are drawn — rooms, walls, the dock, the robot and its path, virtual walls, no-go and no-mop zones. The map image of the robot has to be enabled.
- Valetudo: the maps of the robots that run Valetudo, over MQTT, are drawn — rooms, walls, the dock, the robot and its path, no-go and no-mop areas, virtual walls and obstacles. Its « Map data » camera has to be enabled.
- Narwal models drawn in the header with their station, Narwal and Ecovacs models in the `model` option.
- Diagnostics: what the map of each of these robots is drawn from, without its room names. None was tested on a real robot: attach them to an issue if yours is not drawn right.

## 1.13.0 - 2026-12-23

### Features
- Eufy: the maps of the Eufy Clean custom integration (jeppesens/eufy-clean) are drawn like the others — rooms with the names of the Eufy app, walls and doors, the dock, no-go and no-mop zones, virtual walls, the robot and its path; obstacles and the robot's direction with the local connection (S1 Pro). Tested on simulated maps: attach the diagnostics to an issue if yours is not drawn right.
- Eufy: 46 models drawn in the header with their station, from the model of the device or the `model` option.
- Diagnostics: the pixels and dimensions of the map of each Eufy robot.

## 1.12.0 - 2026-12-22

### Features
- The illustrated header is redrawn, day and night: the map of a home on the wall, room by room, with the robot seen from above going round while it cleans, waiting on its dock or standing where it stopped.
- The vacuum keeps its own picture before the map — its model, its dock, its animations and the error badge.
- The picture fades in right of the text, whatever the length of the title and the width of the card.

## 1.11.0 - 2026-12-22

### Features
- Add detail to the vacuum scene in the illustrated header.

## 1.10.3 - 2026-12-19

### Fixes
- Roborock: the device info of the Roborock coordinators is read as a dataclass on Home Assistant 2026.12 or newer (still as a dict before), which removes the `DeviceInfo.get('identifiers')` deprecation warning that would stop working in Home Assistant 2027.12 (#40).

## 1.10.2 - 2026-12-16

### Fixes
- Roomba+ 4.8.0 or newer: the robot, its path and its dock are shown when Roomba+ gives a requested position (`position_source: request`), as a Roomba j7+ does: it does not report its own pose, so Roomba+ asks for it. The position is drawn when its `frame` (`pose` or `cloud_map`) is the one of the rooms map, as Roomba+ documents it (the rooms map says it in `frame`, else it is `cloud_map` while `alignment_pending` is `true`); one without a frame is still not shown.
- Roomba+: the last path stays on the map when the cleaning ends or is stopped, until the next pass records its first position (it used to be erased as soon as the mission changed). The path and the dock are kept across restarts of Home Assistant.
- Card: back on a page left for a while, or when the robot goes back to its dock during a cleaning, the path is drawn as it is instead of being replayed at speed from its start.

## 1.10.1 - 2026-12-14

### Fixes
- Dreame: obstacles lying in a room are shown — Dreame Vacuum gives every obstacle the segment id of its room, so only blocked rooms are now left out.
- Dreame: the floor plan merged by Dreame Vacuum from a cleaning frame and its saved map (`combined_pixel_type`) is drawn first, as its renderer does — a live map whose frame had no pixels of its own (or only part of the plan) is no longer missing.
- Dreame: the map turns as set in the Dreame app when the card's `rotation` option is not set (the option still wins); the visual editor no longer writes `rotation: 0` back when it is unset.
- Dreame: a docked robot whose map frame has no position (or 32767) is drawn on its dock, as Dreame Vacuum does; the dock shown is the one that goes with the pixels drawn (not the optimized map's).
- Dreame: the robot, path, dock and zones get the offset Dreame Vacuum's renderer gives them on lidar robots (half a pixel, or a whole one on the axes the rotation shifts with `object_shift`), so they line up with the rooms.
- Dreame: a new map frame with the same pixels is recognized by its digest and the grid is not rebuilt; the geometry payload is built only when it changed.
- Dreame: the maps kept in memory are forgotten when Dreame Vacuum unloads or reloads.

## 1.10.0 - 2026-12-14

### Features
- **Dreame support** ([#35](https://github.com/juju35/ha-vacuum-map/issues/35)): Dreame robots of the [Dreame Vacuum](https://github.com/Tasshack/dreame-vacuum) custom integration. Vacuum Map reads the map that integration already decoded (its coordinator, no extra cloud or device traffic): its pixel grid of rooms (segment ids), walls and floor goes through the same cleaning and tracing as a Roborock map (a map of another grid size is resampled to 50 mm a pixel), so the card shows the same rooms, walls, labels and 3D view. Room names come from the Dreame app (or the room type), with the icon of the room type when it has one; rooms are numbered by segment id, the ids of Dreame Vacuum's room cleaning. The live map gives the robot, its vacuum and mop paths, the dock, no-go and no-mop zones, virtual walls and obstacles; the robot and its path are not shown while it is relocating. Saved maps (multi-floor) are listed and can be picked with the `map` option (no robot on a map it is not on). The geometry is rebuilt only when the map's pixels change, and nothing is sent when another property of the robot changed. The integration can be set up with Dreame Vacuum alone; its diagnostics include each Dreame map's pixels and dimensions (no room name).
- The card lists `dreame_vacuum` in its `platforms`, so that ha-vacuum-card shows this map for Dreame robots; the `model` option and the visual editor offer the Dreame models by name, as in ha-vacuum-card (X50 Ultra / X50 Ultra Complete model ids added).

## 1.9.0 - 2026-12-13

### Features
- New icon, in the shared style of the ha-* integrations: a rounded tile in the colour of its family, a white pictogram that says what it does and a round badge for the detail (mdi:floor-plan + mdi:robot-vacuum).

## 1.8.1 - 2026-12-12

### Fixes
- Card: the tools floating over the map (2D / 3D switch, full screen, saved camera views) follow the charter of the ha-* cards — the card's face with the thin outline of the buttons, and the view picked with an accent outline instead of a tinted fill.

## 1.8.0 - 2026-12-02

### Features
- **Roomba+ support** ([#29](https://github.com/juju35/ha-vacuum-map/issues/29)): iRobot Roomba and Braava robots of the [Roomba+](https://github.com/johnnyh1975/ha_roomba_plus) custom integration (4.2.20 or newer). The rooms are drawn from the outlines of its room map (`rooms` and `calibration_points` of `image.<robot>_rooms_map`) on the same 50 mm grid as a Roborock map, so the card shows the same rooms, walls, labels and 3D view, with the names and icons set in Roomba+. Each room is numbered by its Roomba+ region id, so renaming or reordering rooms keeps their `rooms` settings. The robot comes from its device tracker (`map_x_mm` / `map_y_mm`) and the room it is in from the tracker's `room` attribute, else from the outlines. While Roomba+'s alignment is pending (`alignment_pending: true`) or the position is one it asked the robot for (`position_source: request`), the robot, its path and its dock are not shown rather than misplaced (a Roomba J9+ in [#29](https://github.com/juju35/ha-vacuum-map/issues/29)). Every Roomba+ robot is followed from the setup of the integration, card open or not: its path is the positions it went through since its mission started (Roomba+'s mission start time, or cleaning again from the dock; the last 5,000), its dock where it last stood docked; a robot removed or renamed is forgotten, and its cards follow its new entities (its room map renamed included); the geometry is computed once even for cards opening together. Rooms given without calibration points use the last calibration seen, so the map keeps its orientation; a room map too large to draw is logged once. The card element lists the integrations it draws a map of (`platforms`), for ha-vacuum-card 2.24.0. The geometry is computed once for every card, within limits against broken attributes (50 m across, 100 rooms, 5,000 points). The integration can now be set up with Roomba+ alone; its diagnostics include each Roomba+ robot's outlines and calibration.
- Illustrated header: Roomba+ robots get the iRobot pictures of ha-vacuum-card (Roomba round, D-shaped s series, j series camera, Clean Base for the « + » models, Combo, Braava jet drawn at its own size — the 240 smaller still), and the `model` option and the visual editor offer the iRobot models by name, as in ha-vacuum-card (`c975020` → Roomba Combo j9+); in YAML, `model` takes any iRobot SKU.

### Fixes
- Wet-dry vacuums (Roborock F25 Ultra, Dyad) are no longer offered by the `model` option nor drawn in the header: they are not robots and have no map.

## 1.7.0 - 2026-11-28

### Features
- 3D view: the camera can be saved and restored (#24). A **Save view** button (bottom right of the 3D view) keeps the current rotation, tilt, zoom and position in this browser, per vacuum and map, and the card opens on it at every load; **Reset view** forgets it. The new `camera_3d` option sets a default view for every device (`rotation`, `tilt`, `zoom`, `pan_x`, `pan_y`); `show_camera_buttons: false` hides the buttons.
- 3D view: the map can be moved — right-drag, shift-drag or two fingers — besides turning around it and zooming; a double-click comes back to the default view.

## 1.6.3 - 2026-11-24

### Maintenance
- The card source is split into ES modules: `src/vacuum-map-card/` (entry `index.js`), cut at its sections (helpers, robot pictures, models, header, three.js loader, 3D scene, styles, card, editor), with the translations in one file per language (`i18n/<lang>.js`). `scripts/build-frontend.mjs` assembles them, in their original order, into the same `frontend/vacuum-map-card.js` as before, which is no longer committed; the release zip is unchanged (the vendored `three.min.js` stays as it is) and the tests run on the assembled card.

## 1.6.2 - 2026-11-20

### Fixes
- The room colours of `rooms` and the `max_height` option are escaped where the card writes them into its markup: a value with a quote no longer breaks the map or its labels.

### Performance
- The header and the active room are only worked out again when the vacuum's state, the theme, the registries or the language change, not on every state change of the instance.

### Maintenance
- Screenshots workflow: the screenshots are rendered in CI (Debian 12 container) and committed on the pull request by the screenshots GitHub App; the script fixes and pauses the clock and steps every animation, so two runs give the same bytes.
- README: the Roborock logo under the repository's own.

## 1.6.1 - 2026-11-18

### Fixes
- Illustrated header: `auto` now follows the Home Assistant theme alone — a light theme keeps the day picture after sunset, a dark theme still shows the night one.

## 1.6.0 - 2026-11-17

### Features
- Animated illustrated header, 90 px: the title with the state as a status pill (dot and label in the state's colour on a frosted tint; placed by measurement in both headers and every language: on the title row right after the title only when the whole title and its whole label fit there, otherwise on its own line under the one-line room, its dot only when the banner has no room left above its strip, the label does not fit even alone, or on a card of 200 px or less) and the room being cleaned on the wall of a living room, the vacuum drawn at the right on a parquet strip, with the same pictures and model selection as ha-vacuum-card (robot with or without its LiDAR turret, with its dock or Clean Base when it has one). The picture follows the state: out on the floor while cleaning, sliding back to its dock when returning, at rest in its dock, a red alert on an error. The round icon takes the state's color (cleaning, docked, paused, error, idle).
- Day and night: night when `sun.sun` is below the horizon or with the dark theme (even while the sun is up), forced with `illustration_theme: day | night`; `illustration: false` keeps the classic header. Animations stop with reduced motion.
- The full screen button sits at the top left of the map, white by day and dark at night.
- `model` option: the Roborock model drawn in the header (`auto` from the vacuum's device, or a model id such as `roborock.vacuum.a75` for the Qrevo), listed by name in the visual editor.
- The robot out cleaning is drawn about the size of the robot in its dock, no longer dominating the banner.
- New options in the visual editor, translated in every language.

## 1.5.0 - 2026-11-13

### Improvements
- The robot and its path every second while it cleans on the local network (was 5 s): only the map content is read (robot, path, zones), one local request at a time — a reading that takes longer delays the next one, never stacks. The interval is an option of the integration (**Configure**, 1 to 30 s).
- When a cleaning starts, the whole map is read once (maps, map content, rooms), so that the cleaning starts from an up to date floor plan; the rooms and walls are not read again during the cleaning.
- The first move of the robot after the card opens no longer crawls (it was spread over 30 s until two updates had been seen).

## 1.4.1 - 2026-11-13

### Fixes
- Room names no longer cover each other: the small rooms keep their label in their center, a larger room moves its label to the nearest free spot inside it.
- No focus ring on the full screen button after closing the full screen with a tap: the focus only goes back to it for the keyboard.

## 1.4.0 - 2026-11-13

### Improvements
- Robot position every 5 s instead of 30 s while it cleans: as long as a card follows a vacuum reachable on the local network, Vacuum Map reads its map content more often (one local request, no cloud). The Roborock integration's own 30 s reading goes on as before; a vacuum only reachable through the cloud is not asked more often. The robot on the map is now about 5 s behind the real one instead of 30 s.
- The robot turns smoothly towards where it goes instead of snapping round.

## 1.3.0 - 2026-11-13

### Improvements
- Strips the vacuum saw through a window and labelled as a room (a balcony beyond the living room, a terrace beyond the kitchen) are cut: a part of a room narrower than about 65 cm that touches no other room goes, and the wall follows the cut. Corridors and passages, next to other rooms, stay.

### Fixes
- 3D view: a shape three.js cannot build is left out (and logged in the browser console) instead of leaving the whole map empty but for the path and the robot.

## 1.2.0 - 2026-11-13

### Improvements
- A clean floor plan, as in the Roborock app. The map is cleaned before it is traced:
  - no more spots on the floors: what is enclosed by a single room (furniture, specks, the outlines of furniture, up to 10 m²) belongs to that room, and so do narrow gaps (up to 25 cm) and furniture against a wall (the same room on three sides within 2 m);
  - walls are a band around the rooms, drawn even where the vacuum saw through a window, and smoothed like the rooms; doors between two rooms stay open;
  - what the vacuum saw beyond the rooms (balcony through a window, unsegmented floor, blocked areas) is no longer drawn.

## 1.1.1 - 2026-11-13

### Fixes
- Smoother robot: it now always moves on from where it is shown, along the new part of its path, until the next map update. It jumped when the map image changed while cleaning (the whole map was sent and drawn again, and the move started over) and when Roborock shortened its path (the new path was no longer taken for the same cleaning).
- The rooms are only sent again when they change: the area the robot scans while cleaning no longer counts.

## 1.1.0 - 2026-11-13

### Features
- **3D view**: the floors in their colors, the walls raised (doors stay open), the dock, the zones, the path and the robot moving on it, rendered with three.js — served by the integration and only loaded when the 3D view is opened. Drag to turn around the map, wheel or pinch to zoom, double-click to come back to the start view. `view: 3d` opens the card in 3D; the **2D / 3D** button switches (`show_view_toggle: false` hides it).
- **Full screen** button in the header, as on the weather card: the map at its largest over the page, in 2D or 3D; ✕, Escape or the back button close it (`show_fullscreen: false` hides the button).
- `embedded: true` option: the map alone, without card background, padding nor header, for another card that shows it. [ha-vacuum-card](https://github.com/juju35/ha-vacuum-card) uses it to draw this map instead of the Roborock map picture.

### Fixes
- Room names too wide for their room are cut with "…" at the room's width, as in the Roborock app, instead of showing the icon alone; only a very small room keeps the icon alone. The full name stays as a tooltip.
- Thick shapes of the wall layer (furniture, places out of reach) are no longer drawn as walls: they are drawn faintly, like the floor, and stay flat in 3D. Only thin shapes are walls.

## 1.0.0 - 2026-11-13

### Features
- Vacuum Map integration: reads the maps the official Roborock integration already fetches (no extra cloud or device traffic) and turns them into vectors — the outline of each room, the floor and the walls, simplified so the edges are clean instead of pixelated.
- `custom:vacuum-map-card`, served and registered by the integration: rooms in soft colors with their name and an icon guessed from the name, walls, doors, dock, no-go and no-mop zones, virtual walls and, optionally, obstacles.
- Live: the robot travels the new part of its path between two map updates (about every 30 s while cleaning) instead of jumping, the path grows behind it, and the room being cleaned stands out.
- Options: `rotation` (0, 90, 180, 270), `show_labels`, `show_path`, `show_zones`, `show_obstacles`, `rooms` (name, icon, color or hidden per room), `map`, `max_height`; visual editor.
- Room names too wide for their room show the icon alone, with the name as a tooltip.
- Diagnostics include the raw maps, to reproduce a rendering issue.
- Translations: English, French, German, Spanish, Italian, Dutch, Portuguese, Polish, Romanian, Danish, Swedish, Bulgarian, Russian, Ukrainian, Hungarian, Slovak, Czech, Slovenian, Latvian, Greek, Serbian (Cyrillic and Latin).
