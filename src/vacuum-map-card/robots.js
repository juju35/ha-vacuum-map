// Roborock pictures: drawn illustrations, picked from the device name (robot with or without LiDAR turret,
// with or without its dock, dark or white) or the wet-dry vacuum kind, and animated by what the device is doing
// (`activity`): vacuum, mop, vacmop (vacuum and mop), returning, washing (the mops), drying (the mops).
export const VM_ROBOT_COLORS = {
  dark: { top: "#3a3d42", side: "#1f2124", rim: "#55595f", lens: "#0e0f11" },
  white: { top: "#f4f4f2", side: "#cfd0cd", rim: "#e2e2df", lens: "#2a2c30" },
};
// Animations, shared by every picture. Pictures are <img>, so CSS animations run but no script does.
export const VM_ANIM_CSS = `
  .spin { transform-box: fill-box; transform-origin: center; animation: spin .5s linear infinite; }
  .sway { animation: sway 2.4s ease-in-out infinite alternate; }
  .home { animation: home 2.6s cubic-bezier(.3,.7,.4,1) infinite; }
  .tilt { transform-box: fill-box; transform-origin: 50% 100%; animation: tilt 1.6s ease-in-out infinite alternate; }
  .dust { animation: dust 1.2s ease-in infinite; } .drop { animation: drop 1.1s ease-in infinite; }
  .wet { animation: wet 1.6s ease-in-out infinite alternate; }
  .bub { transform-box: fill-box; transform-origin: center; animation: bub 1.8s ease-out infinite; }
  .heat { animation: heat 2.2s ease-out infinite; }
  .roll { animation: roll .4s linear infinite; }
  .evac { animation: evac 1.5s ease-in infinite; }
  .d1 { animation-delay: -.3s; } .d2 { animation-delay: -.6s; } .d3 { animation-delay: -.9s; } .d4 { animation-delay: -1.2s; }
  @keyframes spin { to { transform: rotate(360deg); } }
  @keyframes sway { from { transform: translateX(-6px); } to { transform: translateX(6px); } }
  @keyframes home { 0% { transform: translateX(-70px); opacity: 0; } 15% { opacity: 1; } 60%, 100% { transform: none; opacity: 1; } }
  @keyframes tilt { from { transform: rotate(-4deg); } to { transform: rotate(4deg); } }
  @keyframes dust { from { transform: translateY(14px); opacity: 0; } 30% { opacity: .9; } to { transform: translateY(-4px); opacity: 0; } }
  @keyframes drop { from { transform: translateY(-6px); opacity: 0; } 30% { opacity: 1; } to { transform: translateY(10px); opacity: 0; } }
  @keyframes wet { from { opacity: .25; } to { opacity: .6; } }
  @keyframes bub { from { transform: translateY(0) scale(.4); opacity: 0; } 25% { opacity: .9; } to { transform: translateY(-34px) scale(1.1); opacity: 0; } }
  @keyframes heat { from { transform: translateY(6px); opacity: 0; } 35% { opacity: .9; } to { transform: translateY(-30px); opacity: 0; } }
  @keyframes roll { to { stroke-dashoffset: -12; } }
  @keyframes evac { from { transform: translateY(0); opacity: 0; } 20% { opacity: .95; } 85% { opacity: .8; } to { transform: translateY(-78px); opacity: 0; } }
  @media (prefers-reduced-motion: reduce) { * { animation: none !important; } }`;
