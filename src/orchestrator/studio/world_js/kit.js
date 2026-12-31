/* Elio's 3D kit: shapes, materials, the camera's lens and the cast. Everything is a pure function of time. */
const T = THREE;
const V = (x, y, z) => new T.Vector3(x, y, z);
const UP = V(0, 1, 0);
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const mix = (a, b, k) => a + (b - a) * k;
const smooth = (k) => { k = clamp(k); return k * k * (3 - 2 * k); };
const step = (a, b, x) => smooth((x - a) / (b - a));
const over = (k, s = 1.7) => { k = clamp(k) - 1; return 1 + (s + 1) * k * k * k + s * k * k; }; // lands with an overshoot
const sway = (t, s) => Math.sin(t * 1.3 + s * 12.9) * 0.5 + Math.sin(t * 2.17 + s * 4.1) * 0.3 + Math.sin(t * 0.71 + s * 7.7) * 0.2;
function seeded(n) {
  return () => { n = (n + 0x6d2b79f5) | 0; let x = Math.imul(n ^ (n >>> 15), 1 | n); x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x; return ((x ^ (x >>> 14)) >>> 0) / 4294967296; };
}
/** The entry of a [[time, value], ...] list that is on at t, the one before it, and how long it has been on. */
function at(list, t) {
  let i = 0;
  while (i + 1 < list.length && list[i + 1][0] <= t) i++;
  return { now: list[i][1], was: list[Math.max(0, i - 1)][1], since: i ? t - list[i][0] : 99, i };
}

/* ---------------------------------------------------------------- shapes */
function roundBox(w, h, d, r, seg = 4) {
  r = Math.min(r, w / 2, h / 2, d / 2);
  const n = seg * 2 + 1, g = new T.BoxGeometry(1, 1, 1, n, n, n), p = g.attributes.position, m = g.attributes.normal, half = 0.5 / n;
  const b = [w / 2 - r, h / 2 - r, d / 2 - r], v = V(0, 0, 0);
  for (let i = 0; i < p.count; i++) {
    const q = [p.getX(i), p.getY(i), p.getZ(i)], s = q.map(Math.sign);
    v.set(q[0] - s[0] * half, q[1] - s[1] * half, q[2] - s[2] * half).normalize();
    p.setXYZ(i, b[0] * s[0] + v.x * r, b[1] * s[1] + v.y * r, b[2] * s[2] + v.z * r);
    m.setXYZ(i, v.x, v.y, v.z);
  }
  return g;
}
const ball = (r, w = 32) => new T.SphereGeometry(r, w, Math.round(w * 0.7));
const pill = (r, len) => new T.CapsuleGeometry(r, len, 8, 20);
function tube(r1, r2, h, seg = 28) { // a cylinder with soft ends
  const e = Math.min(r1, r2, h / 2) * 0.22, pts = [[0, -h / 2], [r2 - e, -h / 2], [r2 - e * 0.3, -h / 2 + e * 0.3], [r2, -h / 2 + e], [r1, h / 2 - e], [r1 - e * 0.3, h / 2 - e * 0.3], [r1 - e, h / 2], [0, h / 2]];
  return new T.LatheGeometry(pts.map(([x, y]) => new T.Vector2(Math.max(x, 0.0001), y)), seg);
}

/* ---------------------------------------------------------------- materials: clay, ink or block */
const LOOK = { name: "clay", line: 0.0024 };
const ramp = (() => {
  const t = new T.DataTexture(new Uint8Array([96, 178, 255].flatMap((v) => [v, v, v, 255])), 3, 1);
  t.minFilter = t.magFilter = T.NearestFilter; t.needsUpdate = true; return t;
})();
const cache = {};
function mat(color, o = {}) {
  const key = LOOK.name + color + JSON.stringify(o);
  if (cache[key]) return cache[key];
  const c = { color, ...(o.glow ? { emissive: color, emissiveIntensity: o.glow } : {}), ...(o.alpha ? { transparent: true, opacity: o.alpha } : {}), ...(o.side ? { side: T.DoubleSide } : {}) };
  let m;
  if (LOOK.name === "ink") m = new T.MeshToonMaterial({ ...c, gradientMap: ramp });
  else if (LOOK.name === "clay") m = new T.MeshPhysicalMaterial({ ...c, roughness: o.rough ?? 0.58, metalness: o.metal ?? 0, clearcoat: o.coat ?? 0.12, clearcoatRoughness: 0.45 });
  else m = new T.MeshStandardMaterial({ ...c, roughness: o.rough ?? 0.72, metalness: o.metal ?? 0 });
  return (cache[key] = m);
}
const inkLine = new T.ShaderMaterial({
  side: T.BackSide, uniforms: { w: { value: LOOK.line }, c: { value: new T.Color("#17111c") } },
  vertexShader: "uniform float w; void main(){ vec4 p = modelViewMatrix * vec4(position,1.); vec3 n = normalize(normalMatrix * normal); p.xy += n.xy * w * -p.z; p.z -= .004; gl_Position = projectionMatrix * p; }",
  fragmentShader: "uniform vec3 c; void main(){ gl_FragColor = vec4(c,1.); }",
});
function put(geo, material, parent, x = 0, y = 0, z = 0, o = {}) {
  const m = new T.Mesh(geo, material);
  m.position.set(x, y, z);
  if (o.s) Array.isArray(o.s) ? m.scale.set(...o.s) : m.scale.setScalar(o.s);
  if (o.r) m.rotation.set(...o.r);
  m.castShadow = o.cast ?? true; m.receiveShadow = o.get ?? true;
  if (LOOK.name === "ink" && o.line !== false) { const l = new T.Mesh(geo, inkLine); l.userData.line = true; m.add(l); }
  parent && parent.add(m);
  return m;
}
const group = (parent, x = 0, y = 0, z = 0) => { const g = new T.Group(); g.position.set(x, y, z); parent && parent.add(g); return g; };
function reach(mesh, len, a, b) { // stretch a Y-long mesh from a to b
  const d = b.clone().sub(a), l = d.length() || 0.001;
  mesh.position.copy(a).addScaledVector(d, 0.5); mesh.quaternion.setFromUnitVectors(UP, d.divideScalar(l)); mesh.scale.y = l / len;
}
function paint(w, h) {
  const canvas = document.createElement("canvas"); canvas.width = w; canvas.height = h;
  const map = new T.CanvasTexture(canvas); map.colorSpace = T.SRGBColorSpace; map.anisotropy = 8;
  return { canvas, g: canvas.getContext("2d"), map, w, h };
}
function rr(g, x, y, w, h, r) { g.beginPath(); g.roundRect(x, y, w, h, r); }

