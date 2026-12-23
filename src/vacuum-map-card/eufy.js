// Eufy (jeppesens/eufy-clean, `robovac_mqtt`): the models and their pictures, the same as in ha-vacuum-card.
import { VM_BASE_BOX, VM_ROBOT_COLORS, vmBrush, vmDiscShape, vmOnFloor, vmSvgDoc, vmTurretShape } from "./robots.js";

// Product code, as the integration reports the model (lower case) → commercial name: the integration's table, then the
// robots it reads without naming them (Omni C28, E25, E28, E35, S2; codes of eufy's user guides).
export const VM_EUFY_NAMES = {
  t1250: "RoboVac 35C",
  t2103: "RoboVac 11C",
  t2117: "RoboVac 35C",
  t2118: "RoboVac 30C",
  t2119: "RoboVac 11S",
  t2120: "RoboVac 15C MAX",
  t2123: "RoboVac 25C",
  t2128: "RoboVac 15C MAX",
  t2130: "RoboVac 30C MAX",
  t2132: "RoboVac 25C",
  t2150: "RoboVac G10 Hybrid",
  t2181: "RoboVac LR30 Hybrid+",
  t2182: "RoboVac LR35 Hybrid+",
  t2190: "RoboVac L70 Hybrid",
  t2192: "RoboVac LR20",
  t2193: "RoboVac LR30 Hybrid",
  t2194: "RoboVac LR35 Hybrid",
  t2210: "RoboVac G50",
  t2250: "RoboVac G30",
  t2251: "RoboVac G30",
  t2252: "RoboVac G30 Verge",
  t2253: "RoboVac G30 Hybrid",
  t2254: "RoboVac G35",
  t2255: "RoboVac G40",
  t2256: "RoboVac G40 Hybrid",
  t2257: "RoboVac G20",
  t2258: "RoboVac G20 Hybrid",
  t2259: "RoboVac G32",
  t2261: "RoboVac X8 Hybrid",
  t2262: "RoboVac X8",
  t2266: "RoboVac X8 Pro",
  t2267: "RoboVac L60",
  t2268: "RoboVac L60 Hybrid",
  t2270: "RoboVac G35+",
  t2272: "RoboVac G30+ SES",
  t2273: "RoboVac G40 Hybrid+",
  t2276: "RoboVac X8 Pro SES",
  t2277: "RoboVac L60 SES",
  t2278: "RoboVac L60 Hybrid SES",
  t2280: "Omni C20",
  t2292: "Auto-Empty C10",
  t2320: "X9 Pro",
  t2351: "X10 Pro Omni",
  t2080: "Omni S1",
  t2080a: "Omni S1 Pro",
  t211a: "Omni C28",
  t2353: "Omni E25",
  t2352: "Omni E28",
  t210m: "Omni E35",
  t2081: "Omni S2",
};
// The code of the table for a reported model: itself, or its first characters (a full product code, « T2352V11 »); a
// model of no table is kept as it is.
export const vmEufyCode = (model) => {
  const m = String(model || "").trim().toLowerCase();
  return [m, m.slice(0, 6), m.slice(0, 5)].find((k) => Object.hasOwn(VM_EUFY_NAMES, k)) || model;
};
// What a model looks like and its station, from its commercial name (or the device name of a model of no
// table; null when it names no known model).
//   body: glass (11S, the C series, G10: a slim disc under a glass lid, its button in the middle), gyro (G series: a
//         slim disc, a button and a grille at the back), flat (C10, C20: a slim disc, a laser in the bumper), lidar
//         (a turret), twin (X8: a turret and its two turbines), square (S1, S2: squared, no turret)
//   mop:  cloth (Hybrid), pads (two round ones), roller
//   base: tower (auto-empty tower of the + / SES), bin (the low one of the L60 SES and C10), wash (X9 Pro: the tanks,
//         no bin emptying), omni_c20, omni_x10, omni_c28, omni_e25, omni_e28 (with its portable cleaner), omni_e35, omni_s
export const vmEufyLook = (name) => {
  const n = String(name || "");
  const known = /\b(\d\d[SC]|[GLXCES]\d+|LR\d+)(?![a-z0-9])/i.exec(n)?.[1].toUpperCase();
  if (!known) return null;
  const hybrid = /hybrid/i.test(n);
  const body = /^\d\d|^G10$/.test(known) ? "glass" : /^G/.test(known) ? "gyro" : /^C[12]0$/.test(known) ? "flat" : /^S/.test(known) ? "square" : known === "X8" ? "twin" : "lidar";
  const mop = hybrid ? "cloth" : /^(C20|X9|X10)$/.test(known) ? "pads" : /^(C28|E\d+|S\d)$/.test(known) ? "roller" : null;
  const omni = { C20: "omni_c20", X10: "omni_x10", C28: "omni_c28", E25: "omni_e25", E28: "omni_e28", E35: "omni_e35", S1: "omni_s", S2: "omni_s" };
  const base = omni[known] || (known === "X9" ? "wash" : known === "C10" || /^L60$/.test(known) && /\bSES\b/i.test(n) ? "bin" : /\+|\bSES\b/i.test(n) ? "tower" : null);
  // The C series talks to the Wi-Fi, the MAX has a second ring.
  return { body, mop, base, ring: /\bmax\b/i.test(n) ? "max" : /^\d\dC$/.test(known) ? "wifi" : null };
};
// ----- Pictures ------------------------------------------------------------
export const VM_EUFY_BLUE = "#2f9fd6";
const vmEufyEllipse = (cx, cy, rx, ry, attrs) => `<ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" ${attrs}/>`;
const vmEufyBox = (x, y, w, h, r, attrs) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" ${attrs}/>`;
export const vmEufyShape = (cx, cy, r, { body = "lidar", mop = null, ring = null } = {}, { mopping = false, white = false } = {}) => {
  const col = VM_ROBOT_COLORS[white ? "white" : "dark"];
  const ry = r * 0.3, h = r * 0.2;
  const line = white ? "#b9bcbe" : "#6a6e75";
  let s = "";
  // Under the skirt, at the front: the mopping cloth on its plate, or the two pads, spinning while they mop.
  if (mop === "cloth") s += `<path d="M${cx - r * 0.66} ${cy + h + ry * 0.55} Q${cx} ${cy + h + ry * 2.1} ${cx + r * 0.66} ${cy + h + ry * 0.55} z" fill="#9fd3ff" stroke="#5fa3d0" stroke-width="${r * 0.015}"/>`;
  if (mop === "pads")
    for (const dx of [-0.42, 0.42]) {
      const px = cx + dx * r, py = cy + h + ry * 0.78;
      s += `<g class="${mopping ? "spin" : ""}">${vmEufyEllipse(px, py, r * 0.38, ry * 0.46, `fill="#b9dff2" stroke="#7fb9d8" stroke-width="${r * 0.015}"`)}<line x1="${px - r * 0.24}" y1="${py}" x2="${px + r * 0.24}" y2="${py}" stroke="#e8f5fc" stroke-width="${r * 0.03}" stroke-linecap="round"/></g>`;
    }
  if (body === "square") {
    // S1, S1 Pro, S2: squared with round corners, the laser and the cameras in one window across the bumper, the clean
    // water tank showing through the lid.
    const w = r * 0.94, d = ry * 0.95, k = r * 0.3;
    s += vmEufyEllipse(cx, cy + d + h * 0.9, w * 1.04, ry * 0.5, 'opacity=".22"');
    s += `<path d="M${cx - w} ${cy + d * 0.5} v${h} q0 ${d * 0.5} ${k} ${d * 0.5} h${2 * (w - k)} q${k} 0 ${k} ${-d * 0.5} v${-h} z" fill="${col.side}"/>`;
    const lid = (f) => {
      const W = w * f, D = d * f, K = k * f;
      return `M${cx - W * 0.86 + K} ${cy - D} h${2 * (W * 0.86 - K)} q${K} 0 ${K * 1.1} ${D * 0.45} L${cx + W} ${cy + D * 0.5} q0 ${D * 0.5} ${-K} ${D * 0.5} h${-2 * (W - K)} q${-K} 0 ${-K} ${-D * 0.5} L${cx - W * 0.86 - K * 0.1} ${cy - D * 0.55} q${K * 0.1} ${-D * 0.45} ${K * 1.1} ${-D * 0.45} z`;
    };
    s += `<path d="${lid(1)}" fill="${col.top}"/><path d="${lid(0.93)}" fill="none" stroke="${col.rim}" stroke-width="${r * 0.02}"/>`;
    s += vmEufyBox(cx - w * 0.5, cy - d * 0.62, w, d * 0.5, d * 0.2, `fill="#7cc4f2" opacity="${white ? 0.75 : 0.5}"`);
    s += vmEufyEllipse(cx, cy + d * 0.38, r * 0.1, ry * 0.13, `fill="none" stroke="${VM_EUFY_BLUE}" stroke-width="${r * 0.025}"`);
    s += vmEufyBox(cx - w * 0.62, cy + d + h * 0.02, w * 1.24, h * 0.5, h * 0.2, `fill="${col.lens}"`);
    for (const dx of [-0.2, 0.2]) s += `<circle cx="${cx + dx * w}" cy="${cy + d + h * 0.27}" r="${h * 0.13}" fill="#6fa8ff"/>`;
  } else {
    s += vmDiscShape(cx, cy, r, col);
    if (body === "glass") {
      // Tempered glass lid: its reflection, the button in its ring; a second ring (MAX), the Wi-Fi light (C series).
      s += vmEufyEllipse(cx, cy, r * 0.84, ry * 0.82, `fill="${white ? "#fdfdfc" : "#26282c"}"`);
      s += `<path d="M${cx - r * 0.72} ${cy - ry * 0.1} Q${cx - r * 0.5} ${cy - ry * 0.68} ${cx - r * 0.05} ${cy - ry * 0.72} L${cx - r * 0.3} ${cy - ry * 0.1} z" fill="#fff" opacity="${white ? 0.9 : 0.12}"/>`;
      if (ring === "max") s += vmEufyEllipse(cx, cy, r * 0.32, ry * 0.32, `fill="none" stroke="${line}" stroke-width="${r * 0.018}"`);
      s += vmEufyEllipse(cx, cy, r * 0.2, ry * 0.2, `fill="none" stroke="${VM_EUFY_BLUE}" stroke-width="${r * 0.03}"`);
      s += vmEufyEllipse(cx, cy, r * 0.12, ry * 0.12, `fill="${line}"`);
      if (ring) s += vmEufyEllipse(cx, cy + ry * 0.52, r * 0.035, ry * 0.05, `fill="${VM_EUFY_BLUE}"`);
    } else if (body === "gyro") {
      // G series: a matte lid split by a glossy band, the button on it, the exhaust grille behind.
      s += `<path d="M${cx - r * 0.93} ${cy + ry * 0.2} A${r} ${ry} 0 0 0 ${cx + r * 0.93} ${cy + ry * 0.2} Q${cx} ${cy + ry * 0.55} ${cx - r * 0.93} ${cy + ry * 0.2} z" fill="${col.side}"/>`;
      s += vmEufyEllipse(cx, cy + ry * 0.1, r * 0.13, ry * 0.15, `fill="${col.lens}" stroke="${VM_EUFY_BLUE}" stroke-width="${r * 0.025}"`);
      for (const dy of [-0.62, -0.5, -0.38]) s += `<line x1="${cx - r * 0.3}" y1="${cy + ry * dy}" x2="${cx + r * 0.3}" y2="${cy + ry * dy}" stroke="${line}" stroke-width="${r * 0.018}" stroke-linecap="round"/>`;
    } else if (body === "flat") {
      // C10, C20: a bare slim lid, its two buttons, the laser window across the bumper.
      s += vmEufyEllipse(cx, cy, r * 0.7, ry * 0.68, `fill="none" stroke="${col.rim}" stroke-width="${r * 0.02}"`);
      for (const dx of [-0.13, 0.13]) s += vmEufyEllipse(cx + dx * r, cy + ry * 0.42, r * 0.07, ry * 0.09, `fill="${dx < 0 ? VM_EUFY_BLUE : line}"`);
      s += vmEufyBox(cx - r * 0.2, cy + ry + h * 0.05, r * 0.4, h * 0.5, h * 0.2, `fill="${col.lens}" stroke="${VM_EUFY_BLUE}" stroke-width="${r * 0.012}"`);
    } else {
      // A turret; the X8 has its two turbines on either side of it.
      if (body === "twin")
        for (const dx of [-0.52, 0.52]) s += vmEufyEllipse(cx + dx * r, cy - ry * 0.05, r * 0.17, ry * 0.2, `fill="${col.side}" stroke="${line}" stroke-width="${r * 0.02}"`) + vmEufyEllipse(cx + dx * r, cy - ry * 0.05, r * 0.07, ry * 0.08, `fill="${line}"`);
      s += vmEufyBox(cx - r * 0.3, cy + h * 0.35, r * 0.6, h * 0.35, h * 0.17, `fill="${col.lens}"`);
      s += vmEufyEllipse(cx, cy + ry * 0.55, r * 0.07, ry * 0.09, `fill="${VM_EUFY_BLUE}"`);
      s += vmTurretShape(cx, cy - ry * 0.25, r * 0.23, r * 0.17, white ? col : { ...col, side: "#2a2d31", top: "#6a6e75" });
    }
  }
  // HydroJet roller: the drum under the front, turning while it mops.
  if (mop === "roller") {
    const y = cy + h + ry * (body === "square" ? 0.92 : 0.7);
    s += vmEufyBox(cx - r * 0.64, y, r * 1.28, h * 0.55, h * 0.27, 'fill="#8fc9ee"');
    s += `<line class="${mopping ? "roll" : ""}" x1="${cx - r * 0.58}" y1="${y + h * 0.27}" x2="${cx + r * 0.58}" y2="${y + h * 0.27}" stroke="#e3f2ff" stroke-width="${h * 0.18}" stroke-dasharray="4 8"/>`;
  }
  return s;
};
// The station behind the docked robot.
export const vmEufyBase = (base, white) => {
  const [body, edge, lid, seam] = white ? ["#f4f4f2", "#d0d1ce", "#e4e5e2", "#c0c2bf"] : ["#363a40", "#1f2226", "#464a51", "#5a5f66"];
  const wall = `fill="${body}" stroke="${edge}" stroke-width="1.5"`;
  const dot = (x, y) => `<circle cx="${x}" cy="${y}" r="2.4" fill="#43c463"/>`;
  // Clean water at the left, dirty at the right.
  const tanks = (x, y, w, h, gap = 4) => {
    const t = (w - gap) / 2;
    return (
      vmEufyBox(x, y, t, h, 5, `fill="#bfe1f7" stroke="${seam}"`) + vmEufyBox(x + 3, y + h * 0.35, t - 6, h * 0.65 - 3, 3, 'fill="#6fb6e8" opacity=".8"') +
      vmEufyBox(x + t + gap, y, t, h, 5, `fill="#cfc9bd" stroke="${seam}"`) + vmEufyBox(x + t + gap + 3, y + h * 0.65, t - 6, h * 0.35 - 3, 3, 'fill="#8a8273" opacity=".7"')
    );
  };
  switch (base) {
    case "tower":
      // + / SES of the G, LR and X8: a slim tower, its bag under the lid, the duct down its front.
      return vmEufyBox(54, 14, 52, 118, 12, wall) + vmEufyBox(59, 19, 42, 24, 7, `fill="${lid}"`) + vmEufyBox(75, 50, 10, 70, 5, `fill="${seam}"`) + dot(80, 31);
    case "bin":
      // L60 SES, C10: a low round-shouldered bin.
      return `<path d="M44 132 V66 Q44 44 66 44 H94 Q116 44 116 66 V132 z" ${wall}/>` + vmEufyBox(54, 52, 52, 14, 7, `fill="${lid}"`) + vmEufyBox(64, 74, 32, 26, 6, `fill="${seam}" opacity=".6"`) + dot(80, 59);
    case "wash":
      // X9 Pro Auto-Clean Station: the two tanks standing on a low base, nothing for the dust.
      return tanks(38, 34, 84, 50, 6) + vmEufyBox(38, 28, 84, 8, 4, `fill="${lid}"`) + vmEufyBox(32, 82, 96, 50, 10, wall) + dot(80, 92);
    case "omni_c20":
      // C20: a compact cube, the tanks side by side at the top, the bag door below.
      return vmEufyBox(38, 34, 84, 98, 12, wall) + tanks(44, 40, 72, 30) + vmEufyBox(46, 76, 68, 20, 6, `fill="${lid}"`) + dot(80, 86);
    case "omni_x10":
      // X10 Pro Omni: a wide square station, the tanks under a flat lid, a glossy band with the light.
      return vmEufyBox(28, 14, 104, 118, 10, wall) + vmEufyBox(28, 14, 104, 12, 6, `fill="${lid}"`) + tanks(36, 30, 88, 38) + vmEufyBox(36, 74, 88, 20, 5, `fill="${white ? "#d9dbd8" : "#1b1d20"}"`) + dot(80, 84);
    case "omni_c28":
      // C28: round shoulders, a tank on each side of the bag door.
      return `<path d="M32 132 V50 Q32 26 56 26 H104 Q128 26 128 50 V132 z" ${wall}/>` + tanks(39, 38, 82, 44, 34) + vmEufyBox(65, 38, 30, 44, 6, `fill="${lid}"`) + dot(80, 94);
    case "omni_e25":
    case "omni_e28":
    case "omni_e35": {
      // E series: the tanks behind a smoked front, under a round lid; the E28 carries its portable deep cleaner on top,
      // the E35 has a display.
      let s = "";
      if (base === "omni_e28") {
        s += `<path d="M60 22 Q60 11 80 11 Q100 11 100 22" fill="none" stroke="${seam}" stroke-width="5"/>`;
        s += vmEufyBox(40, 16, 80, 28, 9, `fill="${lid}" stroke="${edge}" stroke-width="1.2"`) + vmEufyBox(47, 22, 28, 16, 4, 'fill="#6fb6e8" opacity=".75"') + vmEufyBox(85, 22, 28, 16, 4, 'fill="#8a8273" opacity=".7"');
        s += `<path d="M120 24 q14 2 12 18 t-6 20" fill="none" stroke="${seam}" stroke-width="3.5" stroke-linecap="round"/>`;
      }
      const y = base === "omni_e28" ? 42 : base === "omni_e35" ? 16 : 26;
      s += vmEufyBox(30, y, 100, 132 - y, 16, wall) + vmEufyBox(37, y + 7, 86, 44, 10, `fill="${white ? "#cfd2d0" : "#17191c"}" opacity=".7"`) + tanks(42, y + 11, 76, 36);
      if (base === "omni_e35") return s + vmEufyBox(56, 74, 48, 18, 6, `fill="#101215" stroke="${seam}"`) + `<path d="M64 83 h16" stroke="${VM_EUFY_BLUE}" stroke-width="3" stroke-linecap="round"/>` + dot(94, 83);
      return s + dot(80, y + 58);
    }
    default:
      // S1, S1 Pro, S2: UniClean, a tall slim column, the control panel on top, the tanks one above the other.
      return (
        vmEufyBox(40, 6, 80, 126, 14, wall) + vmEufyBox(47, 11, 66, 13, 6, `fill="#101215"`) + `<path d="M56 17.5 h14" stroke="${VM_EUFY_BLUE}" stroke-width="2.6" stroke-linecap="round"/>` + dot(102, 17.5) +
        vmEufyBox(48, 30, 64, 28, 6, `fill="#bfe1f7" stroke="${seam}"`) + vmEufyBox(51, 39, 58, 16, 4, 'fill="#6fb6e8" opacity=".8"') +
        vmEufyBox(48, 62, 64, 28, 6, `fill="#cfc9bd" stroke="${seam}"`) + vmEufyBox(51, 78, 58, 9, 3, 'fill="#8a8273" opacity=".7"')
      );
  }
};
export const vmEufySvg = (look, { activity = null, white = false } = {}) => {
  const cleaning = ["vacuum", "mop", "vacmop"].includes(activity);
  // A robot without a mop only vacuums.
  const act = cleaning ? (look.mop ? activity : "vacuum") : activity;
  const shape = (cx, cy, r) => vmEufyShape(cx, cy, r, look, { white, mopping: act === "mop" || act === "vacmop" });
  if (!look.base || cleaning) {
    const r = 70, cy = 84 - r * 0.53;
    let robot = shape(80, cy, r);
    if (act === "vacuum" || act === "vacmop") robot += vmBrush(80 - r * 0.74, cy + r * 0.36, r * 0.15);
    return vmOnFloor(robot, cleaning ? act : null);
  }
  let s = vmEufyEllipse(80, 152, 66, 6, 'opacity=".22"');
  s += `<path d="M18 140 L30 128 H130 L142 140 Q142 146 136 146 H24 Q18 146 18 140 Z" fill="${white ? "#e6e6e3" : "#2b2e33"}"/>`;
  s += vmEufyBase(look.base, white);
  s += `<g class="${act === "returning" ? "home" : ""}">${shape(80, 123, 50)}</g>`;
  return vmSvgDoc(160, 160, s, "", !!act, VM_BASE_BOX);
};
// Picture of a model, from its commercial name: black, as eufy sells most of them, unless white is asked for.
export const vmEufyPicture = (name, activity = null, white = undefined) => vmEufySvg(vmEufyLook(name) || { body: "lidar", mop: null, base: /omni/i.test(name) ? "omni_x10" : null }, { activity, white: white === true });