// Robot seen from the front, slightly from above: disc of radius r centred on (cx, cy).
export const vmRobotShape = (cx, cy, r, turret, col) => {
  const ry = r * 0.3, h = r * 0.2;
  let s = `<ellipse cx="${cx}" cy="${cy + h + ry * 0.35}" rx="${r * 0.98}" ry="${ry * 0.7}" opacity=".22"/>`;
  s += `<path d="M${cx - r} ${cy} v${h} a${r} ${ry} 0 0 0 ${2 * r} 0 v${-h} z" fill="${col.side}"/>`;
  s += `<ellipse cx="${cx}" cy="${cy}" rx="${r}" ry="${ry}" fill="${col.top}"/>`;
  s += `<ellipse cx="${cx}" cy="${cy}" rx="${r * 0.97}" ry="${ry * 0.93}" fill="none" stroke="${col.rim}" stroke-width="${r * 0.02}"/>`;
  s += `<rect x="${cx - r * 0.3}" y="${cy + h * 0.35}" width="${r * 0.6}" height="${h * 0.35}" rx="${h * 0.17}" fill="${col.lens}"/>`;
  if (turret) {
    const tr = r * 0.24, th = r * 0.17, ty = cy - ry * 0.25;
    s += `<path d="M${cx - tr} ${ty} v${-th} a${tr} ${tr * 0.3} 0 0 1 ${2 * tr} 0 v${th} a${tr} ${tr * 0.3} 0 0 1 ${-2 * tr} 0 z" fill="${col.side}"/>`;
    s += `<ellipse cx="${cx}" cy="${ty - th}" rx="${tr}" ry="${tr * 0.3}" fill="${col.top}"/>`;
    s += `<rect x="${cx - tr * 0.55}" y="${ty - th * 0.75}" width="${tr * 1.1}" height="${th * 0.4}" rx="${th * 0.2}" fill="${col.lens}"/>`;
  } else {
    s += `<circle cx="${cx + r * 0.55}" cy="${cy - ry * 0.25}" r="${r * 0.04}" fill="#e3212d"/>`;
  }
  return s;
};
// `box`: the bounding box of what is drawn (x0 y0 x1 y1), so that the illustrated header sizes the device by its
// drawing rather than by its viewBox margins, and sets it on the floor.
export const vmSvgDoc = (w, h, body, defs = "", anim = false, box = null) =>
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}"${box ? ` data-box="${box.join(" ")}"` : ""}>${anim ? `<style>${VM_ANIM_CSS}</style>` : ""}${defs ? `<defs>${defs}</defs>` : ""}${body}</svg>`;
// Side brush: three spokes turning, at (x, y).
export const vmBrush = (x, y, r) =>
  `<g class="spin"><circle cx="${x}" cy="${y}" r="${r}" fill="none"/>${[0, 120, 240]
    .map((a) => {
      const rad = (a * Math.PI) / 180;
      return `<line x1="${x}" y1="${y}" x2="${(x + r * Math.cos(rad)).toFixed(1)}" y2="${(y + r * 0.45 * Math.sin(rad)).toFixed(1)}" stroke="#8a8f96" stroke-width="1.6" stroke-linecap="round"/>`;
    })
    .join("")}</g>`;
// Rising bubbles (washing) or heat waves (drying) around (cx, y), spread over w.
export const vmBubbles = (cx, y, w) =>
  [-0.4, -0.15, 0.1, 0.35, 0.45]
    .map((f, i) => `<circle class="bub d${i % 5}" cx="${cx + f * w}" cy="${y - (i % 2) * 6}" r="${3.5 + (i % 3) * 1.5}" fill="#9fd3ff" stroke="#3f8fd4" stroke-width=".8"/>`)
    .join("");
export const vmHeat = (cx, y, w) =>
  [-0.3, 0, 0.3]
    .map(
      (f, i) =>
        `<path class="heat d${i + 1}" d="M${cx + f * w} ${y} q-4 -6 0 -12 q4 -6 0 -12" fill="none" stroke="#ff9f43" stroke-width="2.2" stroke-linecap="round"/>`
    )
    .join("");
