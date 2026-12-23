import { vmValetudoModel } from "./models.js";

// ── Illustrated header ("banner", 90 px) ──────────────────────────────────
// The title on the wall at the left; at the right, the home's map on the wall and the vacuum drawn before it (the same pictures and model
// selection as ha-vacuum-card: robot with or without its dock or Clean Base, animated by what it does), on a 10 px
// parquet strip edge to edge. Day or night: illustration_theme, else Home Assistant's dark theme alone (a light theme
// keeps the day picture after sunset).
export function vmIsNight(hass, config) {
  const theme = config?.illustration_theme;
  if (theme === 'night') return true;
  if (theme === 'day') return false;
  return !!hass?.themes?.darkMode;
}

// The map on the wall, 230 × 80 (x 200 to 430), at the right of the banner and fading in after the text: a home's plan,
// room by room, with the robot seen from above. `state`: cleaning, it goes round the living room and leaves its trail; on
// its dock, it waits in the kitchen; elsewhere (paused, idle, an error, on its way back), it stands where it stopped. No id
// inside: several cards on a page cannot clash.
export function vmSceneSvg(night, state) {
  const k = (day, dark) => (night ? dark : day);
  const cleaning = state === 'cleaning';
  const docked = ['docked', 'charging', 'unavailable', 'unknown'].includes(state);
  const spot = docked ? 'dock' : state === 'returning' ? 'back' : cleaning ? 'run' : 'stop';
  const trail = docked ? '' : `<g class="vm-trail"><path d="M400 50H356V58H414V54H360V64H390V68H354" stroke="#fff" stroke-width="2.2" fill="none" stroke-linecap="round" stroke-linejoin="round" opacity=".95"/><path d="M280 50H340V55H280V60H340V65H280V70H322" stroke="#fff" stroke-width="2.2" fill="none" stroke-linecap="round" stroke-linejoin="round" opacity=".95"/><path d="M340 58H356" stroke="#fff" stroke-width="2.2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></g>`;
  return `<svg class="vm-room" viewBox="200 0 230 80" preserveAspectRatio="xMaxYMax meet" aria-hidden="true" focusable="false">
    <g transform="translate(44 6) scale(.74)"><rect x="218" y="4" width="210" height="73" fill="${k("#fff", "#aeb8c6")}" rx="3"/><rect x="222" y="8" width="62" height="34" fill="${k("#ffe3b0", "#6b5836")}" rx="1"/><rect x="288" y="8" width="58" height="34" fill="${k("#cfe3fb", "#34506f")}" rx="1"/><rect x="350" y="8" width="74" height="30" fill="${k("#d9f2de", "#335a42")}" rx="1"/><rect x="222" y="46" width="48" height="27" fill="${k("#f8d3dc", "#6b414c")}" rx="1"/><rect x="274" y="46" width="72" height="27" fill="${k("#e6dcfb", "#4a4070")}" rx="1"/><rect x="350" y="42" width="74" height="31" fill="${k("#d3f0ec", "#2f5b58")}" rx="1"/><rect x="262" y="42" width="12" height="4" fill="${k("#ece6da", "#46505f")}"/><rect x="284" y="24" width="4" height="10" fill="${k("#ece6da", "#46505f")}"/><rect x="346" y="20" width="4" height="10" fill="${k("#ece6da", "#46505f")}"/><rect x="308" y="42" width="12" height="4" fill="${k("#ece6da", "#46505f")}"/><rect x="270" y="56" width="4" height="9" fill="${k("#ece6da", "#46505f")}"/><rect x="346" y="54" width="4" height="9" fill="${k("#ece6da", "#46505f")}"/><rect x="226" y="12" width="24" height="11" fill="${k("#8fa9dc", "#4f6899")}" rx="2"/><rect x="226" y="12" width="24" height="4" fill="${k("#6f8cc8", "#3f5580")}" rx="1.5"/><rect x="300" y="20" width="24" height="12" fill="${k("#b98a5c", "#6b4d35")}" rx="1.5"/><rect x="303" y="15" width="6" height="3.5" fill="${k("#8a6038", "#4f3827")}" rx="1"/><rect x="314" y="15" width="6" height="3.5" fill="${k("#8a6038", "#4f3827")}" rx="1"/><rect x="303" y="34" width="6" height="3.5" fill="${k("#8a6038", "#4f3827")}" rx="1"/><rect x="314" y="34" width="6" height="3.5" fill="${k("#8a6038", "#4f3827")}" rx="1"/><rect x="356" y="10" width="30" height="16" fill="#fff" rx="1.5"/><rect x="358" y="12" width="10" height="12" fill="${k("#b9c8dc", "#7b8fae")}" rx="1.5"/><rect x="371" y="12" width="14" height="12" fill="#7fb0d8" rx="1"/><rect x="400" y="10" width="22" height="9" fill="${k("#a87447", "#6b4d35")}" rx="1"/><rect x="224" y="64" width="20" height="8" fill="#fff" rx="3"/><circle cx="262" cy="67" r="3.5" fill="#fff"/><rect x="396" y="62" width="26" height="9" fill="${k("#8b98a8", "#59636f")}" rx="1"/><circle cx="403" cy="66.5" r="2.6" fill="#24303d"/><circle cx="412" cy="66.5" r="2.6" fill="#24303d"/>${trail}<rect x="414" y="44" width="8" height="7" fill="#24303d" rx="1.5"/><path d="M419 45l-3 3.5h2l-1 2.5l3 -3.5h-2Z" fill="#ffd257"/>
      <g class="vm-bot ${spot}"><circle r="15" fill="${state === 'error' ? '#ff3b30' : '#1c7ed6'}" opacity="${docked ? 0 : 0.3}"/><circle r="11.5" fill="#fff"/><circle r="10" fill="#24303d"/><circle r="7.6" fill="#4a5563"/><circle r="3.2" fill="#14191f" stroke="#8b98a8" stroke-width=".9"/><circle cy="-6.8" r="1.7" fill="#58c1ff"/></g>
    </g></svg>`;
}