/* ---------------------------------------------------------------- the face */
const SHAPES = { // open, wide, round, teeth
  rest: [0, 0.35, 0, 0], a: [1, 0.35, 0.1, 0.8], e: [0.45, 0.85, 0, 1], o: [0.75, 0, 1, 0], m: [0.0, 0.2, 0.1, 0], f: [0.18, 0.45, 0, 1],
};
const MOODS = { // brow height, brow tilt (+ worried, - cross), lid (0 wide .. 1 shut), smile, pupil size
  calm: [0, 0.05, 0.2, 0.25, 1], happy: [0.09, 0.05, 0.24, 0.9, 1.05], wow: [0.24, 0.1, -0.02, 0.2, 0.82], worry: [0.12, 0.42, 0.12, -0.55, 0.92],
  cross: [-0.1, -0.42, 0.34, -0.5, 0.95], ask: [0.16, 0.16, 0.1, 0.1, 1], sly: [0.02, -0.16, 0.45, 0.7, 1], tired: [0.02, 0.2, 0.52, -0.1, 1],
};
function drawMouth(g, w, h, [open, wide, round, teeth], smile, lip) {
  const cx = w / 2, cy = h * 0.42, mw = w * (0.2 + 0.13 * wide - 0.09 * round), mh = h * 0.44 * open, lift = smile * h * 0.13;
  g.lineJoin = g.lineCap = "round";
  if (open < 0.07) {
    g.beginPath(); g.moveTo(cx - mw, cy - lift); g.quadraticCurveTo(cx, cy + lift * 1.5, cx + mw, cy - lift);
    g.strokeStyle = lip; g.lineWidth = h * 0.05; g.stroke(); return;
  }
  const lips = new Path2D(); lips.moveTo(cx - mw, cy - lift * 0.8);
  lips.bezierCurveTo(cx - mw * 0.55, cy - mh * (0.2 + 0.35 * round) + lift * 0.4, cx + mw * 0.55, cy - mh * (0.2 + 0.35 * round) + lift * 0.4, cx + mw, cy - lift * 0.8);
  lips.bezierCurveTo(cx + mw * 0.95, cy + mh * 1.15, cx - mw * 0.95, cy + mh * 1.15, cx - mw, cy - lift * 0.8); lips.closePath();
  g.fillStyle = "#3b0d16"; g.fill(lips); g.save(); g.clip(lips);
  if (teeth > 0.3) { g.fillStyle = "#fffaf0"; rr(g, cx - mw * 0.82, cy - mh * 0.5 - lift, mw * 1.64, mh * 0.5 + lift * 0.9 + h * 0.055, h * 0.04); g.fill(); }
  g.fillStyle = "#e2616b"; g.beginPath(); g.ellipse(cx, cy + mh * 0.95, mw * 0.62, mh * 0.42, 0, 0, 7); g.fill(); g.restore();
  g.strokeStyle = lip; g.lineWidth = h * 0.03; g.stroke(lips);
}

/* ---------------------------------------------------------------- the cast
   One rig for everybody. Units: the head is about 1 in radius; y 0 is the desk or the hips. */
const POSES = { // x (outwards), y, z, hand direction or null (follows the arm), palm normal, finger curl, index finger out
  desk: [0.62, 0.2, 1.12, [-0.25, 0, 1], [0, -1, 0], 0.3, 0], open: [1.45, 0.95, 0.95, [0.4, 0.75, 0.4], [-0.15, 0.4, 1], 0.12, 0],
  up: [1.34, 1.5, 0.9, [0.12, 1, 0.1], [-0.3, 0, 1], 1.5, 1], fist: [0.85, 1.05, 1.15, [0.1, 1, 0.1], [-1, 0, 0.3], 1.7, 0],
  wave: [1.5, 1.95, 0.6, [0.2, 1, 0], [0, 0, 1], 0.08, 0], chin: [0.3, 0.98, 1.0, [-0.2, 1, 0], [-0.5, 0, -1], 1.0, 0.4],
  show: [1.55, 1.75, 0.15, [0.35, 1, -0.25], [-0.6, 0.2, 0.8], 0.15, 0], head: [1.05, 2.35, 0.3, [-0.6, 0.8, 0], [-1, 0, 0], 0.35, 0],
  hold: [0.3, 0.85, 1.25, [-0.3, 0.6, 0.6], [-1, 0, 0], 0.7, 0], side: [1.05, -0.45, 0.2, null, [-1, 0, 0], 0.45, 0],
  stop: [0.75, 1.35, 1.35, [0.1, 1, 0.2], [0, 0, 1], 0.05, 0], hip: [1.05, 0.02, 0.35, [-1, -0.1, 0.3], [0, 0, -1], 0.6, 0],
};
const GESTURES = {
  rest: ["desk", "desk"], stand: ["side", "side"], open: ["open", "open"], point: ["desk", "up"], pointS: ["side", "up"], fist: ["desk", "fist"], wave: ["desk", "wave"],
  think: ["hold", "chin"], show: ["desk", "show"], showL: ["show", "desk"], panic: ["head", "head"], shrug: ["open", "open"], stop: ["desk", "stop"],
  hip: ["hip", "hip"], half: ["desk", "open"], cheer: ["wave", "wave"], hold: ["hold", "hold"], halfS: ["hip", "open"],
};

function headPoint(dir, s) {
  const n = s.square, k = Math.pow(Math.abs(dir.x) ** n + Math.abs(dir.y) ** n + Math.abs(dir.z) ** n, -1 / n);
  const p = dir.clone().multiplyScalar(k), low = step(0.15, -1, p.y);
  return p.set(p.x * s.w * (1 - s.jaw * low) * (1 + (s.pear || 0) * low), p.y * s.h, p.z * s.d * (1 - s.jaw * 0.35 * low));
}
function skull(s, fit, wide = 72, high = 48) {
  const g = new T.SphereGeometry(1, wide, high), p = g.attributes.position, v = V(0, 0, 0);
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).normalize(); const q = headPoint(v, s).multiplyScalar(fit ? fit(v) : 1); p.setXYZ(i, q.x, q.y, q.z); }
  g.computeVertexNormals();
  const n = g.attributes.normal; // close the seam the sphere has at its back
  for (let r = 0; r <= high; r++) { const a = r * (wide + 1), b = a + wide; v.set(n.getX(a) + n.getX(b), n.getY(a) + n.getY(b), n.getZ(a) + n.getZ(b)).normalize(); n.setXYZ(a, v.x, v.y, v.z); n.setXYZ(b, v.x, v.y, v.z); }
  return g;
}
function facePatch(s, yaw, y0, y1, lift = 1.012) {
  const n = 24, g = new T.PlaneGeometry(1, 1, n, n), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const a = p.getX(i) * 2 * yaw, b = mix(y0, y1, p.getY(i) + 0.5), q = headPoint(V(Math.sin(a) * Math.cos(b), Math.sin(b), Math.cos(a) * Math.cos(b)), s).multiplyScalar(lift);
    p.setXYZ(i, q.x, q.y, q.z);
  }
  g.computeVertexNormals(); return g;
}
const HAIR = { // hairline height by angle from the front (0) to the back (pi), and the relief of the locks
  bun: (a) => [mix(0.62, -0.15, step(0.5, 1.5, Math.abs(a))) + 0.1 * Math.sin(a * 2.2 + 0.7), 0.028 * Math.sin(a * 13 + 2)],
  swoop: (a) => [mix(0.72, 0.0, step(0.75, 1.55, Math.abs(a))) - 0.5 * step(1.6, 2.6, Math.abs(a)) + 0.17 * Math.sin(a * 1.6 - 0.9), 0.05 * Math.sin(a * 9 + 1)],
  short: (a) => [mix(0.62, 0.05, step(0.7, 1.45, Math.abs(a))) - 0.55 * step(1.6, 2.6, Math.abs(a)), 0.014 * Math.sin(a * 21)],
  long: (a) => [mix(0.72, -0.5, step(0.35, 1.35, Math.abs(a))) - 0.7 * step(1.4, 2.4, Math.abs(a)) - 0.12 * Math.cos(a * 3), 0.022 * Math.sin(a * 17)],
  balding: (a) => [mix(1.25, 0.02, step(0.5, 1.5, Math.abs(a))) - 0.45 * step(1.6, 2.6, Math.abs(a)), 0.012 * Math.sin(a * 23)],
};

