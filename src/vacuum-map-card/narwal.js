import { VM_BASE_BOX, vmBrush, vmDiscShape, vmOnFloor, vmSvgDoc, vmTurretShape } from "./robots.js";

// Narwal (sjmotew/NarwalIntegration): white robots with a LiDAR turret and the teal ring of the brand around it. The
// Flow / Flow 2 mop with a FlowWash track — a wide light-blue belt across the back, rolling while it mops; the Freo
// robots with two round mop pads under the skirt, spinning while they mop (the Freo 20 Edge swings its right pad out to
// the edge). Docked, each in front of its own station: the Flow's tall base with its two water tanks up top under a
// smoked lid (the Flow 2's with the ambient light strip along its foot), the Freo Z10 Ultra's tall station (dust bag
// door above the tanks), the Freo Z Ultra's in graphite, the Freo Z10 Pro / Turbo's mid-height one, the Freo 20's arched one,
// the Freo X10 Pro's low tank-only base, the JX's compact one. Returning: it slides in front of its station.
export const VM_NARWAL_COLORS = { top: "#f7f7f5", side: "#d2d4d2", rim: "#e5e6e3", lens: "#26292d" };
export const VM_NARWAL_TEAL = "#06a8bf";
export const vmNarwalShape = (cx, cy, r, { mop = "pads", mopping = false, edge = false } = {}) => {
  const col = VM_NARWAL_COLORS;
  const ry = r * 0.3, h = r * 0.2;
  let s = "";
  // Mop pads: two flat discs showing under the skirt (the Edge's right one swung out), spinning while it mops.
  if (mop === "pads") {
    const py = cy + h + ry * 0.78;
    for (const dx of [-0.42, edge ? 0.8 : 0.42]) {
      const px = cx + dx * r;
      s += `<g class="${mopping ? "spin" : ""}"><ellipse cx="${px}" cy="${py}" rx="${r * 0.38}" ry="${ry * 0.46}" fill="#b9dff2" stroke="#7fb9d8" stroke-width="${r * 0.015}"/>`;
      s += `<line x1="${px - r * 0.24}" y1="${py}" x2="${px + r * 0.24}" y2="${py}" stroke="#e8f5fc" stroke-width="${r * 0.03}" stroke-linecap="round"/></g>`;
    }
  }
  s += vmDiscShape(cx, cy, r, col);
  // FlowWash track: the wide belt across the back, its ribs rolling while it mops.
  if (mop === "track") {
    const y = cy + h + ry * 0.7;
    s += `<rect x="${cx - r * 0.72}" y="${y}" width="${r * 1.44}" height="${h * 0.62}" rx="${h * 0.31}" fill="#8fc9ee"/>`;
    s += `<line class="${mopping ? "roll" : ""}" x1="${cx - r * 0.66}" y1="${y + h * 0.31}" x2="${cx + r * 0.66}" y2="${y + h * 0.31}" stroke="#e3f2ff" stroke-width="${h * 0.2}" stroke-dasharray="3 9"/>`;
  }
  // Bumper sensor window.
  s += `<rect x="${cx - r * 0.36}" y="${cy + h * 0.32}" width="${r * 0.72}" height="${h * 0.34}" rx="${h * 0.17}" fill="${col.lens}"/>`;
  // The teal ring around the turret, the Narwal mark.
  s += `<ellipse cx="${cx}" cy="${cy - ry * 0.22}" rx="${r * 0.33}" ry="${ry * 0.36}" fill="none" stroke="${VM_NARWAL_TEAL}" stroke-width="${r * 0.035}"/>`;
  s += vmTurretShape(cx, cy - ry * 0.22, r * 0.21, r * 0.15, col);
  return s;
};
// Station kinds: flow, flow2, tall, tall_dark, mid, round, low, compact.
export const vmNarwalSvg = ({ mop = "pads", base = "mid", edge = false, activity = null } = {}) => {
  const cleaning = ["vacuum", "mop", "vacmop"].includes(activity);
  const shape = (cx, cy, r) => vmNarwalShape(cx, cy, r, { mop, edge, mopping: activity === "mop" || activity === "vacmop" });
  if (!base || cleaning) {
    const r = 70;
    const cy = 84 - r * 0.53;
    let robot = shape(80, cy, r);
    if (activity === "vacuum" || activity === "vacmop") robot += vmBrush(80 - r * 0.74, cy + r * 0.36, r * 0.15);
    return vmOnFloor(robot, activity);
  }
  const dark = base === "tall_dark";
  const [body, edgeC, lid, seam] = dark ? ["#4a4d52", "#2c2e32", "#2b2d31", "#6b6f75"] : ["#f6f6f4", "#d4d5d2", "#e7e8e5", "#c3c5c2"];
  const glass = "#3a3f46";
  const light = VM_NARWAL_TEAL;
  let s = `<ellipse cx="80" cy="152" rx="66" ry="6" opacity=".22"/>`;
  s += `<path d="M18 140 L30 128 H130 L142 140 Q142 146 136 146 H24 Q18 146 18 140 Z" fill="${dark ? "#3a3d42" : "#e6e6e3"}"/>`;
  const tanks = (x, y, w, hgt) =>
    `<rect x="${x}" y="${y}" width="${w / 2 - 3}" height="${hgt}" rx="5" fill="#bfe1f7" stroke="${seam}"/>` +
    `<rect x="${x + 3}" y="${y + hgt * 0.35}" width="${w / 2 - 9}" height="${hgt * 0.6}" rx="3" fill="#6fb6e8" opacity=".75"/>` +
    `<rect x="${x + w / 2 + 3}" y="${y}" width="${w / 2 - 3}" height="${hgt}" rx="5" fill="#cfc9bd" stroke="${seam}"/>` +
    `<rect x="${x + w / 2 + 6}" y="${y + hgt * 0.7}" width="${w / 2 - 9}" height="${hgt * 0.25}" rx="3" fill="#8a8273" opacity=".6"/>`;
  if (base === "flow" || base === "flow2") {
    // Flow: a tall rounded base, its two tanks under the smoked top lid, a dark front window with the status light.
    s += `<rect x="30" y="10" width="100" height="122" rx="14" fill="${body}" stroke="${edgeC}" stroke-width="1.5"/>`;
    s += `<rect x="36" y="16" width="88" height="40" rx="9" fill="${glass}" opacity=".28"/>`;
    s += tanks(40, 20, 80, 32);
    s += `<rect x="50" y="64" width="60" height="22" rx="11" fill="${glass}"/>`;
    s += `<circle cx="80" cy="75" r="3" fill="${light}"/>`;
    // Flow 2: the ambient light strip across the front, under the window.
    if (base === "flow2") s += `<rect x="40" y="94" width="80" height="4" rx="2" fill="${VM_NARWAL_TEAL}" opacity=".85"/>`;
  } else if (base === "tall" || base === "tall_dark") {
    // Freo Z10 Ultra / Z Ultra: a tall square station, its dust bag door on top, the two tanks behind the front below.
    s += `<rect x="30" y="6" width="100" height="126" rx="9" fill="${body}" stroke="${edgeC}" stroke-width="1.5"/>`;
    s += `<rect x="36" y="12" width="88" height="26" rx="6" fill="${lid}"/>`;
    s += `<rect x="64" y="22" width="32" height="6" rx="3" fill="${seam}"/>`;
    s += tanks(38, 44, 84, 44);
    s += `<circle cx="80" cy="96" r="2.6" fill="${light}"/>`;
  } else if (base === "mid") {
    // Freo Z10 Pro / Turbo, Freo 20: a mid-height station, the two tanks under a flat top lid, a rounded front.
    s += `<rect x="34" y="30" width="92" height="102" rx="16" fill="${body}" stroke="${edgeC}" stroke-width="1.5"/>`;
    s += `<rect x="40" y="36" width="80" height="12" rx="6" fill="${lid}"/>`;
    s += tanks(42, 52, 76, 36);
    s += `<circle cx="80" cy="96" r="2.4" fill="${light}"/>`;
  } else if (base === "round") {
    // Freo 20 / 20 Edge: a mid-height station with an arched top, the two tanks under it.
    s += `<path d="M34 132 V62 Q34 30 80 30 Q126 30 126 62 V132 Z" fill="${body}" stroke="${edgeC}" stroke-width="1.5"/>`;
    s += `<path d="M44 52 Q50 38 80 38 Q110 38 116 52 Z" fill="${lid}"/>`;
    s += tanks(42, 56, 76, 32);
    s += `<circle cx="80" cy="98" r="2.4" fill="${light}"/>`;
  } else if (base === "low") {
    // Freo X10 Pro: a low base holding only the water tanks (no bin emptying).
    s += `<rect x="34" y="54" width="92" height="78" rx="14" fill="${body}" stroke="${edgeC}" stroke-width="1.5"/>`;
    s += tanks(42, 60, 76, 30);
    s += `<circle cx="80" cy="100" r="2.4" fill="${light}"/>`;
  } else {
    // JX: a compact station, one wide tank window across its top.
    s += `<rect x="42" y="40" width="76" height="92" rx="14" fill="${body}" stroke="${edgeC}" stroke-width="1.5"/>`;
    s += `<rect x="48" y="46" width="64" height="30" rx="7" fill="#bfe1f7" stroke="${seam}"/>`;
    s += `<rect x="52" y="58" width="56" height="15" rx="4" fill="#6fb6e8" opacity=".75"/>`;
    s += `<circle cx="80" cy="90" r="2.4" fill="${light}"/>`;
  }
  const r = 50;
  s += `<g class="${activity === "returning" ? "home" : ""}">${shape(80, 148 - r * 0.5, r)}</g>`;
  return vmSvgDoc(160, 160, s, "", !!activity && !cleaning, VM_BASE_BOX);
};
// Narwal model ids, as the integration reports them (lower case) → commercial name. Too generic to name the brand on
// their own (« Flow 2 », « JX »): they count only on a Narwal platform, or in the model list.
export const VM_NARWAL_NAMES = {
  "flow (ax12)": "Flow",
  "flow 2": "Flow 2",
  "freo z10 ultra": "Freo Z10 Ultra",
  "freo z10 pro / turbo": "Freo Z10 Pro / Turbo",
  "freo x10 pro": "Freo X10 Pro",
  "freo z ultra (cx7)": "Freo Z Ultra",
  jx: "JX",
  "freo 20": "Freo 20",
  "freo 20 edge": "Freo 20 Edge",
};
// Picture of a Narwal model, from its commercial name (the device name when the model is not one of the table).
export const vmNarwalPicture = (name, activity = null) => {
  const n = String(name || "");
  const flow = /\bflow\b/i.test(n);
  const base = /\bflow 2\b/i.test(n)
    ? "flow2"
    : flow
      ? "flow"
      : /z ultra/i.test(n)
        ? "tall_dark"
        : /z10 ultra/i.test(n)
          ? "tall"
          : /x10/i.test(n)
            ? "low"
            : /\bjx\b/i.test(n)
              ? "compact"
              : /freo 20\b/i.test(n)
                ? "round"
                : "mid";
  return vmNarwalSvg({ mop: flow ? "track" : "pads", base, edge: /\bedge\b/i.test(n), activity });
};
