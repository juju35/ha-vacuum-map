// Pure functions of the card, run without a browser: node --test test/*.test.mjs
import assert from 'node:assert/strict';
import { bundle } from '../scripts/bundle.mjs';
import { test } from 'node:test';
import vm from 'node:vm';

// The card assembled from its ES modules (src/vacuum-map-card/), as scripts/build-frontend.mjs does.
const source = bundle('src/vacuum-map-card/index.js');
const defined = {};
const context = {
  HTMLElement: class {},
  customElements: { get: (name) => defined[name], define: (name, cls) => (defined[name] = cls) },
  console: { info() {} },
  document: { hidden: false },
  performance,
  requestAnimationFrame: () => 1,
};
context.window = context;
vm.createContext(context);
vm.runInContext(`${source}\nthis.api = { vmRoomIcon, vmLang, vmT, vmTone, vmEscape, VM_STRINGS, vmIsNight, vmActivity, vmDevice, vmAutoSvg, vmPlace, VM_ROBOROCK_MODELS, VM_IROBOT_MODELS, VM_DREAME_MODELS, VM_EUFY_MODELS, VM_NARWAL_MODELS, VM_ECOVACS_MODELS, vmBrandOf, vmValetudoModel, vmModelDevice, vmCameraView, VM_FULL_STYLE, VM_STYLE, VM_BANNER_STYLE };`, context);
const { vmRoomIcon, vmLang, vmT, vmTone, vmEscape, VM_STRINGS, vmIsNight, vmActivity, vmDevice, vmAutoSvg, vmPlace, VM_ROBOROCK_MODELS, VM_IROBOT_MODELS, VM_DREAME_MODELS, VM_EUFY_MODELS, VM_NARWAL_MODELS, VM_ECOVACS_MODELS, vmBrandOf, vmValetudoModel, vmModelDevice, vmCameraView } = context.api;

test('elements and card picker entry are defined once', () => {
  assert.ok(defined['vacuum-map-card']);
  assert.ok(defined['vacuum-map-card-editor']);
  assert.equal(context.customCards.filter((c) => c.type === 'vacuum-map-card').length, 1);
});

test('room icons from names, in several languages', () => {
  const cases = {
    'Chambre Parents': 'mdi:bed',
    "Chambre d'amis": 'mdi:bed',
    'Salle à manger': 'mdi:silverware-fork-knife',
    'Salle de bains': 'mdi:shower',
    Cuisine: 'mdi:stove',
    Toilettes: 'mdi:toilet',
    Couloir: 'mdi:shoe-print',
    Entrée: 'mdi:door',
    Salon: 'mdi:sofa',
    'Living room': 'mdi:sofa',
    Küche: 'mdi:stove',
    Badezimmer: 'mdi:shower',
    'Kids room': 'mdi:bed',
    Bureau: 'mdi:desk',
    Somewhere: 'mdi:square-rounded-outline',
  };
  for (const [name, icon] of Object.entries(cases)) assert.equal(vmRoomIcon(name), icon, name);
});

test('every language has every key', () => {
  const keys = Object.keys(VM_STRINGS.en).sort();
  for (const [lang, table] of Object.entries(VM_STRINGS)) assert.deepEqual(Object.keys(table).sort(), keys, lang);
  assert.equal(Object.keys(VM_STRINGS).length, 22);
});

test('language fallback', () => {
  assert.equal(vmLang({ locale: { language: 'fr' } }), 'fr');
  assert.equal(vmLang({ locale: { language: 'pt-BR' } }), 'pt');
  assert.equal(vmLang({ locale: { language: 'sr-Latn' } }), 'sr-Latn');
  assert.equal(vmLang({ locale: { language: 'ja' } }), 'en');
  assert.equal(vmT({ locale: { language: 'de' } }, 'e_path'), 'Weg');
});

test('tone and escaping', () => {
  assert.equal(vmTone('cleaning'), 'active');
  assert.equal(vmTone('docked'), 'ok');
  assert.equal(vmTone('error'), 'error');
  assert.equal(vmEscape('<b>"x"</b>'), '&lt;b&gt;&quot;x&quot;&lt;/b&gt;');
});