function limbSet(rig, o, side) {
  const { arm } = o, sleeve = mat(o.top), skin = mat(o.skin), b = o.block;
  const upper = put(b ? roundBox(arm.r * 2.1, arm.len, arm.r * 2.1, 0.12) : pill(arm.r * 1.12, arm.len - arm.r * 1.4), sleeve, rig.body);
  const lower = put(b ? roundBox(arm.r * 1.95, arm.len, arm.r * 1.95, 0.12) : pill(arm.r * (o.bare ? 0.84 : 1), arm.len - arm.r * 1.4), o.bare ? skin : sleeve, rig.body);
  const cuff = o.bare || b ? null : put(new T.TorusGeometry(arm.r * 0.86, arm.r * 0.3, 10, 24), mat(o.cuff || o.top), rig.body);
  if (o.bangles && !b) for (let i = 0; i < 3; i++) put(new T.TorusGeometry(arm.r * 0.9, 0.028, 8, 24), mat(["#ffc23c", "#e8344e", "#ffc23c"][i], { metal: 0.3 }), lower, 0, arm.len * 0.26 + i * 0.075, 0, { r: [Math.PI / 2, 0, 0] });
  const hand = group(rig.body); hand.scale.setScalar(o.hand || 1); hand.userData.fingers = [];
  if (b) put(roundBox(0.4, 0.4, 0.4, 0.13), skin, hand, 0, 0.12, 0);
  else {
    put(ball(0.21, 20), skin, hand, 0, 0.13, 0, { s: [1.05, 1.1, 0.62] });
    [-0.14, -0.045, 0.05, 0.14].forEach((x, i) => {
      const f = group(hand, x, 0.27, 0), len = [0.15, 0.19, 0.18, 0.14][i]; f.rotation.z = -x * 0.9;
      put(pill(0.056, len), skin, f, 0, len / 2, 0);
      const tip = group(f, 0, len, 0); put(pill(0.053, len * 0.7), skin, tip, 0, len * 0.35, 0);
      hand.userData.fingers.push([f, tip]);
    });
    const th = group(hand, -0.17 * side, 0.08, 0.05); th.rotation.set(0.25, 0, 0.85 * side); put(pill(0.062, 0.17), skin, th, 0, 0.11, 0);
  }
  return { upper, lower, cuff, hand, side };
}

function person(parent, spec) {
  const o = { skin: "#e8b08a", hair: "#2a1a16", top: "#e8a33c", iris: "#5a3420", lip: "#8c3b36", ...spec };
  o.head = { w: 0.98, h: 1, d: 0.94, square: 2.25, jaw: 0.12, ...o.head };
  o.eye = { r: 0.265, yaw: 0.36, y: 0.06, ...o.eye };
  o.chest = { w: 0.86, h: 1.25, d: 0.62, ...o.chest };
  o.arm = { r: 0.2, len: 0.86, ...o.arm };
  const rig = { o, root: group(parent) };
  rig.hips = group(rig.root); rig.body = group(rig.hips);
  const skin = mat(o.skin), cloth = mat(o.top), c = o.chest, neckY = c.h - 0.06;
  if (o.creature) rig.neck = group(rig.body, 0, o.creature.lift, 0);
  else {
    if (o.block) put(roundBox(c.w * 1.9, c.h + 0.25, c.d * 1.7, 0.2), cloth, rig.body, 0, c.h / 2 - 0.08, 0);
    else {
      const torso = put(skull({ w: c.w, h: c.h * 0.62, d: c.d, square: 2.7, jaw: -0.08 }, null, 40, 28), cloth, rig.body, 0, c.h * 0.45, 0);
      torso.scale.set(1, 1.04, 1);
    }
    put(o.block ? roundBox(0.5, 0.3, 0.45, 0.1) : tube(0.27, 0.32, 0.5), mat(o.neck || o.skin), rig.body, 0, neckY + 0.04, 0);
    rig.neck = group(rig.body, 0, neckY + 0.1, 0);
    dress(rig, o, neckY);
  }
  rig.head = group(rig.neck, 0, o.creature ? 0 : o.head.h * 0.86, 0);
  if (o.block) blockHead(rig, o); else roundHead(rig, o);
  if (o.outfit) extra(rig, o);
  if (o.feet) [-1, 1].forEach((k) => put(ball(0.27, 22), mat(o.lid), rig.root, k * 0.44, 0.13, 0.16, { s: [1, 0.55, 1.25] }));
  rig.arms = [limbSet(rig, o, -1), limbSet(rig, o, 1)];
  if (o.legs) rig.legs = [-1, 1].map((s) => {
    const l = o.legs, m = mat(l.color), w = l.r || 0.24;
    const thigh = put(o.block ? roundBox(w * 2, l.len, w * 2, 0.1) : pill(w, l.len - w), m, rig.root), shin = put(o.block ? roundBox(w * 1.95, l.len, w * 1.95, 0.1) : pill(w * 0.88, l.len - w), m, rig.root);
    const shoe = put(roundBox(w * 2.1, 0.26, w * 3.4, 0.12), mat(l.shoe || "#2b2530"), rig.root);
    return { s, thigh, shin, shoe };
  });
  rig.shape = SHAPES.rest;
  return rig;
}

function dress(rig, o, neckY) {
  const b = rig.body, c = o.chest, kind = o.wear;
  const front = (y) => c.d * Math.pow(Math.max(0.05, 1 - Math.pow(Math.min(Math.abs(y - c.h * 0.45) / (c.h * 0.645), 1), 2.7)), 1 / 2.7); // where the chest's surface is
  if (kind === "hoodie") {
    put(new T.TorusGeometry(0.46, 0.17, 14, 32), mat(o.trim || o.top), b, 0, neckY - 0.02, -0.06, { r: [1.42, 0, 0], s: [1, 0.92, 1.1] });
    [-0.15, 0.15].forEach((x) => put(pill(0.03, 0.34), mat("#fff3df"), b, x, neckY - 0.42, front(neckY - 0.42) + 0.02, { r: [-0.12, 0, x * 0.3] }));
    put(roundBox(0.8, 0.38, 0.16, 0.08), mat(o.trim || o.top), b, 0, 0.3, c.d * 0.93);
  } else if (kind === "shirt") {
    [-1, 1].forEach((s) => put(roundBox(0.42, 0.16, 0.07, 0.03), mat(o.trim || "#ffffff"), b, s * 0.19, neckY - 0.03, 0.42, { r: [-0.5, s * 0.35, s * -0.62] }));
    [0, 1, 2].forEach((i) => put(ball(0.04, 12), mat(o.button || "#4a3b33"), b, 0, neckY - 0.3 - i * 0.26, front(neckY - 0.3 - i * 0.26) + 0.01, { s: [1, 1, 0.5] }));
  } else if (kind === "kurta") {
    put(new T.TorusGeometry(0.36, 0.075, 10, 30), mat(o.trim || "#f4d58a"), b, 0, neckY - 0.01, 0.02, { r: [1.4, 0, 0] });
    [0, 1, 2, 3, 4, 5].forEach((i) => { const y = neckY - 0.14 - i * 0.1, z = front(y), q = Math.atan2(front(y - 0.05) - front(y + 0.05), 0.1); put(roundBox(0.18, 0.13, 0.06, 0.02), mat(o.trim || "#f4d58a"), b, 0, y, z, { r: [-q, 0, 0], line: false }); if (i % 2) put(ball(0.032, 10), mat("#7a4a1c"), b, 0, y, z + 0.035, { line: false }); });
  } else if (kind === "saree") {
    const wrap = put(new T.TorusGeometry(0.86, 0.2, 10, 40, 3.5), mat(o.trim || "#f2b632"), b, 0.02, c.h * 0.48, 0.02, { r: [0.15, 0.25, 0.85], s: [0.92, 1.02, 1.9] });
    wrap.castShadow = true;
    put(new T.TorusGeometry(0.38, 0.05, 8, 30), mat("#ffc23c", { metal: 0.4, rough: 0.35 }), b, 0, neckY - 0.06, 0.08, { r: [1.15, 0, 0] });
  } else if (kind === "tee") put(new T.TorusGeometry(0.34, 0.06, 10, 30), mat(o.trim || o.top), b, 0, neckY - 0.02, 0.02, { r: [1.42, 0, 0] });
  if (o.badge) { const s = put(ball(0.14, 16), mat(o.badge), b, -0.38, neckY - 0.45, c.d * 0.93, { s: [1, 1, 0.35] }); s.castShadow = false; }
}