// The vacuum's device, from the device registry: its model and name pick the picture (as in ha-vacuum-card); its dock
// (a device of its own with the Roborock integration: "<model> Dock", or an identifier ending in _dock) draws the dock.
export function vmDevice(hass, entityId) {
  const entry = hass?.entities?.[entityId];
  const d = entry?.device_id ? hass.devices?.[entry.device_id] : null;
  // A robot running Valetudo is an MQTT device, its model « Roborock S5 »
  const model = d?.manufacturer === 'Valetudo' ? vmValetudoModel(d.model) : String(d?.model || '');
  const ids = (d?.identifiers || []).map((i) => String(i[1]));
  const dock = {};
  if (d) {
    for (const [id, other] of Object.entries(hass.devices || {})) {
      if (id === entry.device_id) continue;
      const own = (other.identifiers || []).some((i) => /_dock$/.test(String(i[1])) && ids.includes(String(i[1]).replace(/_dock$/, '')));
      if (own || (d.name && other.name === `${d.name} Dock`) || (model && other.model === `${model} Dock`)) dock[id] = true;
    }
  }
  return {
    kind: /\.(wdv|wetdryvac)\./.test(model) ? 'wetdry' : 'robot', // wet-dry vacuums: no map, no picture
    model,
    name: d?.name_by_user || d?.name || hass?.states?.[entityId]?.attributes?.friendly_name || '',
    rawName: d?.name || '',
    platform: entry?.platform,
    dock,
  };
}

// What the robot does, for the picture's animation: out cleaning, back to its dock, or at rest (null)
export function vmActivity(state) {
  if (state === 'cleaning') return 'vacuum';
  if (state === 'returning') return 'returning';
  return null;
}