test('illustrated header: night, activity, device picture', () => {
  // The theme alone decides: a light theme keeps the day after sunset, a dark one gives the night even while the sun
  // is up; forced wins.
  assert.equal(vmIsNight({ states: { 'sun.sun': { state: 'below_horizon' } } }, {}), false);
  assert.equal(vmIsNight({ states: { 'sun.sun': { state: 'below_horizon' } }, themes: { darkMode: true } }, {}), true);
  assert.equal(vmIsNight({ states: { 'sun.sun': { state: 'above_horizon' } }, themes: { darkMode: true } }, {}), true);
  assert.equal(vmIsNight({ states: { 'sun.sun': { state: 'above_horizon' } }, themes: { darkMode: false } }, {}), false);
  assert.equal(vmIsNight({ states: { 'sun.sun': { state: 'unavailable' } }, themes: { darkMode: false } }, {}), false);
  assert.equal(vmIsNight({ states: { 'sun.sun': { state: 'above_horizon' } }, themes: { darkMode: true } }, { illustration_theme: 'day' }), false);
  assert.equal(vmIsNight({ states: { 'sun.sun': { state: 'above_horizon' } }, themes: { darkMode: false } }, { illustration_theme: 'night' }), true);
  assert.equal(vmIsNight({ states: {}, themes: { darkMode: true } }, {}), true);
  assert.equal(vmIsNight({ states: { 'sun.sun': { state: 'below_horizon' } } }, { illustration_theme: 'day' }), false);
  assert.equal(vmActivity('cleaning'), 'vacuum');
  assert.equal(vmActivity('returning'), 'returning');
  assert.equal(vmActivity('docked'), null);
  const hass = {
    states: {},
    entities: { 'vacuum.s': { device_id: 'r', platform: 'roborock' } },
    devices: { r: { name: 'Robot', model: 'roborock.vacuum.a70', identifiers: [['roborock', 'x']] }, d: { name: 'Robot Dock', identifiers: [['roborock', 'x_dock']] } },
  };
  const dev = vmDevice(hass, 'vacuum.s');
  assert.deepEqual(Object.keys(dev.dock), ['d']);
  const docked = vmAutoSvg(dev, null);
  assert.match(docked, /viewBox="0 0 160 160"/); // the robot in front of its dock
  assert.match(vmAutoSvg(dev, 'vacuum'), /viewBox="0 0 160 104"/); // out on the floor
  assert.match(vmPlace(docked), /^left:[\d.]+%;top:[\d.]+%;width:[\d.]+%;height:[\d.]+%$/);
});

test('model option: Roborock models, drawn like the device', () => {
  const values = VM_ROBOROCK_MODELS.map((o) => o.value);
  assert.ok(values.includes('roborock.vacuum.a75'));
  // Wet-dry vacuums (F25 Ultra, Dyad) have no map: not offered, not drawn
  assert.ok(!values.some((v) => /\.(wdv|wetdryvac)\./.test(v)));
  assert.ok(VM_ROBOROCK_MODELS.every((o) => /^Roborock /.test(o.label)));
  assert.ok(!values.some((v) => /^(dreame|xiaomi|deebot)/.test(v) || v === 'rockrobo.vacuum.v1'));
  assert.equal(new Set(VM_ROBOROCK_MODELS.map((o) => o.label)).size, VM_ROBOROCK_MODELS.length);
  assert.match(vmAutoSvg(vmModelDevice('roborock.vacuum.a75'), null), /viewBox="0 0 160 160"/); // Qrevo: in its dock
  assert.match(vmAutoSvg(vmModelDevice('roborock.vacuum.a38'), null), /viewBox="0 0 160 104"/); // Q7 Max: no dock
});