function roundHead(rig, o) {
  const s = o.head, h = rig.head, skin = mat(o.skin), e = o.eye;
  put(skull(s, o.creature && ((v) => 1 + 0.012 * Math.sin(v.y * 9))), skin, h);
  rig.eyes = [-1, 1].map((k) => {
    const dir = V(Math.sin(e.yaw) * k, Math.sin(e.y), Math.cos(e.yaw)).normalize(), p = headPoint(dir, s).multiplyScalar(0.93);
    const g = group(h, p.x, p.y, p.z - e.r * 0.18); g.rotation.y = e.yaw * 0.55 * k; g.scale.set(1, e.tall || 1.08, 0.72);
    const shine = LOOK.name === "clay" ? { rough: 0.12, coat: 1 } : {};
    put(ball(e.r, 36), mat("#fffdf8", shine), g, 0, 0, 0, { cast: false, get: LOOK.name !== "ink" });
    const look = group(g), cap = (r, a) => new T.SphereGeometry(e.r * r, 36, 10, 0, 6.2832, 0, a).rotateX(Math.PI / 2);
    put(cap(1.012, 0.72), mat(o.iris, shine), look, 0, 0, 0, { cast: false, line: false, get: false });
    const pupil = put(cap(1.024, 0.46), mat("#0c0709", shine), look, 0, 0, 0, { cast: false, line: false, get: false });
    const glint = new T.MeshBasicMaterial({ color: "#ffffff" });
    put(ball(e.r * 0.17, 12), glint, g, e.r * 0.3, e.r * 0.42, e.r * 0.9, { cast: false, line: false }); put(ball(e.r * 0.08, 10), glint, g, -e.r * 0.28, -e.r * 0.28, e.r * 0.95, { cast: false, line: false });
    const half = new T.SphereGeometry(e.r * 1.075, 36, 14, 0, 6.2832, 0, Math.PI / 2), lid = mat(o.lid || o.skin);
    const upper = put(half, lid, g, 0, 0, 0, { cast: false }), lower = put(half, lid, g, 0, 0, 0, { cast: false });
    if (o.lashes) [-0.5, 0, 0.5].forEach((a) => put(pill(0.018, 0.07), mat("#17111c"), upper, Math.sin(a + 0.45 * k) * e.r * 1.1, 0.0, Math.cos(a + 0.45 * k) * e.r * 1.1, { r: [1.3, 0, -a - 0.45 * k], line: false }));
    return { g, look, pupil, upper, lower, k };
  });
  rig.brows = [-1, 1].map((k) => {
    const d = V(Math.sin(e.yaw * 1.04) * k, Math.sin(e.y) + e.r * 1.62 / s.h, Math.cos(e.yaw)).normalize(), p = headPoint(d, s), g = group(h, p.x, p.y, p.z + 0.03);
    g.rotation.y = e.yaw * k; const w = o.browSize || 1;
    put(pill(0.055 * w, 0.27), mat(o.brow || o.hair), g, 0, 0, 0, { r: [0, 0, Math.PI / 2], s: [1, 1, 0.8] });
    return { g, k, y: p.y };
  });
  rig.mouth = paint(384, 288);
  const mm = LOOK.name === "ink" ? new T.MeshBasicMaterial({ map: rig.mouth.map, transparent: true }) : new T.MeshStandardMaterial({ map: rig.mouth.map, transparent: true, roughness: 0.6 });
  mm.polygonOffset = true; mm.polygonOffsetFactor = -2;
  const mp = put(facePatch(s, o.mouthYaw || 0.46, (o.mouthY ?? -0.42) - 0.34, (o.mouthY ?? -0.42) + 0.3), mm, h, 0, 0, 0, { cast: false, line: false }); mp.renderOrder = 2;
  if (!o.creature) {
    const n = headPoint(V(0, -0.13, 1).normalize(), s); put(ball(o.nose || 0.115, 20), mat(o.noseColor || o.skin), h, 0, n.y, n.z + 0.03, { s: [1, 0.86, 1] });
    [-1, 1].forEach((k) => { put(ball(0.2, 20), skin, h, s.w * 0.97 * k, -0.06, -0.02, { s: [0.5, 1, 0.8] }); if (o.earring) put(ball(0.06, 12), mat("#ffc23c", { metal: 0.5, rough: 0.3 }), h, s.w * 1.03 * k, -0.32, 0.03); });
  }
  if (o.blush) [-1, 1].forEach((k) => {
    const c = paint(64, 64), g = c.g.createRadialGradient(32, 32, 2, 32, 32, 31); g.addColorStop(0, o.blush); g.addColorStop(1, "rgba(255,120,110,0)"); c.g.fillStyle = g; c.g.fillRect(0, 0, 64, 64);
    const q = headPoint(V(0.62 * k, -0.27, 0.78).normalize(), s).multiplyScalar(1.02), m = put(new T.PlaneGeometry(0.42, 0.3), new T.MeshBasicMaterial({ map: c.map, transparent: true, depthWrite: false }), h, q.x, q.y, q.z, { cast: false, line: false });
    m.lookAt(m.position.clone().multiplyScalar(2));
  });
  hairdo(rig, o);
}