// A robot drawn on the floor (160 × 104): swaying while it cleans, dust trailing behind when it vacuums, a wet trail
// and drops when it mops (activity vacuum / mop / vacmop; null: at rest, no animation).
export const vmOnFloor = (robot, activity, box = [8, 27, 152, 88]) => {
  const cleaning = ["vacuum", "mop", "vacmop"].includes(activity);
  const vac = activity === "vacuum" || activity === "vacmop";
  const mop = activity === "mop" || activity === "vacmop";
  let s = "";
  if (mop) s += `<ellipse class="wet" cx="80" cy="84" rx="78" ry="13" fill="#3f8fd4"/>`;
  s += `<g class="${cleaning ? "sway" : ""}">${robot}</g>`;
  if (vac) s += [56, 72, 88, 104].map((x, i) => `<circle class="dust d${i + 1}" cx="${x}" cy="94" r="2.6" fill="#c9ccd0"/>`).join("");
  if (mop) s += [40, 66, 94, 120].map((x, i) => `<path class="drop d${i + 1}" d="M${x} 88 q-3 4 0 6 q3 -2 0 -6z" fill="#3f8fd4"/>`).join("");
  return vmSvgDoc(160, 104, s, "", cleaning, box);
};
// Drawing of a dock / Clean Base with its robot: the same box for every brand, so that all the models with a base are
// drawn at the same size in the illustrated header.
export const VM_BASE_BOX = [14, 8, 146, 158];
// Robot alone or in front of its dock, animated by `activity`.
export const vmRobotSvg = ({ turret = true, white = false, dock = true, activity = null } = {}) => {
  const col = VM_ROBOT_COLORS[white ? "white" : "dark"];
  const cleaning = ["vacuum", "mop", "vacmop"].includes(activity);
  // Cleaning: the robot is out on the floor, drawn alone whatever its dock.
  if (!dock || cleaning) {
    const vac = activity === "vacuum" || activity === "vacmop";
    let robot = vmRobotShape(80, 50, 72, turret, col);
    if (vac) robot += vmBrush(26, 75, 10) + vmBrush(134, 75, 10);
    return vmOnFloor(robot, activity);
  }
  const [dTop, dBot, panel, seam] = white
    ? ["#fafaf8", "#d7d8d5", "#ecece9", "#c4c5c2"]
    : ["#b9bcc0", "#62666c", "#2b2e33", "#4a4e54"];
  const defs = `<linearGradient id="d" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${dTop}"/><stop offset="1" stop-color="${dBot}"/></linearGradient>`;
  let s = `<ellipse cx="80" cy="152" rx="66" ry="6" opacity=".22"/>`;
  s += `<path d="M18 140 L30 126 H130 L142 140 Q142 146 136 146 H24 Q18 146 18 140 Z" fill="${white ? "#e6e6e3" : "#2b2e33"}"/>`;
  s += `<rect x="34" y="8" width="92" height="124" rx="10" fill="url(#d)"/>`;
  s += `<rect x="40" y="16" width="80" height="54" rx="6" fill="${panel}"/>`;
  s += `<line x1="80" y1="18" x2="80" y2="68" stroke="${seam}" stroke-width="1.5"/>`;
  s += `<rect x="40" y="76" width="80" height="4" rx="2" fill="${seam}"/>`;
  s += `<circle cx="112" cy="90" r="2" fill="${activity === "washing" ? "#2fa3ff" : activity === "drying" ? "#ff9f43" : "#43c463"}"/>`;
  s += `<g class="${activity === "returning" ? "home" : ""}">${vmRobotShape(80, 122, 52, turret, col)}</g>`;
  if (activity === "washing") s += vmBubbles(80, 112, 100);
  if (activity === "drying") s += vmHeat(80, 108, 100);
  return vmSvgDoc(160, 160, s, defs, !!activity, VM_BASE_BOX);
};
// Upright wet-dry vacuum: floor head, body with the two water tanks, handle. Cleaning: it rocks back and forth
// and its roller turns; washing / drying (self-cleaning on its base): bubbles / heat waves at the floor head.
// Dyson 360 robot (Eye, Heurist, Vis Nav): a tall, narrow drum on two tank tracks with the 360° camera on top
// (Vis Nav: wider and lower, purple band). Vacuuming: the robot sways, its tracks roll and dust is sucked in;
// returning: it slides in from the side (it has no dock station to draw).
export const vmDysonSvg = ({ visnav = false, white = false, activity = null } = {}) => {
  const cleaning = ["vacuum", "mop", "vacmop"].includes(activity);
  const [top, side, rim] = white ? ["#ececea", "#c4c5c2", "#d8d9d6"] : ["#55585e", "#33363b", "#6a6e75"];
  const band = visnav ? "#8a63c4" : "#4f7fd8";
  const w = visnav ? 44 : 34, cy = visnav ? 44 : 34, h = visnav ? 30 : 40, ry = w * 0.26;
  let r = `<ellipse cx="80" cy="${cy + h + ry + 4}" rx="${w + 22}" ry="7" opacity=".22"/>`;
  // Tracks, on both sides of the drum.
  for (const x of [80 - w - 14, 80 + w - 2]) {
    r += `<rect x="${x}" y="${cy + h - 18}" width="16" height="${ry * 2 + 20}" rx="7" fill="#1d1f22"/>`;
    r += `<line class="${cleaning ? "roll" : ""}" x1="${x + 8}" y1="${cy + h - 14}" x2="${x + 8}" y2="${cy + h + ry * 2 - 2}" stroke="#4a4e54" stroke-width="3" stroke-dasharray="3 3"/>`;
  }
  r += `<path d="M${80 - w} ${cy} v${h} a${w} ${ry} 0 0 0 ${2 * w} 0 v${-h} z" fill="${side}"/>`;
  r += `<path d="M${80 - w} ${cy + h * 0.55} v${h * 0.16} a${w} ${ry} 0 0 0 ${2 * w} 0 v${-h * 0.16} a${w} ${ry} 0 0 1 ${-2 * w} 0 z" fill="${band}"/>`;
  r += `<ellipse cx="80" cy="${cy}" rx="${w}" ry="${ry}" fill="${top}"/>`;
  r += `<ellipse cx="80" cy="${cy}" rx="${w * 0.96}" ry="${ry * 0.92}" fill="none" stroke="${rim}" stroke-width="1"/>`;
  // 360° camera: a short glass cylinder with its dark lens ring.
  const cw = w * 0.36, ch = 9, ct = cy - ry * 0.15;
  r += `<path d="M${80 - cw} ${ct} v${-ch} a${cw} ${cw * 0.3} 0 0 1 ${2 * cw} 0 v${ch} a${cw} ${cw * 0.3} 0 0 1 ${-2 * cw} 0 z" fill="#0e0f11"/>`;
  r += `<ellipse cx="80" cy="${ct - ch}" rx="${cw}" ry="${cw * 0.3}" fill="${side}"/>`;
  r += `<path d="M${80 - cw * 0.7} ${ct - ch * 0.45} h${cw * 1.4}" stroke="#6fa8ff" stroke-width="1.6" opacity=".8"/>`;
  let s = `<g class="${cleaning ? "sway" : activity === "returning" ? "home" : ""}">${r}</g>`;
  if (cleaning) s += [62, 74, 86, 98].map((x, i) => `<circle class="dust d${i + 1}" cx="${x}" cy="98" r="2.6" fill="#c9ccd0"/>`).join("");
  return vmSvgDoc(160, 104, s, "", cleaning || activity === "returning", visnav ? [14, 28, 146, 99] : [24, 20, 136, 94]);
};
// iRobot: Roomba (round, no LiDAR turret, its CLEAN button with a light ring on top and a single side brush; the
// s series D-shaped, the j series with a front camera, the 974 / 976 with a silver faceplate) or Braava jet (a rounded square mopping robot with its water
// tank), alone or in front of a slim Clean Base (the "+" models). Vacuuming: the robot sways, its side brush spins and
// dust trails behind; mopping (Braava, Combo): wet trail and spray; returning: it slides in front of its base;
// emptying (Clean Base): dust rises up the base's duct.
export const vmRoombaShape = (cx, cy, r, col, { shape = "round", camera = false, silver = false, ring = "#bfe9ff" } = {}) => {
  const ry = r * 0.3, h = r * 0.2;
  // 974 / 976: the dark body of the 900 series under a silver faceplate.
  if (silver) col = { ...col, top: "#a8adb3", rim: "#6f757c" };
  let s = `<ellipse cx="${cx}" cy="${cy + h + ry * 0.35}" rx="${r * 0.98}" ry="${ry * 0.7}" opacity=".22"/>`;
  if (shape === "square") {
    // Braava jet: a rounded square seen from above (deeper than a disc), its CLEAN button in the middle of the
    // lid, the spray nozzle on the front and the cleaning pad under it.
    const w = r * 0.86, d = r * 0.46;
    s = `<ellipse cx="${cx}" cy="${cy + d + h * 0.9}" rx="${w * 1.05}" ry="${ry * 0.6}" opacity=".22"/>`;
    s += `<rect x="${cx - w * 1.02}" y="${cy + d - h * 0.2}" width="${w * 2.04}" height="${h * 1.35}" rx="${h * 0.5}" fill="#9fd3ff" opacity=".85"/>`;
    s += `<rect x="${cx - w}" y="${cy - d}" width="${2 * w}" height="${2 * d + h}" rx="${d * 0.45}" fill="${col.side}"/>`;
    s += `<rect x="${cx - w}" y="${cy - d}" width="${2 * w}" height="${2 * d}" rx="${d * 0.45}" fill="${col.top}"/>`;
    s += `<rect x="${cx - w * 0.92}" y="${cy - d * 0.92}" width="${w * 1.84}" height="${d * 1.84}" rx="${d * 0.4}" fill="none" stroke="${col.rim}" stroke-width="${r * 0.02}"/>`;
    s += `<rect x="${cx - w * 0.35}" y="${cy - d * 0.72}" width="${w * 0.7}" height="${d * 0.16}" rx="${d * 0.08}" fill="${col.side}"/>`;
    s += `<ellipse cx="${cx}" cy="${cy + d * 0.1}" rx="${r * 0.15}" ry="${r * 0.11}" fill="none" stroke="${ring}" stroke-width="${r * 0.03}" opacity=".9"/>`;
    s += `<ellipse cx="${cx}" cy="${cy + d * 0.1}" rx="${r * 0.09}" ry="${r * 0.065}" fill="#8a8f96"/>`;
    s += `<rect x="${cx - r * 0.09}" y="${cy + d + h * 0.32}" width="${r * 0.18}" height="${h * 0.38}" rx="${h * 0.19}" fill="${col.lens}"/>`;
    return s;
  }
  if (shape === "d") {
    // s series: round back, flat front.
    const fy = cy + ry * 0.62;
    s += `<path d="M${cx - r} ${fy - ry * 0.25} v${h} q0 ${ry * 0.25} ${ry * 0.4} ${ry * 0.25} h${2 * r - ry * 0.8} q${ry * 0.4} 0 ${ry * 0.4} ${-ry * 0.25} v${-h} z" fill="${col.side}"/>`;
    s += `<path d="M${cx - r} ${fy - ry * 0.25} V${cy} A${r} ${ry} 0 0 1 ${cx + r} ${cy} V${fy - ry * 0.25} q0 ${ry * 0.25} ${-ry * 0.4} ${ry * 0.25} H${cx - r + ry * 0.4} q${-ry * 0.4} 0 ${-ry * 0.4} ${-ry * 0.25} z" fill="${col.top}"/>`;
    s += `<rect x="${cx - r * 0.5}" y="${fy + h * 0.3}" width="${r}" height="${h * 0.3}" rx="${h * 0.15}" fill="#b07a4e" opacity=".85"/>`;
  } else {
    s += `<path d="M${cx - r} ${cy} v${h} a${r} ${ry} 0 0 0 ${2 * r} 0 v${-h} z" fill="${col.side}"/>`;
    s += `<ellipse cx="${cx}" cy="${cy}" rx="${r}" ry="${ry}" fill="${col.top}"/>`;
    s += `<ellipse cx="${cx}" cy="${cy}" rx="${r * 0.66}" ry="${ry * 0.66}" fill="none" stroke="${col.rim}" stroke-width="${r * 0.025}"/>`;
  }
  // CLEAN button and its light ring.
  s += `<ellipse cx="${cx}" cy="${cy - ry * 0.05}" rx="${r * 0.22}" ry="${ry * 0.22}" fill="none" stroke="${ring}" stroke-width="${r * 0.03}" opacity=".9"/>`;
  s += `<ellipse cx="${cx}" cy="${cy - ry * 0.05}" rx="${r * 0.15}" ry="${ry * 0.15}" fill="${col.lens}"/>`;
  // j series: the front camera, on the bumper.
  if (camera) s += `<circle cx="${cx}" cy="${cy + ry + h * 0.5}" r="${h * 0.26}" fill="${col.lens}" stroke="#6fa8ff" stroke-width="${h * 0.07}"/>`;
  return s;
};
// Braava jet sizes (radius of vmRoombaShape), smaller than a Roomba (r 72, ≈ 34 cm): the m6 is ≈ 27 cm, the 240 ≈ 18 cm.
export const VM_BRAAVA_R = { m6: 46, small: 38 };
export const vmRoombaSvg = ({ shape = "round", camera = false, silver = false, white = false, base = false, combo = false, small = false, activity = null } = {}) => {
  const col = VM_ROBOT_COLORS[white ? "white" : "dark"];
  const braava = shape === "square";
  const cleaning = ["vacuum", "mop", "vacmop"].includes(activity);
  if (!base || cleaning) {
    // What it cleans comes from the robot: a Braava mops, a Combo vacuums and mops, a Roomba vacuums.
    const act = cleaning ? (braava ? "mop" : combo ? "vacmop" : "vacuum") : null;
    if (braava) {
      // Drawn in the Roomba's floor box (same scale in the illustrated header), smaller, at its right end, its
      // shadow on the floor line.
      const r = VM_BRAAVA_R[small ? "small" : "m6"];
      return vmOnFloor(vmRoombaShape(150 - r * 0.88, 88 - r * 0.82, r, col, { shape }), act);
    }
    let robot = vmRoombaShape(80, 50, 72, col, { shape, camera, silver });
    if (act === "vacuum" || act === "vacmop") robot += vmBrush(128, 76, 11);
    return vmOnFloor(robot, act);
  }
  // Clean Base: a slim tower (wider for the Combo, its water tank on the side), the robot docked in front.
  const w = combo ? 64 : 50, x = 80 - w / 2;
  const [body, edge, lid, duct] = white ? ["#f2f2f0", "#cfd0cd", "#e3e3e0", "#c4c5c2"] : ["#363a40", "#4a4e54", "#464a51", "#1d1f22"];
  let s = `<ellipse cx="80" cy="152" rx="66" ry="6" opacity=".22"/>`;
  s += `<path d="M18 140 L30 128 H130 L142 140 Q142 146 136 146 H24 Q18 146 18 140 Z" fill="${white ? "#e6e6e3" : "#2b2e33"}"/>`;
  s += `<rect x="${x}" y="10" width="${w}" height="122" rx="9" fill="${body}" stroke="${edge}" stroke-width="1.5"/>`;
  s += `<rect x="${x + 4}" y="14" width="${w - 8}" height="20" rx="6" fill="${lid}"/>`;
  // Evacuation duct up the front of the base.
  s += `<rect x="74" y="40" width="12" height="80" rx="6" fill="${duct}" opacity=".9"/>`;
  if (combo) s += `<rect x="${x + w - 15}" y="48" width="8" height="46" rx="4" fill="#7cc4f2" opacity=".7"/>`;
  s += `<circle cx="80" cy="26" r="2.2" fill="${activity === "emptying" ? "#2fa3ff" : "#64a70b"}"/>`;
  if (activity === "emptying") s += [0, 1, 2, 3, 4].map((i) => `<circle class="evac d${i}" cx="${78 + (i % 3) * 2}" cy="116" r="${2 + (i % 2) * 0.8}" fill="#c9ccd0"/>`).join("");
  s += `<g class="${activity === "returning" ? "home" : ""}">${vmRoombaShape(80, 122, 52, col, { shape, camera, silver })}</g>`;
  return vmSvgDoc(160, 160, s, "", activity === "returning" || activity === "emptying", VM_BASE_BOX);
};
export const vmWetdrySvg = ({ white = true, activity = null } = {}) => {
  const [body, edge, accent] = white ? ["#f2f2f0", "#c9cac7", "#3a3d42"] : ["#4a4e54", "#26282c", "#9aa0a6"];
  const cleaning = ["vacuum", "mop", "vacmop"].includes(activity);
  let s = `<ellipse cx="50" cy="194" rx="40" ry="4" opacity=".22"/>`;
  let v = `<path d="M12 178 Q12 168 22 168 H78 Q88 168 88 178 V186 Q88 192 82 192 H18 Q12 192 12 186 Z" fill="${body}" stroke="${edge}" stroke-width="1.5"/>`;
  v += `<rect x="16" y="182" width="68" height="6" rx="3" fill="#3f8fd4" opacity=".7"/>`;
  if (cleaning) v += `<line class="roll" x1="18" y1="185" x2="82" y2="185" stroke="#d6ecff" stroke-width="2" stroke-dasharray="4 8"/>`;
  v += `<rect x="30" y="70" width="40" height="104" rx="14" fill="${body}" stroke="${edge}" stroke-width="1.5"/>`;
  v += `<rect x="35" y="80" width="30" height="34" rx="6" fill="#9fc6e6" opacity=".75"/>`;
  v += `<rect x="35" y="120" width="30" height="40" rx="6" fill="#8a8f96" opacity=".55"/>`;
  v += `<rect x="47" y="14" width="6" height="58" rx="3" fill="${accent}"/>`;
  v += `<path d="M38 6 Q50 -2 62 6 L60 22 Q50 18 40 22 Z" fill="${accent}"/>`;
  v += `<rect x="45" y="26" width="10" height="12" rx="2" fill="#2fa3ff" opacity=".85"/>`;
  s += cleaning ? `<g class="tilt">${v}</g>` : v;
  if (activity === "washing") s += vmBubbles(50, 176, 70);
  if (activity === "drying") s += vmHeat(50, 168, 60);
  return vmSvgDoc(100, 200, s, "", !!activity, [10, 2, 90, 198]);
};
