// iRobot (roomba integration): the model is the robot's SKU — series letter, three digits, three digits of region
// (020 Europe, 840 / 820 America…): R980020 → Roomba 980, i755020 → Roomba i7+ (5 or 7 as second digit: with its
// Clean Base), c975020 → Roomba Combo j9+, m611020 → Braava jet m6. null when the model is not an iRobot SKU.
import { VM_EUFY_NAMES, vmEufyCode, vmEufyPicture } from "./eufy.js";
import { VM_NARWAL_NAMES, vmNarwalPicture } from "./narwal.js";
import { vmDysonSvg, vmRobotSvg, vmRoombaSvg } from "./robots.js";

export const vmIrobotName = (model) => {
  const m = /^([reijscm])(\d)(\d)(\d)\d{3}$/.exec(String(model || "").toLowerCase());
  if (!m) return null;
  const [, l, d1, d2, d3] = m;
  const plus = d2 === "5" || d2 === "7" ? "+" : "";
  if (l === "r") return `Roomba ${d1}${d2}${d3}`;
  if (l === "e") return `Roomba e${d1}`;
  if (l === "m") return `Braava jet m${d1}`;
  return l === "c" ? `Roomba Combo j${d1}${plus}` : `Roomba ${l}${d1}${plus}`;
};
// The iRobot models offered in the editor and recognized out of the box (European SKUs; the others are named by
// irobotName all the same).
export const VM_IROBOT_SKUS = [
  "r675020", "r694020", "r696020", "r960020", "r974020", "r976020", "r980020", "e515020", "i315020", "i355020", "i515020", "i555020",
  "i715020", "i755020", "s915020", "s955020", "j715020", "j755020", "j955020", "c755020", "c975020", "m611020",
];
// Commercial names of the common Roborock models, by the model id the integrations report (Roborock, Xiaomi Miio
// and Xiaomi Home alike): the picture and the logo then follow the model even when the device was renamed
// (« DustBusters »). Sources: python-roborock (const.py, device_info.yaml), python-miio, the tested vacuums of
// python-roborock's local server and the Mijia list of Tasshack/dreame-vacuum (Xiaomi Home).
export const VM_MODEL_NAMES = {
  "rockrobo.vacuum.v1": "Mi Robot Vacuum",
  "roborock.vacuum.m1s": "Mi Robot Vacuum 1S",
  "mijia.vacuum.v1": "Mi Robot Vacuum-Mop Essential",
  "mijia.vacuum.v2": "Mi Robot Vacuum-Mop Essential G1",
  "dreame.vacuum.mc1808": "Mi Robot Vacuum-Mop 1C",
  "viomi.vacuum.v7": "Mi Robot Vacuum-Mop P",
  "viomi.vacuum.v8": "Mi Robot Vacuum-Mop P",
  "dreame.vacuum.p2150o": "Mi Robot Vacuum-Mop",
  "dreame.vacuum.p2140o": "Mi Robot Vacuum-Mop 2",
  "dreame.vacuum.p2140p": "Mi Robot Vacuum-Mop 2",
  "dreame.vacuum.p2140q": "Mi Robot Vacuum-Mop 2",
  "ijai.vacuum.v3": "Mi Robot Vacuum-Mop 2 Pro",
  "dreame.vacuum.p2041o": "Mi Robot Vacuum-Mop 2 Pro+",
  "dreame.vacuum.p2150a": "Mi Robot Vacuum-Mop 2 Ultra",
  "dreame.vacuum.p2150b": "Mi Robot Vacuum-Mop 2 Ultra Set",
  "dreame.vacuum.p2148o": "Mi Robot Vacuum-Mop Ultra Slim",
  "dreame.vacuum.r2209": "Mi Robot Vacuum X10",
  "dreame.vacuum.p2114a": "Mi Robot Vacuum X10+",
  "xiaomi.vacuum.c102gl": "Mi Robot Vacuum X20+",
  "dreame.vacuum.r2211o": "Robot Vacuum S10+",
  "dreame.vacuum.r2254": "Mijia 1S",
  "dreame.vacuum.p2041": "Mijia 1T",
  "dreame.vacuum.p2140": "Mijia 2C",
  "dreame.vacuum.p2140a": "Mijia 2C",
  "dreame.vacuum.r2210": "Mijia Cleaning and Mopping Robot 2 Pro",
  "dreame.vacuum.p2114o": "Mijia Self-Cleaning Robot Vacuum-Mop",
  "dreame.vacuum.p2149o": "Mijia Self-Cleaning Robot Vacuum-Mop Pro",
  "xiaomi.vacuum.d110ch": "Mijia M40",
  "xiaomi.vacuum.c102cn": "Mijia Omni 2",
  "xiaomi.vacuum.d103cn": "Mijia Omni M30S",
  "roborock.vacuum.c1": "C1",
  "roborock.vacuum.e2": "E2",
  "roborock.vacuum.a01": "E4",
  "roborock.vacuum.s4": "S4",
  "roborock.vacuum.a19": "S4 Max",
  "roborock.vacuum.s5": "S5",
  "roborock.vacuum.s5e": "S5 Max",
  "roborock.vacuum.s6": "S6",
  "roborock.vacuum.t6": "T6",
  "roborock.vacuum.a08": "S6 Pure",
  "roborock.vacuum.a10": "S6 MaxV",
  "roborock.vacuum.a11": "T7",
  "roborock.vacuum.a14": "T7S",
  "roborock.vacuum.a23": "T7S Plus",
  "roborock.vacuum.a15": "S7",
  "roborock.vacuum.a27": "S7 MaxV",
  "roborock.vacuum.a62": "S7 Pro Ultra",
  "roborock.vacuum.a65": "S7 MaxV Ultra",
  "roborock.vacuum.a51": "S8",
  "roborock.vacuum.a70": "S8 Pro Ultra",
  "roborock.vacuum.a97": "S8 MaxV Ultra",
  "roborock.vacuum.a29": "G10",
  "roborock.vacuum.a30": "G10",
  "roborock.vacuum.a46": "G10S",
  "roborock.vacuum.a26": "G10S Pro",
  "roborock.vacuum.a34": "Q5",
  "roborock.vacuum.a72": "Q5 Pro",
  "roborock.vacuum.a125": "Q5 Max+",
  "roborock.vacuum.a40": "Q7",
  "roborock.vacuum.a38": "Q7 Max",
  "roborock.vacuum.a73": "Q8 Max",
  "roborock.vacuum.sc01": "Q7 Series",
  "roborock.vacuum.sc05": "Q7 Series",
  "roborock.vacuum.ss07": "Q10",
  "roborock.vacuum.a75": "Qrevo",
  "roborock.vacuum.a87": "Qrevo MaxV",
  "roborock.vacuum.a101": "Qrevo Pro",
  "roborock.vacuum.a104": "Qrevo S",
  "roborock.vacuum.a117": "Qrevo Master",
  "roborock.vacuum.a135": "Qrevo Curv",
  "roborock.vacuum.a123": "Qrevo Plus",
  "roborock.vacuum.a170": "Qrevo C",
  "roborock.vacuum.a187": "Qrevo Edge",
  "roborock.vacuum.a245": "Qrevo Curv 2 Flow",
  "roborock.vacuum.a294": "Qrevo 2 Pro",
  "roborock.vacuum.a298": "Qrevo Edge 2",
  "roborock.vacuum.a326": "Qrevo S Pro",
  "roborock.vacuum.a168": "QV 35A",
  "roborock.vacuum.a306": "P30 Pro",
  "roborock.vacuum.a146": "G30",
  "roborock.vacuum.a143": "Saros 10R",
  "roborock.vacuum.a144": "Saros 10R",
  "roborock.vacuum.a147": "Saros 10",
  "roborock.vacuum.a288": "Saros 20",
  "roborock.vacuum.a279": "Saros 20 Sonic",
  "roborock.vacuum.a307": "Saros 20 Flow",
  "dreame.vacuum.p2008": "F9",
  "dreame.vacuum.p2009": "D9",
  "dreame.vacuum.p2028": "Z10 Pro",
  "dreame.vacuum.p2029": "L10 Pro",
  "dreame.vacuum.r2205": "D10 Plus",
  "dreame.vacuum.r2228o": "L10s Ultra",
  // X50 Ultra / X50 Ultra Complete: every model id of Tasshack's supported device list (regional variants).
  "dreame.vacuum.r2518": "X50 Ultra (Enhanced Edition)",
  ...Object.fromEntries(
    ["r24896", "r24898", "r2489a", "r2489b", "r2489c", "r2489e", "r2489f", "r2489h", "r2489j", "r2489k", "r2489l", "r2489p", "r2489q", "r2489s", "r2489t", "r2489u", "r2489z", "r9538a", "r9538b", "r9538c", "r9538e", "r9538h", "r9538k", "r9538l", "r9538t", "r9538u"].map((id) => [`dreame.vacuum.${id}`, "X50 Ultra"]),
  ),
  ...Object.fromEntries(
    ["r2532", "r2532a", "r2532d", "r2532h", "r2532v", "r2532w", "r2532z", "r2538a", "r2538z", "r50485", "r5048a", "r5048h", "r9446a", "r9446b", "r9446c", "r9446h", "r9446j", "r9446k"].map((id) => [`dreame.vacuum.${id}`, "X50 Ultra Complete"]),
  ),
  // Ecovacs: the integration reports the commercial name (deviceName) as the model.
  "deebot n8": "DEEBOT N8",
  "deebot n8 pro": "DEEBOT N8 Pro",
  "deebot n8 pro+": "DEEBOT N8 Pro+",
  "deebot ozmo 920": "DEEBOT OZMO 920",
  "deebot ozmo 950": "DEEBOT OZMO 950",
  "deebot ozmo t8": "DEEBOT OZMO T8",
  "deebot t8 aivi": "DEEBOT T8 AIVI",
  "deebot t8+": "DEEBOT T8+",
  "deebot t9": "DEEBOT T9",
  "deebot t9+": "DEEBOT T9+",
  "deebot t10 omni": "DEEBOT T10 Omni",
  "deebot t20 omni": "DEEBOT T20 Omni",
  "deebot t30 omni": "DEEBOT T30 Omni",
  "deebot x1 omni": "DEEBOT X1 Omni",
  "deebot x1 turbo": "DEEBOT X1 Turbo",
  "deebot x2 omni": "DEEBOT X2 Omni",
  "deebot x5 pro omni": "DEEBOT X5 Pro Omni",
  // Dyson: the integration reports the product type as the model.
  n223: "360 Eye",
  276: "360 Heurist",
  277: "360 Vis Nav",
  // iRobot: the SKU as the model.
  ...Object.fromEntries(VM_IROBOT_SKUS.map((sku) => [sku, vmIrobotName(sku)])),
};
// Brand of a model id, for the logo: Xiaomi for the Mi / Xiaomi robots (built by Roborock for the first ones),
// Roborock for the other Roborock models, null when unknown (the logo of the integration is shown).
export const VM_XIAOMI_MODELS = new Set(["rockrobo.vacuum.v1", "roborock.vacuum.m1s"]);
export const VM_DYSON_MODELS = new Set(["n223", "276", "277"]);
export const vmBrandOf = (model) => {
  const m = String(model || "").toLowerCase();
  // Dreame and Viomi build some of the Mi / Xiaomi / Mijia robots: their names in the table tell them apart.
  if (VM_XIAOMI_MODELS.has(m) || /^(xiaomi|mijia|ijai)\./.test(m) || (/^(dreame|viomi)\./.test(m) && /^(mi |mijia|robot vacuum)/i.test(VM_MODEL_NAMES[m] || ""))) return "xiaomi";
  if (/^(roborock|rockrobo)\./.test(m)) return "roborock";
  if (/^(deebot|ecovacs)\b/.test(m)) return "ecovacs";
  if (VM_DYSON_MODELS.has(m)) return "dyson";
  if (vmIrobotName(m)) return "irobot";
  if (Object.hasOwn(VM_EUFY_NAMES, vmEufyCode(m))) return "eufy";
  if (Object.hasOwn(VM_NARWAL_NAMES, m)) return "narwal";
  return /^dreame\./.test(m) ? "dreame" : null;
};
// Valetudo names a model « <manufacturer> <model> » (« Roborock S5 », « Dreame L10S Ultra »). Its robot implementations
// give the model id of each name: the Xiaomi robots built by Dreame are « Dreame 1C », « Dreame X10+ »…, the first
// Xiaomi robot « Roborock V1 », the MOVA robots « Dreame MOVA Z500 ». Lower-case name → model id.
export const VM_VALETUDO_MODELS = {
  "dreame 1c": "dreame.vacuum.mc1808",
  "dreame 1t": "dreame.vacuum.p2041",
  "dreame p2148": "dreame.vacuum.p2148o",
  "dreame p2149": "dreame.vacuum.p2149o",
  "dreame p2150": "dreame.vacuum.p2150a",
  "dreame s10+": "dreame.vacuum.r2211o",
  "dreame x10+": "dreame.vacuum.p2114a",
  "dreame d9 pro+": "dreame.vacuum.p2187",
  "roborock v1": "rockrobo.vacuum.v1",
  "roborock m1s": "roborock.vacuum.m1s",
  "roborock s6 maxv": "roborock.vacuum.a10",
  "viomi v7": "viomi.vacuum.v7",
  "viomi v8": "viomi.vacuum.v8",
};
// The model id of a Valetudo model name: the one above, else the one of the table with that name and that brand, so that
// the picture follows it; an unknown model keeps its name.
export const vmValetudoModel = (model) => {
  const m = String(model || "").trim();
  if (Object.hasOwn(VM_VALETUDO_MODELS, m.toLowerCase())) return VM_VALETUDO_MODELS[m.toLowerCase()];
  const [brand, ...rest] = m.toLowerCase().split(/\s+/);
  const id = Object.keys(VM_MODEL_NAMES).find((k) => VM_MODEL_NAMES[k].toLowerCase() === rest.join(" ") && vmBrandOf(k) === brand);
  return id || m;
};
// Roborock models offered by the `model` option (the model id as value, as in ha-vacuum-card's `image` option), one
// per commercial name, sorted by name.
export const VM_ROBOROCK_MODELS = Object.entries(VM_MODEL_NAMES)
  .filter(([value, name], i, all) => vmBrandOf(value) === 'roborock' && all.findIndex(([, n]) => n === name) === i)
  .map(([value, name]) => ({ value, label: `Roborock ${name}` }))
  .sort((a, b) => a.label.localeCompare(b.label, 'en', { numeric: true }));