function hairdo(rig, o) {
  const h = rig.head, s = o.head, hm = mat(o.hair, { rough: 0.42, coat: 0.35 });
  if (HAIR[o.style]) put(skull(s, (v) => {
    const a = Math.atan2(v.x, v.z), b = Math.asin(clamp(v.y, -1, 1)), [line, lock] = HAIR[o.style](a), k = step(line - 0.1, line + 0.1, b);
    return mix(0.95, 1.085 + lock * Math.cos(b) + 0.03 * step(0.7, 1.5, b), k);
  }, 144, 80), hm, h);
  if (o.style === "bun") { put(ball(0.4, 24), hm, h, 0.05, s.h + 0.28, -0.2, { s: [1, 0.86, 1] }); put(new T.TorusGeometry(0.24, 0.07, 10, 24), mat(o.band || "#ff6b5e"), h, 0.04, s.h + 0.04, -0.16, { r: [1.35, 0, 0] }); }
  if (o.style === "swoop") [[0.12, 0.98, 0.42, 0.4, -0.5], [-0.3, 1.0, 0.3, 0.36, 0.2], [0.42, 0.9, 0.2, 0.32, -0.9]].forEach(([x, y, z, r, a]) => put(ball(r, 20), hm, h, x * s.w, y * s.h, z * s.d, { s: [1.15, 0.55, 0.9], r: [0.3, 0, a] }));
  if (o.style === "long") put(skull({ w: s.w * 1.06, h: 1.1, d: 0.5, square: 2.6, jaw: -0.05 }, null, 40, 28), hm, h, 0, -0.55, -0.5);
  if (o.style === "curls") { const r = seeded(o.seed || 5); for (let i = 0; i < 46; i++) { const a = r() * 6.28, b = mix(0.35, 1.5, Math.sqrt(r())), f = Math.abs(Math.atan2(Math.sin(a), Math.cos(a))) < 1 ? 0.35 : 0; const q = headPoint(V(Math.sin(a) * Math.cos(b + f * (1.5 - b) * 0.5), Math.sin(b + f * (1.5 - b) * 0.5), Math.cos(a) * Math.cos(b + f * (1.5 - b) * 0.5)), s); put(ball(mix(0.2, 0.3, r()), 14), hm, h, q.x, q.y, q.z); } }
  if (o.moustache) [-1, 1].forEach((k) => { const q = headPoint(V(0.17 * k, -0.27, 1).normalize(), s); put(pill(0.085, 0.24), hm, h, q.x, q.y, q.z + 0.05, { r: [0, 0.2 * k, k * 1.28] }); });
  if (o.bindi) { const q = headPoint(V(0, 0.44, 1).normalize(), s); put(ball(0.05, 12), mat("#e0212f"), h, 0, q.y, q.z, { s: [1, 1, 0.5], line: false }); }
  if (o.glasses) rig.eyes.forEach((e) => { const g = group(h, e.g.position.x * 1.04, e.g.position.y, e.g.position.z + o.eye.r * 0.95); g.rotation.y = 0.12 * e.k; put(new T.TorusGeometry(o.eye.r * 1.32, 0.045, 12, 40), mat(o.glasses, { rough: 0.25, coat: 0.8 }), g); put(pill(0.03, 0.62), mat(o.glasses), h, s.w * 0.86 * e.k, e.g.position.y + 0.05, s.d * 0.42, { r: [Math.PI / 2, 0, -0.32 * e.k] }); });
  if (o.glasses) { const z = rig.eyes[0].g.position.z + o.eye.r * 1.02; put(pill(0.035, 0.12), mat(o.glasses), h, 0, rig.eyes[0].g.position.y + 0.06, z, { r: [0, 0, Math.PI / 2] }); }
  if (o.creature && o.creature.kind) KINDS[o.creature.kind](rig, o);
  else if (o.creature) {
    [-1, 1].forEach((k) => put(new T.ConeGeometry(0.17, 0.46, 24), mat(o.creature.horn), h, 0.5 * k * s.w, s.h * 0.92, 0.05, { r: [0, 0, -0.38 * k] }));
    put(skull({ w: s.w * 0.62, h: s.h * 0.4, d: 0.2, square: 2.2, jaw: 0 }, null, 30, 20), mat(o.creature.belly), h, 0, -s.h * 0.6, s.d * 0.76);
    const r = seeded(9); for (let i = 0; i < 9; i++) { const q = headPoint(V(r() * 2 - 1, 0.35 + r() * 0.6, -0.1 + r() * 0.5).normalize(), s); put(ball(0.06 + r() * 0.06, 12), mat(o.creature.spot), h, q.x, q.y, q.z, { s: [1, 1, 0.4], cast: false }); }
  }
}

/* what makes each creature itself: everything that is not a face, arms or feet */
const KINDS = {
  box(rig, o) { // an opened parcel: the flaps are the ears, and something is growing inside
    const h = rig.head, s = o.head, skin = mat(o.skin), c = o.creature;
    put(roundBox(s.w * 1.62, 0.05, s.d * 1.5, 0.02), mat(c.dark), h, 0, s.h * 0.985, 0, { cast: false });
    rig.ears = [-1, 1].map((k) => { const g = group(h, k * s.w * 0.9, s.h * 0.93, 0); put(roundBox(0.1, 0.64, s.d * 1.5, 0.045), skin, g, 0, 0.3, 0); put(roundBox(0.03, 0.5, s.d * 1.3, 0.01), mat(c.belly), g, -k * 0.05, 0.3, 0, { cast: false }); return { g, k, rest: 0.62 }; });
    const back = group(h, 0, s.h * 0.93, -s.d * 0.86); back.rotation.x = -0.42; put(roundBox(s.w * 1.5, 0.5, 0.1, 0.045), skin, back, 0, 0.24, 0);
    put(roundBox(0.3, 0.36, 0.03, 0.012), mat(c.tape), h, 0, s.h * 0.8, s.d * 0.985, { cast: false });
    const heart = new T.Shape(); heart.moveTo(0, -0.6); heart.bezierCurveTo(-1.1, 0.1, -0.75, 0.85, 0, 0.35); heart.bezierCurveTo(0.75, 0.85, 1.1, 0.1, 0, -0.6);
    put(new T.ExtrudeGeometry(heart, { depth: 0.12, bevelSize: 0.05, bevelThickness: 0.05, curveSegments: 16 }), mat(c.stamp), h, s.w * 0.64, -s.h * 0.62, s.d * 0.965, { s: 0.2, r: [0, 0, -0.18], cast: false });
    if (o.outfit !== "party") { const g = group(h, 0.1, s.h, -0.1), leaf = mat("#58b368"); rig.sprout = g; put(pill(0.035, 0.4), leaf, g, 0, 0.2, 0); [-1, 1].forEach((k) => put(ball(0.2, 18), leaf, g, k * 0.19, 0.44 + 0.05 * k, 0, { s: [1, 0.36, 0.6], r: [0, 0, 0.5 * k] })); }
  },
  cat(rig, o) {
    const h = rig.head, s = o.head, c = o.creature, skin = mat(o.skin);
    rig.ears = [-1, 1].map((k) => { const g = group(h, k * s.w * 0.6, s.h * 0.72, 0); put(new T.ConeGeometry(0.36, 0.72, 28), skin, g, 0, 0.3, 0, { s: [1, 1, 0.55] }); put(new T.ConeGeometry(0.22, 0.48, 24), mat(c.inner), g, 0, 0.27, 0.11, { s: [1, 1, 0.5], cast: false }); return { g, k, rest: 0.3 }; });
    const n = headPoint(V(0, -0.12, 1).normalize(), s); put(ball(0.085, 16), mat(c.inner), h, 0, n.y, n.z + 0.02, { s: [1.25, 0.8, 0.7] });
    [-1, 1].forEach((k) => [0, 1].forEach((i) => put(pill(0.012, 0.42), mat("#fffaf2"), h, k * s.w * 0.94, -0.2 - i * 0.12, s.d * 0.62, { r: [0, -k * 0.5, Math.PI / 2 + k * (0.12 - i * 0.24)], cast: false })));
    [-0.24, 0, 0.24].forEach((x) => { const q = headPoint(V(x, 0.92, 0.5).normalize(), s); put(pill(0.05, 0.24), mat(c.spot), h, q.x, q.y, q.z - 0.02, { r: [1.1, 0, -x], cast: false }); });
    put(skull({ w: s.w * 0.6, h: s.h * 0.36, d: 0.2, square: 2.2, jaw: 0 }, null, 30, 20), mat(c.belly), h, 0, -s.h * 0.66, s.d * 0.7);
    rig.tail = group(rig.body, 0.75, 0.3, -0.7); put(new T.TorusGeometry(0.55, 0.13, 12, 32, 3.5), skin, rig.tail, 0.42, 0.3, 0, { r: [0, 0, 2.9] });
  },
  robot(rig, o) {
    const h = rig.head, s = o.head, c = o.creature, grey = mat("#dfe6f2", { metal: 0.25, rough: 0.35 });
    [-1, 1].forEach((k) => { put(tube(0.3, 0.3, 0.2), grey, h, k * s.w * 1.03, 0.05, 0, { r: [0, 0, Math.PI / 2] }); put(tube(0.16, 0.16, 0.16), mat(c.spot), h, k * s.w * 1.13, 0.05, 0, { r: [0, 0, Math.PI / 2] }); });
    put(roundBox(s.w * 1.1, 0.34, 0.08, 0.04), mat(c.belly), h, 0, -s.h * 0.7, s.d * 0.94);
    ["#ff6b5e", "#ffd23f", "#58e0a4"].forEach((x, i) => put(ball(0.075, 14), mat(x, { glow: 0.5 }), h, (i - 1) * 0.28, -s.h * 0.7, s.d * 1.0, { cast: false }));
    if (o.outfit !== "party") { put(pill(0.04, 0.34), grey, h, 0, s.h * 1.14, 0); put(ball(0.14, 20), mat("#ffd23f", { glow: 0.8 }), h, 0, s.h * 1.42, 0); }
  },
};
/** The one extra a 3D character can wear. Glasses are part of the face (hairdo). */
function extra(rig, o) {
  const h = rig.head, s = o.head, hair = o.creature ? 1 : 1.09;
  if (o.outfit === "headphones") {
    const dark = mat("#2d2a3a", { rough: 0.35 }), pts = Array.from({ length: 25 }, (_, i) => { const a = Math.PI * i / 24; return headPoint(V(Math.cos(a), Math.sin(a), 0).normalize(), s).multiplyScalar(hair + 0.09).setZ(-0.02); });
    put(new T.TubeGeometry(new T.CatmullRomCurve3(pts), 60, 0.075, 12), dark, h);
    [-1, 1].forEach((k) => { put(tube(0.36, 0.36, 0.2), dark, h, k * (s.w * hair + 0.09), -0.02, -0.02, { r: [0, 0, Math.PI / 2] }); put(tube(0.25, 0.25, 0.1), mat("#ff6b5e"), h, k * (s.w * hair + 0.2), -0.02, -0.02, { r: [0, 0, Math.PI / 2] }); });
  }
  if (o.outfit === "party") {
    const g = group(h, 0, s.h * hair + (o.style === "bun" ? 0.2 : -0.06), o.creature ? 0 : 0.05); g.rotation.set(-0.05, 0, -0.13);
    put(new T.ConeGeometry(0.44, 1.0, 32), mat("#ff5d8f"), g, 0, 0.5, 0); [[0.12, 0.4], [0.42, 0.265], [0.7, 0.145]].forEach(([y, r]) => put(new T.TorusGeometry(r, 0.035, 8, 32), mat("#ffe27a"), g, 0, y, 0, { r: [Math.PI / 2, 0, 0] })); put(ball(0.13, 18), mat("#fff6e0"), g, 0, 1.03, 0);
  }
}

