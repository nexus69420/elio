// A jointed illustrated person, waist up. Origin: the base of the neck. The head turns by sliding its features over a sphere.
const GESTURES = {
  rest: [[205, 520, 95, "fist"], [205, 520, 95, "fist"]],
  explain: [[150, 262, -104, "flat"], [132, 226, -112, "open"]],
  show: [[205, 500, 95, "fist"], [398, -170, -62, "point"]],
  reach: [[205, 500, 95, "fist"], [440, -70, -48, "flat"]],
  count: [[205, 480, 95, "fist"], [372, -150, -84, "two"]],
  chest: [[205, 500, 95, "fist"], [30, 235, 196, "flat"]],
  shrug: [[428, 90, -20, "flat"], [428, 90, -20, "flat"]],
  stop: [[205, 500, 95, "fist"], [350, -110, -84, "open"]],
  thumb: [[205, 500, 95, "fist"], [150, 215, 190, "thumb"]],
  think: [[60, 300, 190, "fist"], [78, 5, 236, "point"]],
  open: [[205, 520, 95, "fist"], [138, 262, -108, "open"]],
  both: [[158, 300, -104, "flat"], [150, 278, -104, "flat"]],
  wow: [[372, -140, -74, "open"], [372, -140, -74, "open"]],
};

function limb(x1, y1, r1, x2, y2, r2, fill, extra = "") {
  const a = Math.atan2(y2 - y1, x2 - x1), c = Math.cos(a + Math.PI / 2), s = Math.sin(a + Math.PI / 2);
  return P(`M${n1(x1 + c * r1)} ${n1(y1 + s * r1)}L${n1(x2 + c * r2)} ${n1(y2 + s * r2)}A${r2} ${r2} 0 0 0 ${n1(x2 - c * r2)} ${n1(y2 - s * r2)}L${n1(x1 - c * r1)} ${n1(y1 - s * r1)}A${r1} ${r1} 0 0 0 ${n1(x1 + c * r1)} ${n1(y1 + s * r1)}Z`, fill, extra);
}
/** Two-bone reach: where the elbow goes so the wrist lands on (x, y). */
function elbow(sx, sy, x, y, l1, l2, bend) {
  const dx = x - sx, dy = y - sy, d = clamp(Math.hypot(dx, dy), Math.abs(l1 - l2) + 4, l1 + l2 - 2), a = Math.atan2(dy, dx);
  const b = Math.acos(clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)) * bend;
  return [sx + Math.cos(a + b) * l1, sy + Math.sin(a + b) * l1, sx + Math.cos(a) * d, sy + Math.sin(a) * d];
}
function hand(pose, skin, shade) {
  const finger = (x, y, ang, len, w = 27) => { const r = ang * Math.PI / 180; return `M${x} ${y}L${n1(x + Math.cos(r) * len)} ${n1(y + Math.sin(r) * len)}|${w}`; };
  const draw = (list) => list.map((f) => { const [d, w] = f.split("|"); return L(d, shade, +w + 7) + L(d, skin, w); }).join("");
  const palm = R(-14, -40, 86, 80, shade, 34) + R(-10, -36, 78, 72, skin, 30);
  if (pose === "point") return draw([finger(50, -24, -3, 92)]) + palm + draw([finger(58, 2, 178, 22, 25), finger(56, 24, 178, 20, 23), finger(30, -30, 24, 34, 25)]);
  if (pose === "two") return draw([finger(50, -24, -12, 88), finger(52, -2, 9, 90)]) + palm + draw([finger(54, 24, 178, 20, 24), finger(26, 24, -28, 34, 25)]);
  if (pose === "fist") return palm + draw([finger(58, -24, 178, 20, 25), finger(61, -3, 178, 22, 25), finger(56, 18, 178, 20, 24), finger(22, -30, 30, 38, 26)]);
  if (pose === "thumb") return draw([finger(20, 26, 84, 66, 30)]) + palm + draw([finger(58, -24, 178, 20, 25), finger(61, -3, 178, 22, 25), finger(56, 18, 178, 20, 24)]);
  if (pose === "flat") return draw([finger(18, -24, -62, 56, 28)]) + palm + draw([finger(56, -22, -9, 62), finger(60, -4, -1, 70), finger(56, 13, 6, 62), finger(48, 27, 14, 46, 23)]);
  return draw([finger(16, -22, -78, 58, 29)]) + palm + draw([finger(54, -22, -24, 64), finger(60, -6, -7, 74), finger(58, 12, 10, 68), finger(48, 26, 30, 50, 24)]);
}
function arm(side, [x, y, ang, pose], look) {
  const sx = 212, sy = 124, [ex, ey, hx, hy] = elbow(sx, sy, x, y, 232, 216, y > 330 ? -0.6 : y > 150 || x < 200 ? -1 : 1);
  const r = ang * Math.PI / 180, cx = hx - Math.cos(r) * 4, cy = hy - Math.sin(r) * 4;
  const k = 0.32, mx = mix(ex, hx, k), my = mix(ey, hy, k);
  return G(side < 0 ? "scale(-1 1)" : "", limb(mx, my, 38, hx, hy, 30, look.shade) + limb(mx, my, 35, hx, hy, 27, look.skin)
    + G(at(cx, cy, 1, ang), hand(pose, look.skin, look.shade))
    + (look.long ? limb(ex, ey, 54, mix(ex, hx, 0.86), mix(ey, hy, 0.86), 42, look.topDark) + limb(ex, ey, 50, mix(ex, hx, 0.86), mix(ey, hy, 0.86), 38, look.top)
      + `<path d="M${n1(mix(ex, hx, 0.88))} ${n1(mix(ey, hy, 0.88))}L${n1(mix(ex, hx, 1.0))} ${n1(mix(ey, hy, 1.0))}" stroke="${look.cuff}" stroke-width="84"/>` : "")
    + limb(sx, sy, 62, ex, ey, 54, look.topDark) + limb(sx, sy, 58, ex, ey, 50, look.top) + O(sx - 12, sy - 14, 58, 56, look.top)
    + (look.long ? "" : limb(mix(sx, ex, 0.8), mix(sy, ey, 0.8), 52, ex, ey, 52, look.top) + limb(ex, ey, 55, mx, my, 48, look.top) + limb(mix(ex, hx, 0.24), mix(ey, hy, 0.24), 50, mx, my, 48, look.cuff))
    + L(`M${n1(mix(sx, ex, 0.25) - 26)} ${n1(mix(sy, ey, 0.25) + 34)}Q${n1(mix(sx, ex, 0.6) - 34)} ${n1(mix(sy, ey, 0.6) + 20)} ${n1(ex - 30)} ${n1(ey - 4)}`, look.topDark, 6, 'opacity=".5"'));
}