test('robot on the floor: sized like the docked robot, standing on the floor, not clipped', () => {
  const dev = vmModelDevice('roborock.vacuum.a143');
  const n = (svg) => Object.fromEntries(vmPlace(svg).split(';').map((kv) => kv.split(':')).map(([k, v]) => [k, parseFloat(v)]));
  const floor = n(vmAutoSvg(dev, 'vacuum'));
  // 160 × 104 drawing, robot box 8…152 × 27…88: robot about 29 % of the scene width, at most 45 % of its height
  assert.ok((floor.width * 144) / 160 <= 30, `robot ${floor.width}`);
  assert.ok((floor.height * 61) / 104 <= 45);
  assert.ok(floor.left + floor.width <= 100);
  assert.ok(Math.abs(floor.top + (floor.height * 88) / 104 - 100) < 0.1); // its box stands on the floor (y 80)
});

test('status pill: after the whole title, else under the subtitle, else its dot; measured, in both headers', () => {
  const pill = source.match(/\n\.chip \{[^}]*\}/)?.[0] ?? '';
  assert.match(pill, /font-size: 11px/);
  // On the title row only with the whole title beside it; under the (one-line) subtitle otherwise; no fixed threshold
  assert.match(source, /\.titles \.trow > \.title \{ flex: 0 1 auto; min-width: 0; \}/);
  assert.match(source, /\.titles\.below \.trow \{ display: contents; \}/);
  assert.match(source, /\.titles\.below :is\(\.sub\) \{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; \}/);
  assert.match(source, /@container \(max-width: 200px\) \{ \.titles \.trow > \.chip \{ padding: 4px; \}/);
  assert.doesNotMatch(source, /max-width: 260px|data-wrap|min-width: 4ch/);
  assert.match(source, /_measurePill\(root = this\.shadowRoot\)/);
  assert.match(source, /class="chip" title="\$\{vmEscape\(status\)\}" aria-label="\$\{vmEscape\(status\)\}"/);
  // the classic header (and the full screen one) has the same pill on its title row
  assert.match(source, /<div class="trow"><div class="title">\$\{vmEscape\(title\)\}<\/div>\$\{\n {8}status \? `<span class="chip flat"/);
  // the status is in the pill, not repeated in the subtitle
  assert.doesNotMatch(source, /\[status, this\._geometry/);
});

test("the map's own rotation (the Dreame app's) unless the rotation option is set", () => {
  const card = Object.create(defined['vacuum-map-card'].prototype);
  card._geometry = { size: [20, 10], rotation: 90 };
  card._config = {};
  assert.deepEqual([...card._tp(2, 3)], [7, 2]);
  card._config = { rotation: 0 };
  assert.deepEqual([...card._tp(2, 3)], [2, 3]);
  card._config = { rotation: '180' };
  assert.deepEqual([...card._tp(2, 3)], [18, 7]);
  card._geometry = { size: [20, 10] };
  card._config = {};
  assert.deepEqual([...card._tp(2, 3)], [2, 3]);
});

test('editor: an unset rotation is not written back as 0', () => {
  const src = source.slice(source.indexOf('class VacuumMapCardEditor'));
  assert.doesNotMatch(src, /rotation: String\(this\._config\.rotation \?\? 0\)/);
  assert.match(src, /this\._config\.rotation != null \? \{ rotation: String\(this\._config\.rotation\) \}/);
});

test('room colours from the configuration are escaped in the labels', () => {
  const card = Object.create(defined['vacuum-map-card'].prototype);
  card._config = { show_labels: true, rooms: { 1: { name: 'Hall', color: 'red"><img src=x onerror=alert(1)>' } } };
  card._geometry = { rooms: [{ id: 1, name: 'Hall' }] };
  const html = card._labelsHtml();
  assert.doesNotMatch(html, /<img/);
  assert.match(html, /background:red&quot;&gt;&lt;img/);
});

test('hass of another entity: the header is not worked out again', () => {
  const card = Object.create(defined['vacuum-map-card'].prototype);
  card._config = { entity: 'vacuum.s' };
  card._unsub = () => {};
  let heads = 0;
  let rooms = 0;
  card._renderHead = () => heads++;
  card._updateActiveRoom = () => rooms++;
  const vac = { state: 'cleaning', attributes: {} };
  const base = { states: { 'vacuum.s': vac, 'light.a': { state: 'on' } }, themes: { darkMode: false }, devices: {}, entities: {} };
  card.hass = base;
  card.hass = { ...base, states: { ...base.states, 'light.a': { state: 'off' } } };
  assert.equal(heads, 1);
  assert.equal(rooms, 1);
  card.hass = { ...base, states: { ...base.states, 'vacuum.s': { state: 'returning', attributes: {} } } };
  card.hass = { ...base, states: { ...base.states, 'vacuum.s': { state: 'returning', attributes: {} } }, themes: { darkMode: true } };
  assert.equal(heads, 3);
  assert.equal(rooms, 3);
});

test('3D camera views: start view by default, values rounded and kept in range', () => {
  const view = (v) => ({ ...vmCameraView(v) }); // out of the sandbox's realm
  assert.deepEqual(view(null), { rotation: 0, tilt: 47, zoom: 1, pan_x: 0, pan_y: 0 });
  assert.deepEqual(view({ rotation: 200, tilt: 90, zoom: 9, pan_x: -2, pan_y: '0.12345' }), { rotation: -160, tilt: 77, zoom: 4, pan_x: -0.6, pan_y: 0.123 });
  assert.deepEqual(view({ rotation: 'x', tilt: '', zoom: null }), { rotation: 0, tilt: 47, zoom: 1, pan_x: 0, pan_y: 0 });
  assert.equal(vmCameraView({ rotation: -190 }).rotation, 170);
});

test('iRobot pictures: Roomba+ devices and the iRobot models of the model option', () => {
  // Roomba+ names its device after the robot: a Combo j9+ is drawn with its Clean Base and front camera
  const svg = vmAutoSvg({ kind: 'robot', platform: 'roomba_plus', model: 'Roomba Combo j9+', name: 'Roomba Combo j9+', dock: {} });
  assert.match(svg, /stroke="#6fa8ff"/, 'front camera of the j series');
  assert.match(svg, /viewBox="0 0 160 160"/, 'drawn with its Clean Base');
  assert.ok(VM_IROBOT_MODELS.some((o) => o.value === 'c975020' && o.label === 'iRobot Roomba Combo j9+'));
  assert.match(vmAutoSvg(vmModelDevice('c975020')), /stroke="#6fa8ff"/);
  // Roomba+ gives the SKU as the model: a Combo j9+ renamed « Kitchen » is still drawn as one
  assert.match(vmAutoSvg({ kind: 'robot', platform: 'roomba_plus', model: 'c955020', name: 'Kitchen', rawName: 'Kitchen', dock: {} }), /stroke="#6fa8ff"/);
  // A Braava is drawn at its own size, smaller than a Roomba, as in ha-vacuum-card (the 240 smaller still)
  const m6 = vmAutoSvg({ kind: 'robot', platform: 'roomba_plus', name: 'Braava jet m6', dock: {} });
  const b240 = vmAutoSvg({ kind: 'robot', platform: 'braava_240_ble', name: 'Kitchen', dock: {} });
  const width = (svg) => Number(/<rect x="[^"]+" y="[^"]+" width="([^"]+)"/.exec(svg)[1]);
  assert.ok(width(b240) < width(m6));
  assert.deepEqual([...VM_IROBOT_MODELS.map((o) => o.label)], [...VM_IROBOT_MODELS.map((o) => o.label)].sort((a, b) => a.localeCompare(b, 'en', { numeric: true })));
});

test('Dreame models of the model option: the Dreame-branded ones, drawn white like the device', () => {
  const values = VM_DREAME_MODELS.map((o) => o.value);
  assert.ok(VM_DREAME_MODELS.some((o) => o.value === 'dreame.vacuum.r2228o' && o.label === 'Dreame L10s Ultra'));
  assert.ok(VM_DREAME_MODELS.some((o) => o.label === 'Dreame X50 Ultra Complete'));
  // Mi / Xiaomi / Mijia robots built by Dreame are Xiaomi's: not offered
  assert.ok(!values.includes('dreame.vacuum.p2150o') && !values.includes('dreame.vacuum.r2254'));
  assert.equal(new Set(VM_DREAME_MODELS.map((o) => o.label)).size, VM_DREAME_MODELS.length);
  assert.deepEqual([...VM_DREAME_MODELS.map((o) => o.label)], [...VM_DREAME_MODELS.map((o) => o.label)].sort((a, b) => a.localeCompare(b, 'en', { numeric: true })));
  // A Dreame Vacuum device renamed « Kitchen »: drawn from its model, white, in its dock (Ultra)
  const svg = vmAutoSvg({ kind: 'robot', platform: 'dreame_vacuum', model: 'dreame.vacuum.r2228o', name: 'Kitchen', rawName: 'Kitchen', dock: {} });
  assert.match(svg, /viewBox="0 0 160 160"/);
  assert.match(svg, /#f4f4f2/);
});

test('the card lists the integrations it draws a map of; any iRobot SKU draws its robot', () => {
  assert.deepEqual([...defined['vacuum-map-card'].platforms], ['roborock', 'roomba_plus', 'dreame_vacuum', 'robovac_mqtt', 'narwal', 'ecovacs', 'valetudo']);
  // i755840 (Roomba i7+) is not offered by the editor but is a known SKU: its Clean Base is drawn
  assert.match(vmAutoSvg(vmModelDevice('i755840')), /viewBox="0 0 160 160"/);
});

test('charter: no filled button — the floating map tools keep the card face with an outline, the view picked an accent outline', () => {
  const css = [context.api.VM_FULL_STYLE, context.api.VM_STYLE, context.api.VM_BANNER_STYLE].join('\n');
  const rule = (sel) => css.match(new RegExp(`(?:^|[}\\s])${sel.replace(/[.()]/g, '\\$&')} \\{([^}]*)\\}`))?.[1] ?? '';
  const outline = /border: 1px solid color-mix\(in srgb, var\(--primary-text-color, #212121\) 18%, transparent\)/;
  for (const sel of ['.vt', '.fs', '.cam']) assert.match(rule(sel), outline, sel);
  assert.match(rule('.vt button.on'), /background: transparent;/);
  assert.match(rule('.vt button.on'), /box-shadow: inset 0 0 0 1px color-mix\(in srgb, var\(--vm-accent\) 60%, transparent\)/);
  assert.match(rule('.vt button'), /background: none;/);
  assert.match(rule('.icon-btn'), /all: unset;/);
  assert.doesNotMatch(rule('.icon-btn'), /background/);
});

// The card catching up with its live updates: it must not replay a path it already shows
function liveCard(robot, since) {
  const card = Object.create(defined['vacuum-map-card'].prototype);
  const path = [];
  for (let i = 0; i < 300; i++) path.push(i * 4, 0);
  Object.assign(card, {
    _config: { show_path: true },
    _geometry: { size: [2000, 2000] },
    _view: {},
    _hass: { states: {} },
    shadowRoot: { querySelector: () => null, querySelectorAll: () => [] },
    _renderHead() {},
    _updateActiveRoom() {},
    _drawAll() {},
    _pct: () => '',
    _points: () => '',
    _interval: 35000,
    _lastEvent: Date.now() - since,
    _robotAt: robot,
    _live: { path: path.slice(0, -2), robot: { x: 1192, y: 0 } },
  });
  return { card, path };
}

test('the robot moves to a new position without replaying the path', () => {
  const { card, path } = liveCard([1192, 0], 2000);
  card._onEvent({ live: { path, robot: { x: 1196, y: 0 } } });
  assert.equal(card._anim.segment.length / 2 - 1, 2);
  assert.ok(card._anim.duration > 0);
});

test('a card back after a while draws the path as it is', () => {
  const { card, path } = liveCard([80, 0], 60000);
  card._onEvent({ live: { path, robot: { x: 1196, y: 0 } } });
  assert.equal(card._anim.duration, 0);
});

test('updates in a burst, or a robot going back along its path, are not replayed', () => {
  const { card, path } = liveCard([80, 0], 100);
  card._onEvent({ live: { path, robot: { x: 1196, y: 0 } } });
  assert.equal(card._anim.duration, 0);
  assert.equal(card._anim.segment.length, 2);
});

test('Eufy models of the model option: one per name, each with its own picture', () => {
  assert.equal(VM_EUFY_MODELS.length, 46);
  assert.equal(new Set(VM_EUFY_MODELS.map((o) => o.label)).size, 46);
  assert.ok(VM_EUFY_MODELS.some((o) => o.value === 't2080a' && o.label === 'Eufy Omni S1 Pro'));
  for (const { value, label } of VM_EUFY_MODELS) {
    assert.equal(vmBrandOf(value), 'eufy', label);
    const svg = vmAutoSvg(vmModelDevice(value));
    assert.doesNotMatch(svg, /NaN|undefined/, label);
    assert.match(vmAutoSvg(vmModelDevice(value), 'vacuum'), /viewBox="0 0 160 104"/, label); // out on the floor
  }
  // No other brand is taken for Eufy
  for (const { value } of [...VM_ROBOROCK_MODELS, ...VM_IROBOT_MODELS, ...VM_DREAME_MODELS, ...VM_NARWAL_MODELS, ...VM_ECOVACS_MODELS]) assert.notEqual(vmBrandOf(value), 'eufy');
  assert.equal(vmBrandOf('constructor'), null);
});

test('a Eufy device is drawn from its model, whatever its name', () => {
  const device = (model, name) => ({ kind: 'robot', platform: 'robovac_mqtt', model, name, rawName: name, dock: {} });
  const s1 = vmAutoSvg(device('T2080A', 'Kitchen'));
  assert.equal(s1, vmAutoSvg(vmModelDevice('t2080a')));
  assert.match(s1, /viewBox="0 0 160 160"/); // with its station
  assert.equal(vmAutoSvg(device('T2352V11', 'Kitchen')), vmAutoSvg(vmModelDevice('t2352'))); // a full product code
  assert.match(vmAutoSvg(device('T2262', 'X8')), /viewBox="0 0 160 104"/); // no station
  assert.match(vmAutoSvg(device('T9999', 'Kitchen')), /viewBox="0 0 160 104"/); // a model of no table: a plain robot
});

test('Narwal and Ecovacs models: drawn from the name their integration gives', () => {
  assert.equal(VM_NARWAL_MODELS.length, 9);
  assert.ok(VM_NARWAL_MODELS.some((o) => o.value === 'flow 2' && o.label === 'Narwal Flow 2'));
  for (const { value, label } of [...VM_NARWAL_MODELS, ...VM_ECOVACS_MODELS]) assert.doesNotMatch(vmAutoSvg(vmModelDevice(value)), /NaN|undefined/, label);
  const device = (platform, model) => ({ kind: 'robot', platform, model, name: 'Kitchen', rawName: 'Kitchen', dock: {} });
  assert.equal(vmAutoSvg(device('narwal', 'Freo Z10 Ultra')), vmAutoSvg(vmModelDevice('freo z10 ultra')));
  assert.match(vmAutoSvg(device('narwal', 'Unknown')), /viewBox="0 0 160 160"/);
  assert.equal(vmAutoSvg(device('ecovacs', 'DEEBOT X1 Omni')), vmAutoSvg(vmModelDevice('deebot x1 omni')));
});

test('a robot running Valetudo is drawn from its Valetudo model name', () => {
  assert.equal(vmValetudoModel('Roborock V1'), 'rockrobo.vacuum.v1');
  assert.equal(vmBrandOf(vmValetudoModel('Dreame D9')), 'dreame');
  assert.equal(vmValetudoModel('Some Robot'), 'Some Robot');
  const hass = { states: {}, entities: { 'vacuum.v': { device_id: 'r', platform: 'mqtt' } }, devices: { r: { name: 'Robot', manufacturer: 'Valetudo', model: 'Dreame D9' } } };
  assert.equal(vmDevice(hass, 'vacuum.v').model, 'dreame.vacuum.p2009');
});