function blockHead(rig, o) { // a loaf-shaped head; the face is drawn on its front
  const h = rig.head, s = o.head, w = s.w * 2, hh = s.h * 1.62, d = s.d * 1.7, hm = mat(o.hair);
  h.position.y = hh / 2 - 0.02;
  put(roundBox(w, hh, d, 0.34, 6), mat(o.skin), h);
  rig.face = paint(512, 416);
  const m = new T.MeshStandardMaterial({ map: rig.face.map, transparent: true, roughness: 0.8, polygonOffset: true, polygonOffsetFactor: -2 });
  put(new T.PlaneGeometry(w * 0.88, w * 0.88 * 416 / 512), m, h, 0, -0.06, d / 2 + 0.004, { cast: false }).renderOrder = 2;
  if (o.style === "cap") { put(roundBox(w * 1.05, hh * 0.36, d * 1.06, 0.26, 5), hm, h, 0, hh * 0.42, 0); put(roundBox(w * 0.86, 0.12, 0.62, 0.06), hm, h, 0.0, hh * 0.31, d * 0.68, { r: [0.1, 0, 0] }); }
  else if (o.style === "tuft") { put(roundBox(w * 1.05, hh * 0.3, d * 1.06, 0.22, 5), hm, h, 0, hh * 0.43, -0.02); [-0.5, 0, 0.45].forEach((x, i) => put(roundBox(0.62, 0.42, 0.7, 0.18), hm, h, x, hh * (0.6 + 0.05 * (i % 2)), 0.32, { r: [0.2, 0, -0.35 + i * 0.25] })); put(roundBox(w * 1.05, hh * 0.62, d * 0.4, 0.2), hm, h, 0, hh * 0.18, -d * 0.35); }
  else if (o.style === "bob") { put(roundBox(w * 1.08, hh * 0.32, d * 1.08, 0.24, 5), hm, h, 0, hh * 0.42, 0); [-1, 1].forEach((k) => put(roundBox(0.24, hh * 0.95, d * 0.86, 0.1), hm, h, w * 0.52 * k, -0.02, -0.12)); put(roundBox(w * 1.06, hh * 1.0, 0.3, 0.12), hm, h, 0, 0, -d * 0.5); }
  else if (o.style === "beanie") { put(roundBox(w * 1.05, hh * 0.46, d * 1.06, 0.36, 6), hm, h, 0, hh * 0.42, 0); put(roundBox(w * 1.1, 0.26, d * 1.12, 0.11), mat(o.band || "#ffffff"), h, 0, hh * 0.24, 0); put(ball(0.22, 16), mat(o.band || "#ffffff"), h, 0, hh * 0.74, 0); }
}
function drawBlockFace(rig, f) {
  const { g, w, h, map } = rig.face, o = rig.o; g.clearRect(0, 0, w, h);
  [-1, 1].forEach((k) => {
    const x = w / 2 + k * w * 0.235 + f.yaw * 34, y = h * 0.4 - f.pitch * 30, r = 47, open = clamp(1 - f.lid) ;
    g.fillStyle = "rgba(255,110,90,.28)"; g.beginPath(); g.ellipse(w / 2 + k * w * 0.36, h * 0.62, 40, 26, 0, 0, 7); g.fill();
    if (open < 0.16) { g.strokeStyle = "#1c1420"; g.lineWidth = 13; g.lineCap = "round"; g.beginPath(); g.moveTo(x - 36, y); g.quadraticCurveTo(x, y + 16, x + 36, y); g.stroke(); }
    else {
      g.save(); g.beginPath(); g.ellipse(x, y, r * 0.86, r * 1.12 * Math.min(open + 0.22, 1.12), 0, 0, 7); g.fillStyle = "#1c1420"; g.fill(); g.clip();
      g.fillStyle = "#ffffff"; g.beginPath(); g.arc(x + 14 + f.yaw * 10, y - 20, 14, 0, 7); g.fill(); g.beginPath(); g.arc(x - 14, y + 20, 7, 0, 7); g.fill(); g.restore();
    }
    g.save(); g.translate(x, y - 74 - f.brow * 130); g.rotate(-k * f.tilt * -0.9); g.fillStyle = o.browColor || (o.style === "cap" || o.style === "beanie" ? "#4a2c1e" : o.hair); rr(g, -40, -9, 80, 18, 8); g.fill(); g.restore();
  });
  g.save(); g.translate(w / 2 - 170 + f.yaw * 34, h * 0.6 - f.pitch * 20); drawMouth(g, 340, 190, f.shape, f.smile, "#1c1420"); g.restore();
  map.needsUpdate = true;
}