let UID = ""; // clip-path ids belong to one person at a time
function face(o, look) {
  const { yaw, pitch, lag, m, md, open, gx, gy } = o, a = yaw * 0.62, RR = 178;
  // a feature at x on the front of the face, `deep` further out than the skin
  const at3 = (x, deep = 1) => { const th = Math.asin(clamp(x / RR, -0.99, 0.99)); return [Math.sin(th + a) * RR * deep, clamp(Math.cos(th + a) / Math.cos(th), 0.25, 1.15)]; };
  const py = pitch * 16, [bi, bo, sm, es, lid] = md;
  let s = "";
  // ears sit on the far side of the turn
  if (!look.covered) for (const side of [-1, 1]) { const x = side * 164 - yaw * 34, sc = clamp(1 - side * yaw * 0.9, 0.2, 1.25); s += G(at(x, 14 - py * 0.4, sc, side * 6, 1), O(0, 0, 30, 46, look.shade) + O(side * 3, 0, 25, 40, look.skin) + L("M-6 -18Q12 -8 2 12", look.shade, 7) + (look.earring && sc > 0.4 ? C(side * 4, 50, 11, look.earring) : "")); }
  const jaw = yaw * 20;
  const skull = `M-166 -40C-168 -196 168 -196 166 -40C170 60 ${150 + jaw} 122 ${96 + jaw} 176C${58 + jaw} 212 ${-58 + jaw} 212 ${-96 + jaw} 176C${-150 + jaw} 122 -170 60 -166 -40Z`;
  s += `<clipPath id="${UID}skull"><path d="${skull}"/></clipPath>` + P(skull, look.skin);
  s += `<g clip-path="url(#${UID}skull)">` + P(`M${-190 - yaw * 40} -200H${-116 - yaw * 40}C${-150 - yaw * 30} -40 ${-150 - yaw * 30} 90 ${-60 + jaw} 220H-220Z`, look.shade, 'opacity=".55"')
    + O(0 - yaw * 14, -128 + py, 190, 62, look.shade, 'opacity=".55"') + "</g>";
  for (const x of [-98, 98]) { const [cx, cs] = at3(x); s += O(cx, 74 + py, 36 * cs, 24, look.blush, `opacity="${(0.34 + clamp(sm) * 0.2).toFixed(2)}"`); }
  // eyes
  for (const side of [-1, 1]) {
    const [x, sc] = at3(side * 70, 1.02), h = 45 * es * Math.max(open, 0.04), y = -4 + py;
    const id = UID + "eye" + (side < 0 ? "a" : "b");
    if (open < 0.16) s += L(`M${n1(x - 38 * sc)} ${n1(y + 6)}Q${n1(x)} ${n1(y + 24)} ${n1(x + 38 * sc)} ${n1(y + 6)}`, look.line, 9);
    else {
      s += `<clipPath id="${id}"><ellipse cx="${n1(x)}" cy="${n1(y)}" rx="${n1(39 * sc)}" ry="${n1(h)}"/></clipPath>` + O(x, y, 39 * sc, h, "#fffdf8")
        + `<g clip-path="url(#${id})">` + O(x, y - h * 1.05, 44 * sc, h * 0.62, look.shade, 'opacity=".45"') + C(x + gx * 15 * sc, y + gy * 12, 28, look.iris) + C(x + gx * 16 * sc, y + gy * 12.5, 17, "#17110f")
        + C(x + gx * 13 * sc + 9, y + gy * 12 - 10, 7.5, "#ffffff") + C(x + gx * 13 * sc - 9, y + gy * 12 + 9, 3.6, "#ffffff", 'opacity=".8"')
        + (lid > 0.05 ? O(x, y + h * (1.62 - lid * 0.55), 52 * sc, h * 0.75, look.skin) + L(`M${n1(x - 38 * sc)} ${n1(y + h * (1.0 - lid * 0.42))}Q${n1(x)} ${n1(y + h * (0.86 - lid * 0.55))} ${n1(x + 38 * sc)} ${n1(y + h * (1.0 - lid * 0.42))}`, look.shade, 6) : "") + "</g>"
        + L(`M${n1(x - 42 * sc)} ${n1(y - h * 0.34)}Q${n1(x - 24 * sc)} ${n1(y - h * 1.12)} ${n1(x)} ${n1(y - h * 1.04)}Q${n1(x + 26 * sc)} ${n1(y - h * 1.08)} ${n1(x + 42 * sc)} ${n1(y - h * 0.3)}`, look.line, 9)
        + (look.lash ? L(`M${n1(x + side * 40 * sc)} ${n1(y - h * 0.34)}l${side * 15} -14`, look.line, 7) : "");
    }
    // brows: inner end and outer end move on their own
    const [ix] = at3(side * 34, 1.05), [ox] = at3(side * 112, 1.03), iy = -72 - bi * 22 + py * 1.1, oy = -64 - bo * 22 + py * 1.1;
    s += P(`M${n1(ix)} ${n1(iy + look.brow)}Q${n1(mix(ix, ox, 0.5))} ${n1(Math.min(iy, oy) - 26)} ${n1(ox)} ${n1(oy + 4)}Q${n1(mix(ix, ox, 0.5))} ${n1(Math.min(iy, oy) - 5)} ${n1(ix)} ${n1(iy + look.brow * 1.9 + 6)}Z`, look.browColor, `stroke="${look.browColor}" stroke-width="5" stroke-linejoin="round"`);
  }
  if (look.beard) s += look.beard({ yaw, py, jaw, at3 });
  // nose
  const [nx] = at3(0, 1.17), [bx] = at3(-6 + yaw * 8, 1.02);
  s += L(`M${n1(bx + yaw * 10)} ${n1(12 + py)}Q${n1(nx + (yaw < 0 ? -20 : 20) * look.nose)} ${n1(50 + py * 1.2)} ${n1(nx + (yaw < 0 ? -10 : 10))} ${n1(62 + py * 1.2)}Q${n1(nx)} ${n1(72 + py * 1.2)} ${n1(nx - (yaw < 0 ? -20 : 20))} ${n1(62 + py * 1.2)}`, look.shade, 9);
  // mouth
  const [mx, ms] = at3(0, 1.03), [op, wd, ro, te, to] = m, w = (54 * wd + 8 - ro * 6) * clamp(ms, 0.7, 1) * (1 + clamp(sm) * 0.12), h = op * 60, y = 118 + py * 1.15, up = sm * 14 * (1 - ro * 0.8);
  if (op < 0.07) {
    s += L(`M${n1(mx - w)} ${n1(y - up)}Q${n1(mx)} ${n1(y + up * 1.3 + 2)} ${n1(mx + w)} ${n1(y - up)}`, look.lipLine, 9) + (sm > 0.4 ? L(`M${n1(mx - w - 8)} ${n1(y - up - 8)}q-3 8 2 15M${n1(mx + w + 8)} ${n1(y - up - 8)}q3 8 -2 15`, look.shade, 6) : "")
      + L(`M${n1(mx - 18)} ${n1(y + 30)}q18 8 36 0`, look.shade, 6);
  } else {
    const d = `M${n1(mx - w)} ${n1(y - up)}C${n1(mx - w * 0.6)} ${n1(y - 14 - h * 0.18)} ${n1(mx + w * 0.6)} ${n1(y - 14 - h * 0.18)} ${n1(mx + w)} ${n1(y - up)}C${n1(mx + w * 0.86)} ${n1(y + h * 1.12)} ${n1(mx - w * 0.86)} ${n1(y + h * 1.12)} ${n1(mx - w)} ${n1(y - up)}Z`;
    s += `<clipPath id="${UID}lips"><path d="${d}"/></clipPath>` + P(d, "#5a1620", `stroke="${look.lip}" stroke-width="10" stroke-linejoin="round"`)
      + `<g clip-path="url(#${UID}lips)">` + (te > 0.05 ? R(mx - w, y - 34, w * 2, 34 + h * 0.1 + te * 6, "#fffaf2", 8) : "") + (to > 0.05 ? O(mx, y + h * 0.86, w * 0.6, h * 0.34 + 4, "#e0616b") : "") + "</g>";
  }
  if (look.over) s += look.over({ yaw, py, jaw, at3 });
  return s;
}