// Dreame models offered by the `model` option (Dreame Vacuum), one per commercial name, sorted by name; the Mi / Xiaomi /
// Mijia robots Dreame builds are not offered (their brand is Xiaomi), they are drawn from their model all the same.
export const VM_DREAME_MODELS = Object.entries(VM_MODEL_NAMES)
  .filter(([value, name], i, all) => vmBrandOf(value) === 'dreame' && all.findIndex(([, n]) => n === name) === i)
  .map(([value, name]) => ({ value, label: `Dreame ${name}` }))
  .sort((a, b) => a.label.localeCompare(b.label, 'en', { numeric: true }));
// Eufy models offered by the `model` option (Eufy Clean), by product code, one per commercial name, sorted by name.
export const VM_EUFY_MODELS = Object.entries(VM_EUFY_NAMES)
  .filter(([, name], i, all) => all.findIndex(([, n]) => n === name) === i)
  .map(([value, name]) => ({ value, label: `Eufy ${name}` }))
  .sort((a, b) => a.label.localeCompare(b.label, 'en', { numeric: true }));
// Narwal and Ecovacs models offered by the `model` option, by the name their integration gives.
export const VM_NARWAL_MODELS = Object.entries(VM_NARWAL_NAMES).map(([value, name]) => ({ value, label: `Narwal ${name}` }));
export const VM_ECOVACS_MODELS = Object.entries(VM_MODEL_NAMES)
  .filter(([value]) => vmBrandOf(value) === 'ecovacs')
  .map(([value, name]) => ({ value, label: `Ecovacs ${name}` }));