// Size and right edge of the device in the 230 × 80 scene, beside the map: a robot with its dock or Clean Base (square drawing),
// a robot on the floor (out cleaning: about the size of the robot docked in its base, so
// that it does not dominate the banner, and room left at the right for its sway).
export const VM_TARGETS = { base: [104, 72, 226], floor: [62, 32, 221] };
export const vmPct = (v) => `${+(v * 100).toFixed(2)}%`;
// Position of a picture in the scene (percent of the scene), its drawing standing on the floor
export function vmPlace(svg) {
  const num4 = (re) => re.exec(svg)?.[1].trim().split(/\s+/).map(Number);
  const [, , W, H] = num4(/viewBox="([^"]+)"/);
  const box = num4(/data-box="([^"]+)"/);
  const [x0, y0, x1, y1] = box?.length === 4 ? box : [0, 0, W, H];
  const [bw, bh, right] = VM_TARGETS[W === H ? 'base' : 'floor'];
  const s = Math.min(bw / (x1 - x0), bh / (y1 - y0));
  return `left:${vmPct((right - x1 * s) / 230)};top:${vmPct((80 - y1 * s) / 80)};width:${vmPct((W * s) / 230)};height:${vmPct((H * s) / 80)}`;
}

// The picture fades in right of the header's text, whatever its length and the card's width: --sf0 and --sf1 are where
// the fade starts and ends in the picture. `limit`: the share of the picture the text may cover at most.
export const fitScene = (root, text, limit) => {
  const banner = root?.querySelector?.(".banner");
  const box = banner?.querySelector?.(".vm-scene")?.getBoundingClientRect?.();
  if (!box?.width || !banner.style?.setProperty) return;
  let end = 0;
  for (const n of banner.querySelectorAll(text)) {
    const range = document.createRange();
    range.selectNodeContents(n);
    end = Math.max(end, Math.min(n.getBoundingClientRect().right, range.getBoundingClientRect().right));
  }
  const from = Math.round(Math.min(Math.max(end - box.left - 4, 0), box.width * limit));
  banner.style.setProperty("--sf0", `${from}px`);
  banner.style.setProperty("--sf1", `${from + Math.round(box.width * 0.15)}px`);
};