/** o: {t, yaw, pitch, roll, gesture: [left, right], look, hair(front|back), wear} */
function human(o, look) {
  UID = o.id || "";
  const { t, yaw, pitch, roll } = o, breath = Math.sin(t * 1.9) * 4, bob = o.bob || 0;
  const nod = G(`translate(${n1(yaw * 16)} ${n1(-262 + breath * 1.3 + pitch * 8 + bob)}) rotate(${n1(roll)} 0 200)`, "§");
  const [backHead, frontHead] = [look.hairBack(o), look.hairFront(o)].map((h) => nod.replace("§", () => h));
  const f = nod.replace("§", () => face(o, look));
  const neck = P(`M-62 -120C-60 -60 -74 -10 -108 14L0 84L108 14C74 -10 60 -60 62 -120Z`, look.shade) + P(`M-56 -30C-40 6 40 6 56 -30C62 -6 80 6 100 15L0 74L-100 15C-80 6 -62 -6 -56 -30Z`, look.skin);
  return backHead + G(at(0, breath + bob * 0.4), look.torso(o) + G(at(0, 0), neck) + look.collar(o) + (look.scarf ? look.scarf(o) : "")) + f + frontHead
    + G(at(0, breath + bob * 0.4), arm(-1, o.gesture[0], look) + arm(1, o.gesture[1], look));
}