/** Put one actor in the state they are in at time t. `act` comes from the script; `aim(name)` turns a name into a point. */
function perform(rig, act, t, aim, snap = 1) {
  const o = rig.o, key = at(act.mouth, t), a = SHAPES[key.was], b = SHAPES[key.now], k = smooth(key.since / 0.065), shape = a.map((v, i) => mix(v, b[i], k));
  const mood = at(act.mood, t), mk = smooth(mood.since / 0.22), m0 = MOODS[mood.was], m1 = MOODS[mood.now], m = m0.map((v, i) => mix(v, m1[i], mk));
  let blink = 0; for (const s of act.blink) if (t > s && t < s + 0.17) blink = 1 - Math.abs((t - s) / 0.085 - 1);
  let nod = 0, hop = 0; for (const s of act.stress) { const d = t - s; if (d > -0.12 && d < 0.5) { nod += d < 0 ? -0.05 * step(-0.12, 0, d) : 0.13 * Math.exp(-7 * d) * Math.cos(d * 9); hop += d > 0 ? Math.sin(clamp(d / 0.3) * Math.PI) : 0; } }
  const seed = rig.seed || 1, breathe = Math.sin(t * 2.1 + seed * 2);
  // eyes go first, the head follows
  const g = at(act.gaze, t), base = rig.headPos || rig.head.getWorldPosition(V(0, 0, 0)), yawOf = (n) => { const p = aim(n, rig).clone().sub(base); let y = Math.atan2(p.x, p.z) - rig.root.rotation.y; y = Math.atan2(Math.sin(y), Math.cos(y)); return [clamp(y, -1.35, 1.35), clamp(Math.atan2(p.y, Math.hypot(p.x, p.z)), -0.7, 0.7)]; };
  const g0 = yawOf(g.was), g1 = yawOf(g.now), eye = smooth(g.since / 0.09), turn = smooth((g.since - 0.07) / (0.34 / snap)), hy = mix(g0[0], g1[0], turn) * 0.78, hp = mix(g0[1], g1[1], turn) * 0.7;
  const ey = clamp(mix(g0[0], g1[0], eye) - hy, -0.62, 0.62), ep = clamp(mix(g0[1], g1[1], eye) - hp, -0.4, 0.4);
  const talk = shape[0], head = rig.head;
  rig.body.scale.set(1 - breathe * 0.004, 1 + breathe * 0.008, 1);
  rig.body.rotation.set(0.03 + hp * -0.12 + (act.lean || 0), hy * 0.24, sway(t, seed) * 0.018);
  rig.neck.rotation.set(-hp + nod - talk * 0.045, hy * 0.78, sway(t * 0.8, seed + 3) * 0.05 + (mood.now === "ask" ? 0.11 * mk : 0));
  rig.hips.position.y = (rig.hipY || 0) + hop * 0.03;
  if (o.creature) { const q = 1 + talk * 0.03 + hop * 0.04 + breathe * 0.008; head.scale.set(1 / Math.sqrt(q), q, 1 / Math.sqrt(q)); }
  const perk = m[0] * 0.9 + hop * 0.22 + Math.max(0, -m[3]) * -0.5; // ears lift with the brows and droop when sad
  if (rig.ears) for (const e of rig.ears) e.g.rotation.z = -e.k * clamp(e.rest - perk + sway(t * 1.1, seed + e.k) * 0.05, 0.05, 1.3);
  if (rig.sprout) rig.sprout.rotation.z = sway(t * 1.4, seed) * 0.16 + nod * 0.7;
  if (rig.tail) rig.tail.rotation.set(0, sway(t * 1.2, seed) * 0.5, sway(t * 1.5, seed + 2) * 0.22);
  const lid = Math.max(m[2], blink * 1.0), smile = mix(m[3], m[3] * 0.6, talk);
  if (rig.face) drawBlockFace(rig, { yaw: ey, pitch: ep, lid, brow: m[0], tilt: m[1], shape, smile });
  else {
    const { g: mg, w, h, map } = rig.mouth; mg.clearRect(0, 0, w, h); drawMouth(mg, w, h, shape, smile, o.lip); map.needsUpdate = true;
    for (const e of rig.eyes) {
      e.look.rotation.set(-ep * 1.25, clamp(ey * 1.25 - e.k * 0.05, -0.72, 0.72) - e.g.rotation.y * 0.6, 0); e.pupil.scale.set(m[4] * (o.slit || 1), m[4], 1);
      e.upper.rotation.set(mix(-1.02, 0.12, lid) + ep * -0.35, 0, m[1] * 0.35 * e.k * (1 - blink)); e.lower.rotation.set(Math.PI - mix(-1.12, -0.12, Math.max(blink, Math.max(m[3], 0) * 0.32 * (1 - talk * 0.4))), 0, 0);
    }
    for (const b of rig.brows) { b.g.position.y = b.y + m[0] * 0.8 + talk * 0.02 + (mood.now === "ask" && b.k > 0 ? 0.08 * mk : 0); b.g.rotation.z = -b.k * m[1]; }
  }
  // arms: two bones, the elbow falls outwards
  const ge = at(act.gest, t), ek = over(ge.since / (0.42 / snap), snap > 1.5 ? 2.6 : 1.5), before = GESTURES[ge.was], now = GESTURES[ge.now];
  rig.arms.forEach((r, i) => {
    const s = r.side, P = POSES[before[i]], Q = POSES[now[i]], mir = (v) => V(v[0] * s, v[1], v[2]), sh = V(s * o.chest.w * (o.block ? 1.16 : 0.9), (o.creature ? o.creature.arm : o.chest.h * 0.76), 0.05);
    const live = Math.max(0, 1 - Math.abs(ge.since - 0.8)) * 0, wob = V(sway(t, seed + i) * 0.03, sway(t * 1.2, seed + i + 5) * 0.035 + hop * 0.05 + live, 0);
    if (now[i] === "wave") wob.x += Math.sin(t * 11) * 0.16;
    const goal = mir(P).lerp(mir(Q), ek).add(wob); if (o.creature) goal.multiplyScalar(o.creature.reach).setY(goal.y * 0.8);
    if (o.feet && goal.y < 0.12) { goal.x += s * Math.min(0.3, (0.12 - goal.y) * 0.7); goal.y = 0.12; } // short legs: resting hands stay above the ground
    const L = o.arm.len, d = goal.clone().sub(sh), dist = Math.min(d.length(), L * 1.985); goal.copy(sh).addScaledVector(d.normalize(), dist);
    const pole = V(s * 0.75, -0.85, -0.55), side = pole.addScaledVector(d, -pole.dot(d)).normalize(), elbow = sh.clone().addScaledVector(d, dist / 2).addScaledVector(side, Math.sqrt(Math.max(L * L - dist * dist / 4, 0)));
    reach(r.upper, L, sh, elbow); reach(r.lower, L, elbow, goal);
    const along = goal.clone().sub(elbow).normalize(); if (r.cuff) { r.cuff.position.copy(goal).addScaledVector(along, -0.06); r.cuff.quaternion.setFromUnitVectors(V(0, 0, 1), along); }
    const dirOf = (p) => (p[3] ? mir(p[3]).normalize() : along.clone()), y = dirOf(P).lerp(dirOf(Q), clamp(ek)).normalize(), z = mir(P[4]).lerp(mir(Q[4]), clamp(ek)); z.addScaledVector(y, -z.dot(y)).normalize();
    if (z.lengthSq() < 0.5) z.set(0, 0, 1).addScaledVector(y, -y.z).normalize();
    r.hand.position.copy(goal); r.hand.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(y.clone().cross(z), y, z));
    const curl = mix(P[5], Q[5], clamp(ek)), one = mix(P[6], Q[6], clamp(ek));
    r.hand.userData.fingers.forEach(([f, tip], n) => { const index = n === (s > 0 ? 0 : 3) ? 1 - one : 1, c = curl * index + 0.03 * Math.sin(t * 2 + n); f.rotation.x = c * 0.85; tip.rotation.x = c * 1.1; });
  });
}
/** Legs: standing, or walking with planted feet (`walk` is the distance covered so far). */
function stepLegs(rig, walk) {
  const l = rig.o.legs, hip = rig.hipY || 0, stride = l.len * 1.5; if (!rig.legs) return;
  for (const g of rig.legs) {
    let z = 0, y = 0, tip = 0;
    if (walk != null) { const p = (((walk / (stride * 2) + (g.s > 0 ? 0.5 : 0)) % 1) + 1) % 1; if (p < 0.5) z = mix(0.5, -0.5, p * 2) * stride; else { const q = (p - 0.5) * 2; z = mix(-0.5, 0.5, smooth(q)) * stride; y = Math.sin(q * Math.PI) * 0.34 * l.len; tip = Math.sin(q * Math.PI * 2) * 0.5; } }
    const x = g.s * (l.gap || 0.34), top = V(x, hip, 0), foot = V(x, y + 0.2, z), d = foot.clone().sub(top), dist = Math.min(d.length(), l.len * 1.99); d.normalize();
    const f = V(0, 0, 1).addScaledVector(d, -d.z).normalize(), knee = top.clone().addScaledVector(d, dist / 2).addScaledVector(f, Math.sqrt(Math.max(l.len * l.len - dist * dist / 4, 0)));
    reach(g.thigh, l.len, top, knee); reach(g.shin, l.len, knee, top.clone().addScaledVector(d, dist)); g.shoe.position.set(x, y + 0.13, z + 0.16); g.shoe.rotation.x = tip;
  }
}