export const VM_BANNER_STYLE = `
ha-card.ill { padding: 0; container-type: inline-size; }
ha-card.ill > .head { display: block; margin: 0; }
ha-card.ill > .body { padding: 8px 10px 12px; }
.banner { position: relative; overflow: hidden; height: 90px; background: linear-gradient(#e6eef7, #c6d5e5); color: #0d2a45; --vm-scene-w: min(200px, 58%); }
.banner.night { background: linear-gradient(#232d3c, #303d50); color: #fff; }
/* --vm-scene-w is the width the text leaves the picture, which fades in after it (--sf0, --sf1: see fitScene). */
.vm-scene { position: absolute; right: 0; bottom: 10px; width: 230px; height: 80px; overflow: hidden;
  -webkit-mask-image: linear-gradient(90deg, transparent var(--sf0, 0px), #000 var(--sf1, 34px), #000 calc(100% - var(--sf2, 0px)), transparent); mask-image: linear-gradient(90deg, transparent var(--sf0, 0px), #000 var(--sf1, 34px), #000 calc(100% - var(--sf2, 0px)), transparent); }
.vm-bot.run { transform: translate(290px, 55px); animation: vm-run 9s linear infinite; }
.vm-bot.stop { transform: translate(322px, 60px); }
.vm-bot.back { transform: translate(366px, 57px); }
.vm-bot.dock { transform: translate(406px, 53px); }
@keyframes vm-run { 0%, 100% { transform: translate(290px, 55px); } 38% { transform: translate(334px, 55px); } 48% { transform: translate(334px, 64px); } 88% { transform: translate(290px, 64px); } }
.vm-room { position: absolute; inset: 0; width: 100%; height: 100%; display: block; }
.vm-dev { position: absolute; }
.vm-dev img { width: 100%; height: 100%; display: block; object-fit: contain; object-position: 50% 100%; filter: drop-shadow(0 2px 3px rgba(0,0,0,.16)); }
.night .vm-dev img { filter: drop-shadow(0 0 1.2px rgba(255,255,255,.55)) drop-shadow(0 0 5px rgba(170,200,255,.28)) brightness(1.12); }
.vm-alert { position: absolute; right: 4%; top: 2px; width: 18px; height: 18px; border-radius: 50%; display: grid; place-items: center;
  font: 700 12px/1 system-ui, sans-serif; color: #fff; background: var(--error-color, #db4437); box-shadow: 0 1px 3px rgba(0,0,0,.25);
  animation: vm-blink 1.4s ease-in-out infinite; }
@keyframes vm-blink { 50% { opacity: .45; } }
.vm-ground { position: absolute; left: 0; right: 0; bottom: 0; height: 10px;
  background: linear-gradient(#b98a5c, #b98a5c) 0 0 / 100% 1px no-repeat, repeating-linear-gradient(90deg, #dcb077 0 40px, #c79a5f 40px 41px); }
.night .vm-ground { background: linear-gradient(#6b5335, #6b5335) 0 0 / 100% 1px no-repeat, repeating-linear-gradient(90deg, #5b4630 0 40px, #4a3825 40px 41px); }
.htext { position: absolute; left: 14px; top: 0; bottom: 10px; right: calc(var(--vm-scene-w) + 4px); display: flex; align-items: center; gap: 10px; min-width: 0; }
.htext .titles { flex: 1 1 0; min-width: 0; }
.htext .sub { font-size: 13px; color: #3b5b78; }
/* Status pill in the state's colour on a frosted tint (where it goes: see the rule below and _fitPill). */
.chip { --c: var(--vm-tone); display: inline-flex; align-items: center; gap: 4px; flex: 0 1 auto; min-width: 0; max-width: 51%;
  box-sizing: border-box; overflow: hidden; white-space: nowrap; padding: 1px 8px; border-radius: 12px; font-size: 11px; font-weight: 500;
  line-height: 16px; background: color-mix(in srgb, var(--c) 18%, rgba(255,255,255,.78)); color: color-mix(in srgb, var(--c) 45%, #0d2a45); }
.night .chip { background: color-mix(in srgb, var(--c) 30%, rgba(8,18,38,.55)); color: color-mix(in srgb, var(--c) 35%, #ffffff); }
.chip .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--c); flex: none; }
.chip-text { min-width: 0; overflow: hidden; text-overflow: ellipsis; }
.night .htext .sub { color: rgba(255,255,255,.78); }
.banner .badge { background: rgba(255,255,255,.62); box-shadow: inset 0 0 0 1px rgba(47,128,237,.18); }
.banner.night .badge { background: rgba(255,255,255,.12); box-shadow: inset 0 0 0 1px rgba(255,255,255,.14); }
ha-card.ill .fs { top: 6px; left: 6px; width: 30px; height: 30px; background: #fff; color: #44515f; box-shadow: 0 1px 3px rgba(0,0,0,.12); }
ha-card.ill.night .fs { background: #1f2633; color: #e6ebf1; }
ha-card.ill .fs:hover { background: #f1f3f6; color: #10283f; }
ha-card.ill.night .fs:hover { background: #2a3344; color: #fff; }
@container (max-width: 340px) { .vm-scene { width: 172.5px; height: 60px; } }
@container (max-width: 300px) { .banner { --vm-scene-w: 44%; } }
@container (max-width: 200px) { .vm-scene { display: none; } .htext { right: 8px; } }
@media (prefers-reduced-motion: reduce) { .vm-alert, .vm-bot.run { animation: none; } }
`;