/** Arms move from one gesture to the next with a little overshoot and pop on stressed words. */
function gesture(t, pick, near = 1) {
  const k = shotAt(t), s = D.shots[k], from = GESTURES[pick(Math.max(k - 1, 0))], to = GESTURES[pick(k)], f = k ? outBack(span(t, s.a, s.a + 0.38), 1.3) : 1;
  const pop = punch(t) * 26, sway = [Math.sin(t * 2.3) * 7, Math.cos(t * 1.9) * 7];
  return [0, 1].map((i) => { const a = from[i], b = to[i], low = b[1] > 330; return [mix(a[0], b[0], f) * (low ? 1 : near) + (low ? 0 : pop * 0.35), mix(a[1], b[1], f) + (low ? 0 : sway[i] - pop), mix(a[2], b[2], f) - (low ? 0 : pop * 0.3), f > 0.45 ? b[3] : a[3]]; });
}
/** The head: a target per shot, slow wander, and a nod on every stressed word. */
function headMove(t, aim) {
  const k = shotAt(t), s = D.shots[k], from = aim(Math.max(k - 1, 0)), to = aim(k);
  const f = k ? smooth(span(t, s.a + 0.03, s.a + 0.36)) : 1, eyes = k ? smooth(span(t, s.a - 0.05, s.a + 0.1)) : 1, nod = punch(t);
  return { yaw: clamp(mix(from[0], to[0], f) + drift(t * 0.7, 3) * 0.1, -1, 1), pitch: mix(from[1], to[1], f) + drift(t * 0.8, 5) * 0.2 + nod * 0.55,
    roll: mix(from[2], to[2], f) + drift(t * 0.6, 8) * 2.2 + nod * -1.2, gx: clamp(mix(from[3], to[3], eyes) + (rnd(Math.floor(t * 0.8)) - 0.5) * 0.24, -1, 1), gy: mix(from[4], to[4], eyes), bob: nod * 7 };
}