/* ---------------------------------------------------------------- the lens: depth of field, glow, grade */
function lens(canvas, scene, camera, look) {
  const W = canvas.width, H = canvas.height, r = new T.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance" });
  r.setPixelRatio(1); r.setSize(W, H, false); r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap; r.toneMapping = T.NoToneMapping;
  const main = new T.WebGLRenderTarget(W, H, { type: T.HalfFloatType, samples: 4 }); main.depthTexture = new T.DepthTexture(W, H, T.UnsignedIntType);
  const small = [0, 1].map(() => new T.WebGLRenderTarget(W >> 2, H >> 2, { type: T.HalfFloatType }));
  const quad = new T.Mesh(new T.PlaneGeometry(2, 2)), flat = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), stage = new T.Scene(); quad.frustumCulled = false; stage.add(quad);
  const vs = "varying vec2 u; void main(){ u = uv; gl_Position = vec4(position.xy, 0., 1.); }", make = (fs, un) => new T.ShaderMaterial({ vertexShader: vs, fragmentShader: "varying vec2 u;" + fs, uniforms: un, depthTest: false, depthWrite: false });
  const blur = make("uniform sampler2D a; uniform vec2 d; uniform float cut; void main(){ vec3 c = vec3(0.); float n = 0.; for (int i = -7; i <= 7; i++) { float w = exp(-float(i*i)/22.); vec3 s = min(texture2D(a, u + d * float(i)).rgb, vec3(6.)); c += w * max(s - cut, 0.); n += w; } gl_FragColor = vec4(c / n, 1.); }", { a: { value: null }, d: { value: new T.Vector2() }, cut: { value: 0 } });
  const last = make(`uniform sampler2D a, b, z; uniform float near, far, focus, soft, glow, dark, wide, film; uniform vec3 lift, tint; uniform vec2 px;
    float away(vec2 p){ float d = texture2D(z, p).x; return near * far / (far - d * (far - near)); }
    float coc(float d){ return clamp(abs(d - focus) / d * soft, 0., 1.); }
    vec3 curve(vec3 x){ return clamp((x * (2.51 * x + .03)) / (x * (2.43 * x + .59) + .14), 0., 1.); }
    void main(){ float d0 = away(u), c0 = coc(d0); vec3 c = texture2D(a, u).rgb; float n = 1.;
      if (soft > 0.) { for (int i = 1; i < 34; i++) { float f = float(i), g = f * 2.39996, q = sqrt(f / 34.) * 22.; vec2 p = u + vec2(cos(g), sin(g)) * q * px; float d = away(p), k = coc(d); if (d > d0) k = min(k, c0); float w = smoothstep(q - 2., q + 2., k * 22.); c += min(texture2D(a, p).rgb, vec3(5.)) * w; n += w; } c /= n; }
      c += texture2D(b, u).rgb * glow; c *= tint; c = film > .5 ? curve(c * .92) : clamp(c, 0., 1.);
      float v = length((u - vec2(.5, .52)) * vec2(.9, 1.)); c *= 1. - dark * smoothstep(.25, .82, v); c = c * (1. - lift) + lift;
      c = mix(c * 12.92, 1.055 * pow(max(c, vec3(0.)), vec3(1. / 2.4)) - .055, step(.0031308, c));
      gl_FragColor = vec4(c + (fract(sin(dot(gl_FragCoord.xy, vec2(12.98, 78.23))) * 43758.5) - .5) * .012, 1.); }`,
  { a: { value: main.texture }, b: { value: small[0].texture }, z: { value: main.depthTexture }, near: { value: 0.1 }, far: { value: 200 }, focus: { value: 8 }, soft: { value: 0 }, glow: { value: look.glow }, dark: { value: look.dark }, wide: { value: 1 }, film: { value: look.film ? 1 : 0 }, lift: { value: new T.Color(look.lift || "#000000") }, tint: { value: new T.Color(look.tint || "#ffffff") }, px: { value: new T.Vector2(1 / W, 1 / H) } });
  const pass = (m, target) => { quad.material = m; r.setRenderTarget(target); r.render(stage, flat); };
  return { r, draw(focus, soft) {
    r.setRenderTarget(main); r.render(scene, camera);
    blur.uniforms.a.value = main.texture; blur.uniforms.cut.value = look.cut ?? 0.85; blur.uniforms.d.value.set(2.2 / (W >> 2), 0); pass(blur, small[1]);
    blur.uniforms.a.value = small[1].texture; blur.uniforms.cut.value = 0; blur.uniforms.d.value.set(0, 2.2 / (H >> 2)); pass(blur, small[0]);
    const u = last.uniforms; u.near.value = camera.near; u.far.value = camera.far; u.focus.value = focus; u.soft.value = soft; pass(last, null);
  } };
}
function studioLight(r, panels) { // soft reflections from a few glowing panels
  const s = new T.Scene(); s.background = new T.Color(panels.back);
  panels.list.forEach(([c, i, x, y, z, w, h]) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(i), side: T.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); s.add(m); });
  const p = new T.PMREMGenerator(r), t = p.fromScene(s, 0.05).texture; p.dispose(); return t;
}
function lamp(scene, color, power, from, to, o = {}) {
  const l = new T.SpotLight(color, power, o.far || 60, o.angle || 0.7, o.soft ?? 0.8, o.decay ?? 1); l.position.set(...from); l.target.position.set(...to); scene.add(l, l.target);
  if (o.shadow) { l.castShadow = true; l.shadow.mapSize.set(2048, 2048); l.shadow.bias = -0.0006; l.shadow.normalBias = 0.035; l.shadow.radius = o.radius || 5; l.shadow.camera.near = 1; }
  return l;
}