// iRobot models offered by the visual editor, by SKU (the European ones); any iRobot SKU works in YAML.
export const VM_IROBOT_MODELS = VM_IROBOT_SKUS.map((value) => ({ value, label: `iRobot ${vmIrobotName(value)}` })).sort((a, b) =>
  a.label.localeCompare(b.label, "en", { numeric: true })
);
// Integrations of iRobot robots, whatever the model they report: the core one, Roomba+, the Braava 240 over Bluetooth.
export const VM_IROBOT_PLATFORMS = new Set(["roomba", "roomba_plus", "braava_240_ble"]);
// Device of a chosen model, drawn like an automatic picture (without the dock the integration reports).
export const vmModelDevice = (model) => ({ kind: 'robot', model, dock: {} });
// Name the picture is drawn from: the device name and the commercial name of its model.
export const vmModelName = (dev) => {
  const m = String(dev.model || "").toLowerCase();
  return [dev.rawName || dev.name, VM_MODEL_NAMES[m] || vmIrobotName(m)].filter(Boolean).join(" ");
};
// Automatic picture: Saros robots, the E / C1 series and the Mi Essential / 1C have no LiDAR turret, the Q series
// (Q5…Q10, Qrevo), the Mi / Xiaomi and the Dreame robots are white, the dock is drawn when the integration reports one (or the
// model name implies it: Ultra, Plus / +, Saros, Qrevo, Omni, Self-Cleaning, G10 / G30). The map is for robots: wet-dry vacuums (Dyad, F25) are not drawn.
export const vmAutoSvg = (dev, activity = null, white = undefined) => {
  const name = vmModelName(dev);
  if (dev.kind !== "robot") return null;
  if (vmBrandOf(dev.model) === "narwal" || dev.platform === "narwal") return vmNarwalPicture(VM_NARWAL_NAMES[String(dev.model || "").toLowerCase()] || name, activity);
  // The model names it, else the device (a robot of no table).
  if (vmBrandOf(dev.model) === "eufy" || dev.platform === "robovac_mqtt") return vmEufyPicture(VM_EUFY_NAMES[vmEufyCode(dev.model)] || name, activity, white);
  if (vmBrandOf(dev.model) === "dyson" || dev.platform === "dyson_local") return vmDysonSvg({ visnav: /vis nav/i.test(name), white, activity });
  if (vmBrandOf(dev.model) === "irobot" || VM_IROBOT_PLATFORMS.has(dev.platform)) {
    // braava_240_ble only sets up the Braava 240, whatever its device name.
    const b240 = dev.platform === "braava_240_ble";
    const braava = b240 || /braava|\bm6\b/i.test(name);
    return vmRoombaSvg({
      shape: braava ? "square" : /\bs9/i.test(name) ? "d" : "round",
      camera: /\bj\d/i.test(name),
      silver: white === undefined && /\b97[46]\b/.test(name),
      white: white ?? braava,
      base: /\+|clean base/i.test(name),
      combo: /combo/i.test(name),
      small: b240 || (braava && /\b240\b/.test(name)),
      activity,
    });
  }
  return vmRobotSvg({
    turret: !/saros|essential|\b(e\d|c1|1c)\b/i.test(name),
    white: white ?? (/\bq\s?(revo|\d)|\bmi robot/i.test(name) || (["xiaomi", "dreame", "ecovacs"].includes(vmBrandOf(dev.model)) || dev.platform === "ecovacs")),
    dock: Object.keys(dev.dock || {}).length > 0 || /ultra|plus|\+|saros|q\s?revo|omni|self-cleaning|\bg\d\d/i.test(name),
    activity,
  });
};
