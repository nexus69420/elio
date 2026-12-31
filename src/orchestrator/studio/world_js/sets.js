/* The four worlds: who is in them, what stands around, where the camera can go. */
const CAST = {
  nila: { skin: "#d99a6c", hair: "#2b1712", style: "bun", band: "#ff6b5e", top: "#e9a12f", trim: "#d98a1c", cuff: "#d98a1c", wear: "hoodie", iris: "#5b3419", lip: "#a03f3f", blush: "rgba(255,110,90,.55)", glasses: "#7a2436", lashes: true, noseColor: "#cf8a5c" },
  momo: { skin: "#63c7b2", lid: "#4fae9b", hair: "#2f7f73", brow: "#256a60", iris: "#ffb338", lip: "#1f5a52", head: { w: 1.12, h: 1.32, d: 1.0, square: 2.3, jaw: 0, pear: 0.17 }, eye: { r: 0.3, yaw: 0.34, y: 0.2 }, mouthY: -0.24, arm: { r: 0.17, len: 0.78 }, creature: { lift: 1.2, arm: 0.95, reach: 0.98, horn: "#ffe2a8", belly: "#a9e6d4", spot: "#3fa592" }, blush: "rgba(255,130,120,.5)", chest: { w: 1.12, h: 1.25, d: 0.8 }, bare: true },
  golu: { skin: "#f0b48c", hair: "#3a2430", style: "swoop", top: "#ef5d4c", trim: "#fff3dc", wear: "tee", bare: true, iris: "#2f5d8c", lip: "#7a2b2b", brow: "#3a2430", noseColor: "#e99b77", chest: { w: 0.72, h: 1.2, d: 0.5 }, arm: { r: 0.165, len: 0.84 }, legs: { len: 0.72, color: "#355a86", shoe: "#fff3dc", r: 0.2, gap: 0.28 }, eye: { r: 0.29, yaw: 0.34, y: 0.07, tall: 1.18 } },
  papa: { skin: "#b57a52", hair: "#201517", style: "balding", moustache: true, top: "#3f6b57", trim: "#e7d9b8", wear: "shirt", iris: "#3a2114", lip: "#5f2a25", brow: "#1c1214", browSize: 1.35, noseColor: "#a86c46", nose: 0.17, head: { w: 1.02, h: 0.98, square: 2.4, jaw: -0.02 }, chest: { w: 0.98, h: 1.25, d: 0.72 } },
  mummy: { skin: "#c48a60", hair: "#1c1215", style: "bun", band: "#ff8fab", bindi: true, earring: true, bangles: true, top: "#a3264f", trim: "#f0a92e", wear: "saree", bare: true, browSize: 0.72, iris: "#3a2114", lip: "#96272f", lashes: true, noseColor: "#b77b52" },
  didi: { skin: "#d2976c", hair: "#1d1216", style: "long", earring: true, top: "#e3b431", trim: "#fff0c2", wear: "kurta", browSize: 0.72, iris: "#4b2a17", lip: "#98363a", lashes: true, noseColor: "#c4875c" },
  bhai: { skin: "#c98b60", hair: "#1b1315", style: "swoop", top: "#2f62c9", trim: "#2552ad", cuff: "#2552ad", wear: "hoodie", iris: "#3f2415", lip: "#7f332f", noseColor: "#ba7b52" },
};
Object.assign(CAST, { // the rest of the 3D cast; a creature's other colours come from its main one
  dabbu: { skin: "#ffc145", iris: "#4a2c6b", head: { w: 1.14, h: 0.98, d: 0.95, square: 6.5, jaw: 0 }, eye: { r: 0.28, yaw: 0.4, y: 0.1 }, mouthY: -0.2, arm: { r: 0.15, len: 0.6 }, creature: { kind: "box", lift: 0.98, arm: 0.72, reach: 0.95, tape: "#fff4d6", stamp: "#ef4a62" }, blush: "rgba(255,110,90,.5)", chest: { w: 1.2, h: 1.1, d: 0.8 }, bare: true },
  kiki: { skin: "#b9a5ea", iris: "#7fd36b", slit: 0.62, head: { w: 1.14, h: 1.06, d: 1.0, square: 2.35, jaw: 0, pear: 0.06 }, eye: { r: 0.3, yaw: 0.38, y: 0.12 }, mouthY: -0.36, arm: { r: 0.15, len: 0.66 }, creature: { kind: "cat", lift: 1.02, arm: 0.72, reach: 0.95, inner: "#ff9db5" }, blush: "rgba(255,130,150,.45)", chest: { w: 1.12, h: 1.1, d: 0.8 }, bare: true, lashes: true },
  bolt: { skin: "#5fa8ee", iris: "#ff8a3d", head: { w: 1.06, h: 0.98, d: 0.92, square: 4, jaw: 0 }, eye: { r: 0.29, yaw: 0.38, y: 0.16 }, mouthY: -0.22, arm: { r: 0.14, len: 0.66 }, creature: { kind: "robot", lift: 0.98, arm: 0.72, reach: 0.95 }, chest: { w: 1.12, h: 1.1, d: 0.8 }, bare: true },
});
CAST.kabir = { ...CAST.bhai };
const shade = (c, by) => { const k = new T.Color(c), h = {}; k.getHSL(h, T.SRGBColorSpace); return "#" + k.setHSL(h.h, h.s, clamp(h.l * by), T.SRGBColorSpace).getHexString(); };
const blend = (c, to, k) => "#" + new T.Color(c).lerp(new T.Color(to), k).getHexString();
/** A cast member in the colour and extra they were given. In their own colour they are exactly as designed. */
function dressed(w) {
  const base = CAST[w.character], c = w.color || (base.creature ? base.skin : base.top), own = c === (base.creature ? base.skin : base.top), o = { ...base, outfit: w.outfit };
  if (base.creature && (!own || base.creature.kind)) {
    const h = {}; new T.Color(c).getHSL(h, T.SRGBColorSpace); const line = h.l > 0.34 ? shade(c, 0.36) : blend(c, "#ffffff", 0.5); // brows and lips stay readable on a dark skin
    Object.assign(o, { skin: c, lid: shade(c, 0.84), brow: line, lip: line, hair: shade(c, 0.6), creature: { ...base.creature, belly: blend(c, "#ffffff", 0.5), spot: shade(c, 0.72), dark: shade(c, 0.45) } });
  } else if (!base.creature && !own) Object.assign(o, { top: c, trim: shade(c, 0.88), cuff: shade(c, 0.88) });
  if (base.creature) o.top = o.skin; // no sleeves
  o.glasses = w.outfit === "glasses" ? base.glasses || "#2d2a3a" : undefined;
  return o;
}
const TOON_BLOCK = { block: true, head: { w: 1.0, h: 0.98, d: 0.95, square: 3, jaw: 0 }, chest: { w: 0.62, h: 1.1, d: 0.46 }, arm: { r: 0.185, len: 0.62 }, hand: 0.95 };
const TOWN = [
  { skin: "#f2b98f", hair: "#1fa08a", band: "#ffe9b0", style: "beanie", top: "#ff8a3d", neck: "#e8a87c", legs: { color: "#3c4a78", shoe: "#ffffff" } },
  { skin: "#8f5b3e", hair: "#2a1a1c", style: "tuft", top: "#7a5cd6", legs: { color: "#2f3550", shoe: "#ffd45c" } },
  { skin: "#e9ab80", hair: "#8c3f2a", style: "bob", top: "#3fa7e0", legs: { color: "#f3efe6", shoe: "#e4574c" } },
  { skin: "#c98a5c", hair: "#e4574c", style: "cap", top: "#5cb85a", legs: { color: "#5a4636", shoe: "#2b2530" } },
  { skin: "#6f4530", hair: "#f0c33c", style: "beanie", top: "#e85d8a", legs: { color: "#33415f", shoe: "#ffffff" } },
  { skin: "#f4c7a2", hair: "#54381f", style: "tuft", top: "#f4d35e", legs: { color: "#7c4a3a", shoe: "#ffffff" } },
].map((c) => ({ ...TOON_BLOCK, ...c, legs: { len: 0.6, r: 0.23, gap: 0.31, ...c.legs } }));

const plane = (w, h, map, o = {}) => new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ map, ...o }));
function sky(w, h, draw, x, y, z, scene, o) { const c = paint(1024, Math.round(1024 * h / w)); draw(c.g, c.w, c.h); const m = plane(w, h, c.map, o); m.position.set(x, y, z); scene.add(m); return m; }
const stops = (g, h, list) => { const a = g.createLinearGradient(0, 0, 0, h); list.forEach(([p, c]) => a.addColorStop(p, c)); return a; };
function pot(p, x, y, z, k = 1, color = "#d9694a", seed = 3) {
  const g = group(p, x, y, z), r = seeded(seed); g.scale.setScalar(k); put(tube(0.34, 0.25, 0.5), mat(color), g, 0, 0.25, 0);
  for (let i = 0; i < 9; i++) { const a = i * 2.4, l = 0.5 + r() * 0.5; put(ball(0.5, 16), mat(i % 2 ? "#3f8f5a" : "#5cb270"), group(g, Math.cos(a) * 0.12, 0.55, Math.sin(a) * 0.12), Math.cos(a) * 0.2, l * 0.5, Math.sin(a) * 0.2, { s: [0.2, l, 0.1], r: [Math.sin(a) * 0.5, -a, -Math.cos(a) * 0.5] }); }
  return g;
}
function mug(p, x, y, z, c = "#ff7a59") { const g = group(p, x, y, z); put(tube(0.24, 0.21, 0.42), mat(c), g, 0, 0.21, 0); put(new T.TorusGeometry(0.13, 0.04, 10, 24), mat(c), g, 0.25, 0.22, 0); put(new T.CylinderGeometry(0.19, 0.19, 0.02, 24), mat("#5a2f1c"), g, 0, 0.42, 0, { line: false }); return g; }
function books(p, x, y, z, seed = 2) { const g = group(p, x, y, z), r = seeded(seed), c = ["#e4574c", "#f2b441", "#3f7fd0", "#6b4fb8", "#2f9e83"]; let h = 0; for (let i = 0; i < 4; i++) { const t = 0.14 + r() * 0.08; put(roundBox(1.0 + r() * 0.3, t, 0.8, 0.03), mat(c[(i + seed) % 5]), g, r() * 0.1, h + t / 2, 0, { r: [0, r() * 0.5 - 0.25, 0] }); h += t; } g.userData.top = h; return g; }

/* the in-world screen: whatever the script says needs showing */
function screen(parent, w, h, x, y, z, frame, o = {}) {
  const g = group(parent, x, y, z), c = paint(1120, Math.round(1120 * h / w));
  put(roundBox(w + 0.36, h + 0.36, 0.3, 0.16), mat(frame, { rough: 0.4 }), g, 0, 0, -0.17);
  const face = plane(w, h, c.map); face.material.color.setScalar(o.power || 1); face.position.z = 0.012; g.add(face);
  return { g, c, face, w, h };
}

const WORLDS = {};

/* ---------------------------------------------------------------- 1. two friends, one desk, late */
WORLDS["night-desk"] = {
  look: { name: "clay" }, lens: { glow: 0.42, dark: 0.55, film: true, cut: 0.95, tint: "#fff4e8" }, soft: 2.4,
  build(S, D) {
    const { scene } = S; scene.background = new T.Color("#070a1c"); scene.fog = new T.Fog("#0a0f2a", 22, 52);
    scene.environment = studioLight(S.r, { back: "#0b1030", list: [["#ffb067", 5, -6, 5, 6, 5, 4], ["#5f7dff", 3, 7, 4, -5, 5, 8], ["#22306e", 2.2, 0, 9, 0, 10, 10]] });
    scene.add(new T.HemisphereLight("#5a6cc8", "#3a1c14", 0.5));
    lamp(scene, "#ffb469", 118, [-6.4, 6.6, 9], [0.2, 1.6, 0], { shadow: true, angle: 0.62, radius: 7 });
    lamp(scene, "#6f8dff", 95, [6.5, 7, -4.4], [0, 1.8, 0.5], { angle: 0.8 }); lamp(scene, "#8a7bff", 44, [-6.5, 6, -4.4], [-1, 2, 0], { angle: 0.7 });
    sky(26, 20, (g, w, h) => {
      g.fillStyle = stops(g, h, [[0, "#060a22"], [0.55, "#142057"], [0.8, "#3a3a86"], [1, "#6b4a8c"]]); g.fillRect(0, 0, w, h); const r = seeded(4);
      for (let i = 0; i < 150; i++) { g.globalAlpha = 0.25 + r() * 0.7; g.fillStyle = "#fff"; g.beginPath(); g.arc(r() * w, r() * h * 0.6, r() * 1.9, 0, 7); g.fill(); } g.globalAlpha = 1;
      g.fillStyle = "#ffe9bd"; g.beginPath(); g.arc(w * 0.72, h * 0.2, 42, 0, 7); g.fill(); g.fillStyle = "#101a4a"; g.beginPath(); g.arc(w * 0.745, h * 0.185, 36, 0, 7); g.fill();
      for (let i = 0; i < 24; i++) { const x = i * w / 24 + r() * 10, t = h * (0.5 + r() * 0.2), b = w / 22; g.fillStyle = ["#0d1236", "#11183f", "#0a0e2b"][i % 3]; g.fillRect(x, t, b, h); for (let k = 0; k < 26; k++) if (r() > 0.5) { g.fillStyle = r() > 0.3 ? "#ffcf7a" : "#8fb4ff"; g.fillRect(x + 6 + (k % 3) * 12, t + 12 + Math.floor(k / 3) * 19, 6, 9); } }
    }, 0, 4.5, -9, scene, { fog: false });
    const wood = mat("#7a4326", { rough: 0.5, coat: 0.3 }), wall = mat("#27306b"), room = group(scene);
    put(roundBox(26, 0.36, 3.2, 0.12), wood, room, 0, -0.18, 2.3); put(roundBox(26, 6, 0.4, 0.1), mat("#5f3220", { rough: 0.6 }), room, 0, -3.3, 3.35);
    for (let i = -2; i <= 2; i++) { put(roundBox(4.4, 1.5, 0.12, 0.08), mat("#6e3b25", { rough: 0.55 }), room, i * 4.8, -1.35, 3.56); put(ball(0.13, 14), mat("#ffc56b", { metal: 0.6, rough: 0.3 }), room, i * 4.8, -1.2, 3.68); }
    [-7.6, 7.6].forEach((x) => put(roundBox(0.5, 18, 0.5, 0.1), wall, room, x, 5, -6)); [-1.2, 11].forEach((y) => put(roundBox(18, 0.5, 0.6, 0.1), wall, room, 0, y, -6)); put(roundBox(0.3, 14, 0.4, 0.1), wall, room, 0, 5, -6);
    S.panel = screen(scene, 5.7, 4.75, 0, 6.35, -2.1, "#e9a15a", { power: 1.15 }); S.panel.g.rotation.x = 0.07;
    [-1.8, 1.8].forEach((x) => put(tube(0.1, 0.1, 5.2, 14), mat("#141a44"), scene, x, 1.7, -2.3));
    S.glowLight = new T.PointLight("#7da4ff", 16, 12, 1.2); S.glowLight.position.set(0, 5, 0.6); scene.add(S.glowLight);
    const l = group(scene, -3.35, 0, 1.75); put(tube(0.42, 0.5, 0.14), mat("#e4574c"), l, 0, 0.07, 0); put(pill(0.06, 1.35), mat("#e4574c"), l, 0.1, 0.8, 0, { r: [0, 0, -0.14] }); put(new T.ConeGeometry(0.5, 0.62, 32, 1, true), mat("#e4574c", { side: 1 }), l, 0.36, 1.62, 0.05, { r: [0.1, 0, 0.55] }); put(ball(0.21, 18), new T.MeshBasicMaterial({ color: new T.Color("#ffd9a0").multiplyScalar(3) }), l, 0.45, 1.45, 0.05, { cast: false });
    const pl = new T.PointLight("#ffb062", 9, 6, 1.4); pl.position.set(-2.7, 1.2, 2.1); scene.add(pl);
    pot(scene, 3.45, 0, 1.8, 1.05, "#7f8cff"); mug(scene, 0.72, 0, 2.6, "#ff7a59"); const b = books(scene, 2.3, 0, 2.95, 1); b.rotation.y = -0.3; b.scale.setScalar(0.8);
    const lap = S.laptop = group(scene, -1.35, 0, 2.55); lap.rotation.y = 0.2; put(roundBox(1.55, 0.07, 1.0, 0.03), mat("#9aa3bd", { metal: 0.5, rough: 0.35 }), lap, 0, 0.05, 0); lap.scale.setScalar(0.82); put(roundBox(1.55, 0.95, 0.06, 0.03), mat("#aab2ca", { metal: 0.5, rough: 0.35 }), lap, 0, 0.5, 0.6, { r: [0.28, 0, 0] });
    const r = seeded(8); S.dust = Array.from({ length: 26 }, (_, i) => { const m = put(ball(0.012 + r() * 0.016, 8), new T.MeshBasicMaterial({ color: "#ffcf95", transparent: true, opacity: 0.55 }), scene, 0, 0, 0, { cast: false }); m.userData = [r() * 10 - 5, r() * 3.4 - 0.5, r() * 5 - 1, r() * 6]; return m; });
    S.actors = D.cast.map((w, i) => {
      const a = person(scene, { ...dressed(w), id: i }), k = D.cast.length > 1 ? (i ? 1 : -1) : 0;
      a.root.position.set(1.72 * k, a.o.creature ? 0 : -0.05, 0.05); a.root.rotation.y = -0.3 * k; return a;
    });
  },
  tick(S, t) { S.dust.forEach((m) => { const [x, y, z, p] = m.userData; m.position.set(x + sway(t * 0.3, p) * 0.8, y + ((t * 0.12 + p) % 1.5), z); }); S.glowLight.intensity = 15 + sway(t * 3, 2) * 1.2; },
  shot(S, s, p, face) {
    const x = s.who ? 1 : -1, f = face(s.who);
    if (s.cam === "two") return [V(0.25 - p * 0.5, 3.1, 25.4 - p * 1.1), V(0, 2.95, 0), 28, 22, 0.4];
    if (s.cam === "screen") return [V(-1.6 + p * 0.7, 4.9, 20.6 - p), V(0, 5.75, -2), 26, 19, 1.4];
    if (s.cam === "over") return [V(-x * 4.6, 2.5, 11.2 - p * 0.6), V(f.x + x * 0.25, f.y - 0.45, 0), 27, 12, 2.4];
    if (s.cam === "tight") return [V(f.x - x * 1.1, f.y + 0.1, 9.4 - p * 0.7), V(f.x - x * 0.28, f.y - 0.42, 0), 28, 8.8, 2.4];
    return [V(f.x - x * 2.1, f.y - 0.1, 11.6 - p * 0.8), V(f.x, f.y - 0.5, 0), 28, 11.2, 2.4];
  },
  aim: { screen: [0, 6.2, -1.6], down: [-0.2, 0.2, 2.6], side: [-6, 3, 4], up: [2, 8, 4] },
};

/* ---------------------------------------------------------------- a tiny pet on a big sunny desk */
WORLDS["desk-pet"] = {
  look: { name: "clay" }, lens: { glow: 0.12, dark: 0.26, film: true, cut: 1.15, tint: "#fffaf2" }, soft: 2.2, snap: 1.3, reads: ["wide", "two", "screen"],
  build(S, D) {
    const { scene } = S; scene.background = new T.Color("#8fc4b4");
    scene.environment = studioLight(S.r, { back: "#3f5650", list: [["#fff3dc", 2.6, -7, 6, 6, 5, 5], ["#d8ecff", 1.2, 7, 5, 3, 4, 7], ["#ffffff", 0.7, 0, 9, 0, 8, 8]] });
    scene.add(new T.HemisphereLight("#f4fbff", "#d9a877", 0.5));
    lamp(scene, "#ffdcaa", 66, [-7, 9.5, 9], [0, 1, 0], { shadow: true, angle: 0.62, radius: 5 }); lamp(scene, "#bfdcff", 16, [8, 6, 5], [0, 1.5, 0], { angle: 0.8 });
    sky(30, 24, (g, w, h) => { // the wall, with the window's light falling across it
      g.fillStyle = stops(g, h, [[0, "#5fa796"], [1, "#3f8577"]]); g.fillRect(0, 0, w, h); g.save(); g.transform(1, 0, -0.32, 1, w * 0.3, 0); g.fillStyle = "#ffe9ae4d";
      [0, 1].forEach((x) => [0, 1].forEach((y) => g.fillRect(w * (0.12 + x * 0.17), h * (0.2 + y * 0.2), w * 0.155, h * 0.185))); g.restore();
    }, 0, 5, -8, scene, { fog: false });
    put(roundBox(34, 0.5, 15, 0.12), mat("#e3b27d", { rough: 0.5, coat: 0.25 }), scene, 0, -0.25, -0.6);
    S.panel = screen(scene, 5.9, 4.3, 0, 6.5, -3.0, "#f2eee6", { power: 1.05 }); S.panel.g.rotation.x = 0.04;
    put(tube(0.34, 0.42, 4.2), mat("#d9d5cc", { metal: 0.2 }), scene, 0, 2.1, -3.5); put(roundBox(3.6, 0.16, 2.0, 0.08), mat("#d9d5cc", { metal: 0.2 }), scene, 0, 0.08, -3.4);
    const keys = group(scene, 0, -0.06, 3.9); put(roundBox(8.4, 0.16, 2.5, 0.07), mat("#ddd7ca"), keys, 0, 0.08, 0);
    for (let r = 0; r < 3; r++) for (let i = 0; i < 11; i++) put(roundBox(0.62, 0.14, 0.62, 0.06), mat((i * 5 + r * 3) % 17 === 0 ? "#ff8a4c" : "#fffdf8"), keys, (i - 5) * 0.73 + (r - 1) * 0.1, 0.2, (r - 1) * 0.74);
    const m = mug(scene, -3.0, 0, -0.5, "#ef6f5e"); m.scale.setScalar(3.6); m.rotation.y = 2.6;
    const cup = group(scene, 3.05, 0, -0.9); put(tube(0.72, 0.66, 1.5), mat("#4f7fd6"), cup, 0, 0.75, 0);
    [["#ffc83d", -0.3, 0.16], ["#ef4a62", 0.08, -0.08], ["#57b46a", 0.34, -0.2], ["#fffdf8", -0.05, 0.05]].forEach(([c, x, a], i) => { const p = group(cup, x, 0.4, (i % 2) * 0.24 - 0.1); p.rotation.z = a; put(tube(0.105, 0.105, 2.3, 8), mat(c), p, 0, 1.15, 0); put(new T.ConeGeometry(0.1, 0.26, 10), mat("#f0d2a4"), p, 0, 2.42, 0); });
    const pad = group(scene, 2.75, 0, 1.35); pad.rotation.y = -0.25; put(roundBox(1.25, 0.3, 1.25, 0.03), mat("#ff9ec0"), pad, 0, 0.15, 0); put(roundBox(1.25, 0.03, 1.25, 0.01), mat("#ffb5d0"), pad, 0.03, 0.32, 0.02, { r: [0, 0.06, 0] });
    pot(scene, -4.1, 0, -2.6, 2.3, "#f2eee6", 5);
    const clip = group(scene, -2.5, 0.05, 1.7); clip.rotation.set(Math.PI / 2, 0, 0.6); [[0.2, 0.5], [0.13, 0.36]].forEach(([r, l]) => { [-1, 1].forEach((k) => put(pill(0.03, l), mat("#aab2ca", { metal: 0.7, rough: 0.3 }), clip, k * r, 0, 0)); put(new T.TorusGeometry(r, 0.03, 8, 20, Math.PI), mat("#aab2ca", { metal: 0.7, rough: 0.3 }), clip, 0, l / 2, 0); });
    S.actors = D.cast.map((w, i) => {
      const o = dressed(w), k = D.cast.length > 1 ? (i ? 1 : -1) : 0, small = !o.creature;
      if (small) o.legs = { len: 0.55, color: "#39466e", shoe: "#fff3dc", r: 0.21, gap: 0.27 }; else o.feet = true;
      const a = person(scene, { ...o, id: i }); a.hipY = small ? 1.08 : 0.2; if (small) a.root.scale.setScalar(0.74);
      a.root.position.set(1.42 * k, 0, 0.4); a.root.rotation.y = -0.3 * k; return a;
    });
  },
  tick(S, t, D) { // a hop as they take over the talking
    S.actors.forEach((a, i) => { let y = 0; D.shots.filter((s) => s.who === i).forEach((s, n) => { const d = (t - s.s) / 0.4; if (n % 2 && d > 0 && d < 1) y = Math.sin(d * Math.PI) * 0.3; }); a.root.position.y = y; });
  },
  shot(S, s, p, face) {
    const f = face(s.who), x = S.actors.length > 1 ? (s.who ? 1 : -1) : -1;
    if (s.cam === "wide") return [V(1.5 - p * 1.1, 3.9, 22.4 - p * 1.4), V(0, 3.1, 0), 28, 21.2, 0.6];
    if (s.cam === "two") return [V(0.5 - p * 0.9, 3.5, 21.6 - p * 1.2), V(0, 2.5, 0), 28, 20.6, 1.0];
    if (s.cam === "screen") return [V(-1.5 + p * 0.7, 4.5, 20.4 - p), V(0, 5.1, -1.6), 26, 20.5, 1.0];
    if (s.cam === "over") return [V(-x * 4.4, f.y + 0.8, 12.6 - p * 0.7), V(f.x + x * 0.2, f.y - 0.35, 0), 27, 13.2, 2];
    if (s.cam === "low") return [V(f.x + x * 2.4, 0.95, 13.2 - p * 0.9), V(f.x, f.y + 0.1, 0), 29, 12.8, 2];
    if (s.cam === "tight") return [V(f.x - x * 0.8, f.y + 0.4, 10.8 - p * 0.8), V(f.x, f.y - 0.3, 0), 28, 10, 2.2];
    return [V(f.x - x * 1.7, f.y + 0.9, 14 - p * 1.1), V(f.x, f.y - 0.35, 0), 28, 13.4, 2];
  },
  aim: { screen: [0, 6, -2.4], down: [-0.4, 0, 3], side: [-6, 2, 4], up: [2, 8, 4] },
};

/* ---------------------------------------------------------------- 2. one unlucky man, one room */
const PROPS = {
  cash: (g) => { for (let i = 0; i < 4; i++) { put(roundBox(1.1, 0.16, 0.6, 0.04), mat("#57b46a"), g, (i % 2) * 0.06, 0.1 + i * 0.18, 0, { r: [0, (i - 1.5) * 0.12, 0] }); } put(roundBox(0.24, 0.78, 0.63, 0.04), mat("#fff3dc"), g, 0.02, 0.4, 0); },
  clock: (g) => { put(tube(0.62, 0.62, 0.26), mat("#ef5d4c"), g, 0, 0.75, 0, { r: [Math.PI / 2, 0, 0] }); put(tube(0.5, 0.5, 0.05), mat("#fffaf0"), g, 0, 0.75, 0.13, { r: [Math.PI / 2, 0, 0], line: false }); g.userData.hands = [0.3, 0.42].map((l) => { const h = group(g, 0, 0.75, 0.19); put(roundBox(0.07, l, 0.03, 0.01), mat("#2b1f2e"), h, 0, l / 2, 0, { line: false }); return h; }); [-0.35, 0.35].forEach((x) => { put(ball(0.2, 16), mat("#f2b441"), g, x, 1.36, 0); put(pill(0.06, 0.2), mat("#2b1f2e"), g, x, 0.12, 0); }); },
  phone: (g) => { put(roundBox(0.72, 1.4, 0.14, 0.1), mat("#2b2f4a"), g, 0, 0.75, 0, { r: [-0.15, 0, 0] }); put(roundBox(0.6, 1.2, 0.03, 0.02), mat("#7fd3ff"), g, 0, 0.76, 0.09, { r: [-0.15, 0, 0], line: false }); [["#ffffff", 0.95], ["#ffffff", 0.7]].forEach(([c, y]) => put(roundBox(0.44, 0.15, 0.03, 0.02), mat(c), g, 0, y, 0.12 - (y - 0.7) * 0.12, { r: [-0.15, 0, 0], line: false })); },
  laptop: (g) => { put(roundBox(1.5, 0.1, 1, 0.04), mat("#b9c2d8"), g, 0, 0.06, 0.2); put(roundBox(1.5, 1, 0.09, 0.04), mat("#8d97b3"), g, 0, 0.58, -0.38, { r: [-0.22, 0, 0] }); put(roundBox(1.34, 0.82, 0.03, 0.02), mat("#35c2a5"), g, 0, 0.59, -0.32, { r: [-0.22, 0, 0], line: false }); },
  coffee: (g) => { const m = mug(g, 0, 0, 0, "#fff3dc"); m.scale.setScalar(2.1); },
  book: (g) => { const b = books(g, 0, 0, 0, 3); b.scale.setScalar(1.15); },
  heart: (g) => { const s = new T.Shape(); s.moveTo(0, -0.6); s.bezierCurveTo(-1.1, 0.1, -0.75, 0.85, 0, 0.35); s.bezierCurveTo(0.75, 0.85, 1.1, 0.1, 0, -0.6); put(new T.ExtrudeGeometry(s, { depth: 0.24, bevelSize: 0.09, bevelThickness: 0.1, bevelSegments: 4, curveSegments: 20 }), mat("#ef4a62"), g, 0, 0.9, -0.12); },
  star: (g) => { const s = new T.Shape(); for (let i = 0; i < 10; i++) { const a = Math.PI / 2 + i * Math.PI / 5, r = i % 2 ? 0.34 : 0.76; s[i ? "lineTo" : "moveTo"](Math.cos(a) * r, Math.sin(a) * r); } s.closePath(); put(new T.ExtrudeGeometry(s, { depth: 0.2, bevelSize: 0.07, bevelThickness: 0.08, bevelSegments: 3 }), mat("#ffc83d"), g, 0, 0.85, -0.1); },
  trophy: (g) => { put(roundBox(0.8, 0.3, 0.6, 0.05), mat("#5a3a4a"), g, 0, 0.15, 0); put(tube(0.1, 0.18, 0.4), mat("#ffc83d"), g, 0, 0.48, 0); put(tube(0.5, 0.2, 0.75), mat("#ffc83d"), g, 0, 1.0, 0); [-1, 1].forEach((k) => put(new T.TorusGeometry(0.22, 0.06, 10, 24), mat("#ffc83d"), g, k * 0.5, 1.08, 0)); },
  bulb: (g) => { put(ball(0.52, 28), mat("#ffe27a", { glow: 0.5 }), g, 0, 1.0, 0); put(tube(0.26, 0.2, 0.36), mat("#8d97b3"), g, 0, 0.38, 0); [0, 1, 2, 3, 4].forEach((i) => { const a = Math.PI * (i / 4); put(pill(0.05, 0.2), mat("#ffc83d"), g, Math.cos(a) * 0.85, 1.0 + Math.sin(a) * 0.85, 0, { r: [0, 0, a - Math.PI / 2] }); }); },
  box: (g) => { put(roundBox(1.1, 0.8, 0.9, 0.05), mat("#d99a5b"), g, 0, 0.4, 0); put(roundBox(0.2, 0.82, 0.92, 0.02), mat("#f4d9a8"), g, 0, 0.41, 0, { line: false }); },
  gift: (g) => { put(roundBox(1.05, 0.75, 0.95, 0.06), mat("#7a5cd6"), g, 0, 0.38, 0); put(roundBox(1.16, 0.22, 1.05, 0.05), mat("#8f73ea"), g, 0, 0.82, 0); put(roundBox(0.2, 0.96, 1.08, 0.03), mat("#ffc83d"), g, 0, 0.48, 0, { line: false }); [-1, 1].forEach((k) => put(new T.TorusGeometry(0.2, 0.07, 10, 22), mat("#ffc83d"), g, 0.2 * k, 1.08, 0, { r: [0, 0, 0.4 * k] })); },
  house: (g) => { put(roundBox(1.2, 0.85, 0.9, 0.04), mat("#ffe3b8"), g, 0, 0.42, 0); put(new T.ConeGeometry(1.0, 0.7, 4).rotateY(Math.PI / 4), mat("#ef5d4c"), g, 0, 1.18, 0, { s: [1.05, 1, 0.85] }); put(roundBox(0.3, 0.5, 0.06, 0.02), mat("#355a86"), g, 0, 0.26, 0.46); },
  car: (g) => { put(roundBox(1.8, 0.45, 0.85, 0.16), mat("#3fa7e0"), g, 0, 0.42, 0); put(roundBox(1.05, 0.42, 0.75, 0.16), mat("#dff3ff"), g, -0.05, 0.8, 0); [-0.55, 0.55].forEach((x) => [-0.4, 0.4].forEach((z) => put(tube(0.23, 0.23, 0.16), mat("#2b1f2e"), g, x, 0.22, z, { r: [Math.PI / 2, 0, 0] }))); },
  plant: (g) => pot(g, 0, 0, 0, 1.25, "#ef8b4c", 6),
  camera: (g) => { put(roundBox(1.2, 0.8, 0.5, 0.12), mat("#3b4266"), g, 0, 0.45, 0); put(tube(0.32, 0.34, 0.4), mat("#23283f"), g, 0, 0.45, 0.35, { r: [Math.PI / 2, 0, 0] }); put(ball(0.22, 20), mat("#7fd3ff"), g, 0, 0.45, 0.5, { s: [1, 1, 0.4] }); put(roundBox(0.34, 0.2, 0.3, 0.05), mat("#ef5d4c"), g, -0.32, 0.92, 0); },
  mic: (g) => { put(tube(0.36, 0.42, 0.12), mat("#3b4266"), g, 0, 0.06, 0); put(pill(0.06, 0.8), mat("#3b4266"), g, 0, 0.5, 0); put(pill(0.3, 0.34), mat("#b9c2d8"), g, 0, 1.2, 0); put(new T.TorusGeometry(0.31, 0.05, 8, 24), mat("#ffc83d"), g, 0, 1.15, 0, { r: [Math.PI / 2, 0, 0] }); },
  food: (g) => { put(tube(0.72, 0.36, 0.5), mat("#3fa7e0"), g, 0, 0.27, 0); put(ball(0.62, 24), mat("#fff3dc"), g, 0, 0.45, 0, { s: [1, 0.55, 1] }); [[-0.25, "#ef5d4c"], [0.1, "#57b46a"], [0.32, "#ffc83d"]].forEach(([x, c], i) => put(ball(0.15, 14), mat(c), g, x, 0.78, 0.12 * (i - 1))); },
  bell: (g) => { put(tube(0.24, 0.62, 0.8), mat("#ffc83d"), g, 0, 0.7, 0); put(ball(0.24, 18), mat("#ffc83d"), g, 0, 1.12, 0); put(ball(0.16, 14), mat("#d98a1c"), g, 0, 0.24, 0); },
  key: (g) => { put(new T.TorusGeometry(0.32, 0.12, 12, 28), mat("#ffc83d"), g, 0, 1.15, 0); put(pill(0.11, 0.75), mat("#ffc83d"), g, 0, 0.45, 0); [0.2, 0.42].forEach((y) => put(roundBox(0.32, 0.12, 0.14, 0.03), mat("#ffc83d"), g, 0.18, y, 0)); },
  mail: (g) => { put(roundBox(1.35, 0.9, 0.14, 0.05), mat("#fff3dc"), g, 0, 0.55, 0); [-1, 1].forEach((k) => put(pill(0.035, 0.68), mat("#ef5d4c"), g, 0.31 * k, 0.72, 0.09, { r: [0, 0, 0.98 * k], line: false })); },
  chart: (g) => { ["#3fa7e0", "#ffc83d", "#57b46a", "#ef5d4c"].forEach((c, i) => { const h = 0.4 + i * 0.32; put(roundBox(0.3, h, 0.34, 0.05), mat(c), g, -0.57 + i * 0.38, h / 2, 0); }); },
  weights: (g) => { put(pill(0.08, 1.3), mat("#8d97b3"), g, 0, 0.45, 0, { r: [0, 0, Math.PI / 2] }); [-0.62, 0.62].forEach((x) => { put(tube(0.44, 0.44, 0.2), mat("#3b4266"), g, x, 0.45, 0, { r: [0, 0, Math.PI / 2] }); put(tube(0.3, 0.3, 0.16), mat("#ef5d4c"), g, x * 1.3, 0.45, 0, { r: [0, 0, Math.PI / 2] }); }); },
  bot: (g) => { put(roundBox(0.95, 0.75, 0.7, 0.18), mat("#b9c2d8"), g, 0, 1.0, 0); put(roundBox(0.7, 0.6, 0.5, 0.12), mat("#8d97b3"), g, 0, 0.32, 0); [-0.2, 0.2].forEach((x) => put(ball(0.11, 14), mat("#35c2a5", { glow: 0.6 }), g, x, 1.04, 0.35)); put(pill(0.035, 0.25), mat("#3b4266"), g, 0, 1.5, 0); put(ball(0.1, 12), mat("#ef5d4c"), g, 0, 1.7, 0); },
  sign: (g, word) => { put(roundBox(0.14, 1.0, 0.14, 0.04), mat("#8a5a36"), g, 0, 0.5, -0.05); put(roundBox(1.9, 0.86, 0.16, 0.08), mat("#fff3dc"), g, 0, 1.25, 0); const c = paint(512, 232); let s = 120; c.g.font = `800 ${s}px ${FONT}`; while (c.g.measureText(word).width > 450) c.g.font = `800 ${(s -= 6)}px ${FONT}`; c.g.fillStyle = "#2b1f2e"; c.g.textAlign = "center"; c.g.textBaseline = "middle"; c.g.fillText(word, 256, 122); const m = plane(1.8, 0.8, c.map, { transparent: true }); m.position.set(0, 1.25, 0.09); g.add(m); },
};
const SPOTS = [[1.75, 0, 1.5, 1], [-3.0, 0, 1.3, 1], [3.1, 0, -0.4, 1.05], [-3.25, 0, -1.1, 1.05], [0.85, 0, 2.5, 0.8], [-1.75, 0, 2.6, 0.8], [2.6, 0, 2.7, 0.78], [-3.6, 0, 2.9, 0.75]];
WORLDS["ink-room"] = {
  look: { name: "ink", line: 0.0026 }, lens: { glow: 0.12, dark: 0.2, cut: 1.1 }, soft: 0, snap: 1.35,
  build(S, D) {
    const { scene } = S; scene.background = new T.Color("#ffd98a");
    scene.add(new T.HemisphereLight("#ffffff", "#ffd2ae", 1.75)); lamp(scene, "#fff2dc", 3.0, [-6, 11, 11], [0, 1, 0], { shadow: true, angle: 0.7, decay: 0, radius: 2 });
    const room = group(scene);
    put(roundBox(9.4, 0.5, 7.6, 0.08), mat("#e2a46d"), room, 0, -0.25, 0.4); for (let i = 0; i < 7; i++) put(roundBox(9.3, 0.02, 0.035, 0.005), mat("#b97c4c"), room, 0, 0.005, -2.9 + i * 1.05, { line: false, cast: false });
    put(roundBox(9.4, 9.6, 0.4, 0.08), mat("#4fb7a8"), room, 0, 4.6, -3.4); put(roundBox(0.4, 9.6, 7.6, 0.08), mat("#3f9f94"), room, -4.7, 4.6, 0.4);
    put(roundBox(9.3, 0.42, 0.14, 0.05), mat("#fff3dc"), room, 0, 0.2, -3.13); put(roundBox(0.14, 0.42, 7.4, 0.05), mat("#fff3dc"), room, -4.45, 0.2, 0.4);
    put(new T.CylinderGeometry(2.7, 2.7, 0.06, 48), mat("#ef8b7a"), room, 0, 0.03, 0.9); put(new T.CylinderGeometry(2.15, 2.15, 0.07, 48), mat("#ffe3b8"), room, 0, 0.035, 0.9, { line: false });
    const win = group(room, -4.46, 4.2, 0.9); win.rotation.y = Math.PI / 2; put(roundBox(2.5, 2.7, 0.2, 0.06), mat("#fff3dc"), win); put(roundBox(2.1, 2.3, 0.1, 0.02), mat("#9fdcf5", { glow: 0.35 }), win, 0, 0, 0.09, { line: false }); put(roundBox(0.1, 2.3, 0.1, 0.02), mat("#fff3dc"), win, 0, 0, 0.16); put(roundBox(2.1, 0.1, 0.1, 0.02), mat("#fff3dc"), win, 0, 0, 0.16);
    const sofa = group(room, 2.9, 0, -2.2); put(roundBox(2.9, 0.75, 1.4, 0.2), mat("#7a5cd6"), sofa, 0, 0.55, 0); put(roundBox(2.9, 1.5, 0.45, 0.2), mat("#6a4cc4"), sofa, 0, 1.15, -0.55); [-1.4, 1.4].forEach((x) => put(roundBox(0.45, 1.1, 1.4, 0.2), mat("#6a4cc4"), sofa, x, 0.75, 0));
    const lampG = group(room, -3.7, 0, -2.5); put(tube(0.35, 0.42, 0.1), mat("#3b4266"), lampG, 0, 0.05, 0); put(pill(0.06, 3), mat("#3b4266"), lampG, 0, 1.6, 0); put(tube(0.42, 0.72, 0.8), mat("#ffc83d", { glow: 0.25 }), lampG, 0, 3.4, 0);
    S.panel = screen(room, 4.5, 3.6, 0.95, 6.15, -3.0, "#8a5a36"); [-1.3, 1.3].forEach((x) => put(pill(0.03, 0.9), mat("#2b1f2e"), room, 0.95 + x, 8.4, -3.05, { line: false }));
    S.props = D.props.map((p) => { const [x, y, z, k] = SPOTS[p.spot % SPOTS.length], g = group(scene, x, y, z), i = group(g); (PROPS[p.prop] || PROPS.sign)(i, p.word); g.rotation.y = -x * 0.09; i.scale.setScalar(k * 1.15); return { ...p, g, i, k: k * 1.15, x, y, z }; });
    S.rings = [0, 1, 2].map(() => put(new T.TorusGeometry(1, 0.06, 8, 40), new T.MeshBasicMaterial({ color: "#fffaf0", transparent: true }), scene, 0, 0.06, 0, { r: [Math.PI / 2, 0, 0], cast: false, line: false }));
    S.actors = [person(scene, { ...CAST.golu, id: 0 })]; const a = S.actors[0]; a.hipY = 1.42; a.root.position.set(-1.15, 0, 0.6); a.stand = true;
  },
  tick(S, t, D) {
    S.rings.forEach((r) => (r.visible = false));
    S.props.forEach((p, n) => {
      const d = t - p.at; p.g.visible = d > -0.02 || p.at <= 0.01; if (!p.g.visible) return;
      if (p.at <= 0.01) return; const f = clamp(d / 0.26), y = 5.5 * (1 - f * f), b = d > 0.26 ? Math.exp(-6 * (d - 0.26)) * Math.cos((d - 0.26) * 26) : 0;
      p.i.position.y = y; const q = 1 - 0.34 * b + (d < 0.26 ? 0.22 : 0); p.i.scale.set(p.k / Math.sqrt(q), p.k * q, p.k / Math.sqrt(q)); p.i.rotation.z = b * 0.12 * (n % 2 ? 1 : -1);
      if (p.i.userData.hands) { p.i.userData.hands[0].rotation.z = -t * 0.6; p.i.userData.hands[1].rotation.z = -t * 5; }
      const w = (d - 0.24) / 0.4; if (w > 0 && w < 1) { const r = S.rings[n % 3]; r.visible = true; r.position.set(p.x, 0.08, p.z); r.scale.setScalar(0.5 + w * 1.5); r.material.opacity = 1 - w; }
    });
  },
  shot(S, s, p, face) {
    const f = face(0);
    if (s.cam === "board") return [V(1.5 - p * 0.5, 4.6, 19.6 - p * 0.9), V(0.45, 4.7, -2.6), 27, 20, 0];
    if (s.cam === "close") return [V(f.x + 0.7, f.y, 9.2 - p * 0.6), V(f.x, f.y - 0.5, 0.6), 28, 9, 0];
    if (s.cam === "prop" && s.prop != null) { const q = S.props[s.prop]; const d = Math.abs(q.x - f.x); return [V(q.x * 0.4 + 0.6, 2.6, 13.4 + d * 1.15 - p * 0.7), V(mix(f.x, q.x, 0.5), 2.35, 1), 27, 14, 0]; }
    if (s.cam === "mid") return [V(1.4 - p * 0.4, 3.0, 15.6 - p * 0.8), V(-0.75, 2.35, 0.4), 28, 15, 0];
    const back = s.last ? smooth(p) * 3.4 : 0; return [V(4.0 - p * 0.6, 6.6, 24.5 + back), V(0.05, 3.0, 0), 27, 25, 0];
  },
  aim: { screen: [1.15, 6.1, -3], down: [0.4, 0.2, 3], side: [6, 3, 3], up: [2, 9, 4], prop: null },
};

/* ---------------------------------------------------------------- 3. a small town with strange rules */
function house(p, x, z, face, i) {
  const g = group(p, x, 0, z), r = seeded(i * 7 + 3), w = 3.6 + r() * 1.2, h = 3.6 + Math.floor(r() * 3) * 1.5, wall = ["#f3c98b", "#e98f73", "#8fc7c0", "#c9b6e8", "#f1e3c6", "#93b8e0"][i % 6]; g.rotation.y = face;
  put(roundBox(w, h, 3.6, 0.16), mat(wall), g, 0, h / 2, 0); const roof = mat(["#a4483c", "#3f5f7f", "#6b4a86", "#35756a"][i % 4]);
  if (i % 3) { put(roundBox(w + 0.5, 0.5, 4.2, 0.2), roof, g, 0, h + 0.15, 0); put(roundBox(w - 0.6, 0.6, 3.2, 0.2), roof, g, 0, h + 0.6, 0); put(roundBox(w - 1.7, 0.6, 2.2, 0.2), roof, g, 0, h + 1.05, 0); } else { put(roundBox(w + 0.3, 0.4, 3.9, 0.12), roof, g, 0, h + 0.1, 0); put(roundBox(0.7, 1.1, 0.7, 0.08), mat("#b98a6a"), g, w * 0.28, h + 0.7, -0.5); }
  put(roundBox(1.0, 1.75, 0.16, 0.08), mat(["#3f5f7f", "#a4483c", "#35756a"][i % 3]), g, -w * 0.22, 0.88, 1.82); put(roundBox(1.4, 0.18, 0.7, 0.07), roof, g, -w * 0.22, 1.98, 2.0); put(ball(0.07, 10), mat("#ffd45c"), g, -w * 0.22 + 0.33, 0.9, 1.93);
  for (let y = 1.2; y < h - 0.6; y += 1.5) for (const k of y < 2 ? [0.26] : [-0.24, 0.24]) { put(roundBox(0.98, 0.98, 0.14, 0.07), mat("#fff6e4"), g, w * k, y + 0.25, 1.81); const on = r() > 0.35; put(roundBox(0.76, 0.76, 0.08, 0.03), mat(on ? "#ffd98a" : "#7fb0cf", on ? { glow: 0.55 } : {}), g, w * k, y + 0.25, 1.87); put(roundBox(0.07, 0.76, 0.05, 0.02), mat("#fff6e4"), g, w * k, y + 0.25, 1.92); if (r() > 0.5) { put(roundBox(1.05, 0.22, 0.32, 0.08), mat("#8a5a36"), g, w * k, y - 0.32, 1.98); [-0.3, 0, 0.3].forEach((q, n) => put(ball(0.15, 10), mat(["#ff7a8a", "#ffd45c", "#ff9f5c"][n]), g, w * k + q, y - 0.16, 2.0)); } }
  return g;
}
function tree(p, x, z, k, i) { const g = group(p, x, 0, z); g.scale.setScalar(k); put(roundBox(0.42, 1.5, 0.42, 0.1), mat("#8a5a3c"), g, 0, 0.75, 0); const c = ["#5fae5c", "#79bf62", "#4a9a5c"]; put(roundBox(1.9, 1.4, 1.9, 0.5), mat(c[i % 3]), g, 0, 2.1, 0); put(roundBox(1.35, 1.1, 1.35, 0.42), mat(c[(i + 1) % 3]), g, 0.12, 3.1, 0.05); }
WORLDS["block-town"] = {
  look: { name: "block" }, lens: { glow: 0.32, dark: 0.34, film: true, cut: 1.05, tint: "#fff3e2" }, soft: 0.7, snap: 3,
  build(S, D) {
    const { scene } = S; scene.background = new T.Color("#ffc9a0"); scene.fog = new T.Fog("#ffd3b4", 30, 115);
    scene.environment = studioLight(S.r, { back: "#8fb0dc", list: [["#ffe0b0", 3, -8, 5, 6, 9, 6], ["#9fc4ff", 1.6, 0, 9, 0, 14, 14]] });
    scene.add(new T.HemisphereLight("#cfe0ff", "#c98f6a", 0.7)); lamp(scene, "#ffd7a1", 4.6, [-13, 17, 17], [0, 1, -3], { shadow: true, angle: 0.62, decay: 0, far: 90, radius: 4 }); lamp(scene, "#ffb08a", 1.4, [12, 9, -16], [0, 2, 0], { decay: 0, angle: 0.8, far: 80 });
    sky(150, 110, (g, w, h) => { g.fillStyle = stops(g, h, [[0, "#4f8fd8"], [0.45, "#9cc9ee"], [0.68, "#ffd9b0"], [1, "#ffc394"]]); g.fillRect(0, 0, w, h); g.fillStyle = "#fff3cf"; g.beginPath(); g.arc(w * 0.68, h * 0.5, 26, 0, 7); g.fill(); }, 0, 26, -74, scene, { fog: false });
    put(new T.PlaneGeometry(170, 170), mat("#8fbf6a"), scene, 0, -0.02, 0, { r: [-Math.PI / 2, 0, 0], cast: false });
    put(roundBox(7.4, 0.12, 90, 0.05), mat("#7b7f92"), scene, 0, 0, -28, { cast: false }); [-4.7, 4.7].forEach((x) => put(roundBox(2.2, 0.3, 90, 0.08), mat("#e9d9bd"), scene, x, 0.05, -28));
    for (let i = 0; i < 16; i++) put(roundBox(0.3, 0.03, 1.5, 0.01), mat("#fff6e4"), scene, 0, 0.08, 8 - i * 3.4, { cast: false });
    for (let i = 0; i < 8; i++) { house(scene, -8.4, -1.5 - i * 5.1, Math.PI / 2, i); house(scene, 8.4, -1.5 - i * 5.1, -Math.PI / 2, i + 3); tree(scene, -5.3, -4 - i * 5.1, 0.72 + (i % 3) * 0.12, i); if (i % 2) tree(scene, 5.3, -3 - i * 5.1, 0.7 + (i % 2) * 0.2, i + 1); }
    const tower = group(scene, 0, 0, -44); put(roundBox(6, 14, 5, 0.3), mat("#f1e3c6"), tower, 0, 7, 0); put(roundBox(7, 1, 6, 0.3), mat("#a4483c"), tower, 0, 14.4, 0); put(new T.ConeGeometry(4.6, 5, 4).rotateY(Math.PI / 4), mat("#3f5f7f"), tower, 0, 17.4, 0); put(new T.CylinderGeometry(1.9, 1.9, 0.3, 36), mat("#fffaf0", { glow: 0.3 }), tower, 0, 11, 2.6, { r: [Math.PI / 2, 0, 0] }); [[0.16, 1.2, 0.5], [0.13, 1.6, -0.9]].forEach(([w, l, a]) => { const h = group(tower, 0, 11, 2.85); h.rotation.z = a; put(roundBox(w, l, 0.08, 0.02), mat("#2b2530"), h, 0, l / 2, 0); });
    [-3.75, 3.75].forEach((x, n) => [1.5, -8.5, -18].forEach((z) => { put(tube(0.09, 0.12, 4.4, 12), mat("#3b4266"), scene, x, 2.2, z); put(ball(0.32, 18), mat("#ffe9b0", { glow: 1.1 }), scene, x, 4.6, z); }));
    S.panel = screen(scene, 6.0, 4.6, 0, 8.6, -7.6, "#fff6e4", { power: 1.05 }); [-2, 2].forEach((x) => put(roundBox(0.34, 6.6, 0.34, 0.08), mat("#8a5a36"), scene, x, 3.1, -7.75));
    S.clouds = Array.from({ length: 7 }, (_, i) => { const g = group(scene, 0, 19 + (i % 3) * 4, -40 - (i % 4) * 5); [[0, 0, 4.4, 1.5], [1.6, 0.8, 2.8, 1.4], [-1.7, 0.5, 2.6, 1.2]].forEach(([x, y, w, h]) => put(roundBox(w, h, 1.8, 0.5), mat("#fffdf6", { glow: 0.25 }), g, x, y, 0, { cast: false, get: false })); return g; });
    S.actors = TOWN.slice(0, Math.max(1, D.acts.length)).map((c, i) => { const a = person(scene, { ...c, id: i }); a.hipY = 1.18; a.root.position.set(D.acts.length > 1 ? (i ? 1.45 : -1.45) : 0, 0.06, 0.4 - (i > 1 ? 1.4 : 0)); a.root.rotation.y = D.acts.length > 1 ? (i ? -0.25 : 0.25) : 0; a.stand = true; return a; });
    const r = seeded(21); S.crowd = Array.from({ length: 11 }, (_, i) => { const a = person(scene, { ...TOWN[(i + 1) % TOWN.length], id: 20 + i }); a.hipY = 1.18; a.seed = i * 3.7; a.lane = [-4.7, 4.7, -2.6, 2.7][i % 4] + r() * 0.7; a.dir = i % 2 ? 1 : -1; a.from = r() * 30; a.speed = 1.5 + r() * 0.9; a.blink = Array.from({ length: 40 }, (_, k) => k * 2.7 + r() * 2); return a; });
    S.still = { mouth: [[0, "rest"]], stress: [], lean: 0 };
  },
  tick(S, t, D, shot, beat, aim) {
    S.clouds.forEach((g, i) => (g.position.x = ((i * 17 + t * 0.8) % 90) - 45));
    const stare = shot.cam === "crowd";
    S.crowd.forEach((a, i) => {
      let walk = t * a.speed, z = a.dir > 0 ? -30 + ((a.from + walk) % 33) : 3 - ((a.from + walk) % 33), x = a.lane, y = a.dir > 0 ? 0 : Math.PI;
      if (stare) { x = [-2.35, 2.3, -1.3, 1.35, 3.5, -3.5, 0, 2.4, -2.5, 1.2, -1.2][i]; z = [-0.6, -0.8, -2.8, -3.0, -3.2, -2.9, -4.8, -5.4, -5.2, -7, -7.2][i]; y = 0; walk = null; }
      a.root.visible = stare || Math.abs(x) > 3.2 || z < -6.5; a.root.position.set(x, Math.abs(x) > 3.6 ? 0.2 : 0.06, z); a.root.rotation.y = y; if (!a.root.visible) return;
      const turn = shot.s + 0.12 + (i % 4) * 0.07;
      const act = { ...S.still, blink: a.blink, mood: [[0, "calm"], ...(stare ? [[turn, beat.mood === "happy" ? "happy" : beat.mood === "worry" ? "worry" : "wow"]] : [])], gaze: [[0, "ahead"], ...(stare ? [[0.01, i % 2 ? "side" : "up"], [turn, "cam"]] : [])], gest: [[0, "stand"], ...(stare && i % 3 === 0 ? [[turn, "cheer"]] : [])] };
      a.headPos = a.root.position.clone().setY(3.1); perform(a, act, t, aim, 3); if (walk != null) { const s = Math.sin(walk / (0.9) * Math.PI) * 0.5; a.arms.forEach((r) => { r.hand.position.z += s * r.side; r.lower.position.z += s * 0.6 * r.side; r.upper.position.z += s * 0.2 * r.side; }); }
      stepLegs(a, walk);
    });
  },
  shot(S, s, p, face, t, D) {
    const f = face(s.who), x = f.x, crash = 1 - over(clamp((t - s.s) / 0.22), 1.2);
    if (s.cam === "wide") return [V(2.6 - p * 1.5, 2.6 + p * 0.5, 17.5 - p), V(0, 4.5, -8), 38, 17, 0.25];
    if (s.cam === "sign") return [V(1.6 - p * 0.6, 5.0, 14.2 - p * 0.8), V(0, 7.7, -7.6), 27, 21, 0.4];
    if (s.cam === "crowd") return [V(0.8 - p * 0.5, 4.7, 15.2 - p * 1.2), V(0.1, 2.55, -1), 31, 15, 0.4];
    if (s.cam === "top") return [V(-1.2, 12.6 - p, 13.2), V(0, 1.1, -1.5), 30, 17, 0.2];
    if (s.cam === "crash") return [V(x + 0.5, f.y - 0.15, 9.4), V(x, f.y - 0.55, 0), 27 + crash * 34, 9, 1.4];
    if (s.cam === "low") return [V(x - 1.9, 1.0, 9.8 - p * 0.5), V(x + 0.05, 2.7, 0), 33, 9.8, 0.9];
    return [V(0.9 - p * 0.5, 3.5, 17 - p * 0.7), V(D.acts.length > 1 ? 0 : x * 0.6, 4.2, 0), 35, 16.5, 0.35];
  },
  aim: { screen: [0, 8, -7], down: [0.5, 0, 3], side: [7, 3, 2], up: [1, 12, 5] },
};

/* ---------------------------------------------------------------- 4. a family, a problem, a choice */
WORLDS.dilemma = {
  look: { name: "ink", line: 0.0019 }, lens: { glow: 0.4, dark: 0.45, cut: 0.95 }, soft: 0.9,
  build(S, D) {
    const { scene } = S, n = D.cast.length, kind = D.set; scene.add(new T.HemisphereLight(...{ train: ["#d5dcff", "#8a6a70", 1.65], car: ["#a9b6f2", "#7a5876", 1.8], kitchen: ["#fff0d8", "#b07a5c", 1.6] }[kind]));
    const key = { train: ["#ffe0b0", 2.5, [-4, 9, 8]], car: ["#ffcf9c", 2.1, [-3.4, 3.2, 9]], kitchen: ["#ffe3ae", 2.2, [-6, 9, 9]] }[kind];
    lamp(scene, key[0], key[1], key[2], [0, 1.6, 0], { shadow: true, decay: 0, angle: 0.65, radius: 3 }); S.sweep = lamp(scene, kind === "kitchen" ? "#ff9d5c" : "#9db4ff", 0, [8, 5, 4], [0, 2, 0], { decay: 0, angle: 0.5 }); lamp(scene, "#7d95ff", kind === "kitchen" ? 0.5 : 1.1, [5, 6, -5], [0, 2, 0], { decay: 0, angle: 0.9 });
    const g = group(scene); S.set = g; this[kind](S, g);
    const spots = n === 1 ? [[0, 0, 0]] : n === 2 ? [[-1.6, 0, 0.32], [1.6, 0, -0.32]] : [[-1.72, 0.25, 0.32], [1.72, 0.25, -0.32], [0, -1.7, 0]];
    S.actors = D.cast.map((c, i) => { const a = person(scene, { ...CAST[c], id: i }), [x, z, y] = spots[i]; a.root.position.set(x, i === 2 ? 0.62 : 0, z); a.root.rotation.y = y; return a; });
    // the phone everybody ends up looking at
    S.phone = group(scene, 0, 0, 60); S.panel = screen(S.phone, 3.5, 5.6, 0, 0, 0, "#1b1d2c"); S.phone.rotation.x = -0.1;
    const th = mat(CAST[D.cast[0]].skin); [-1.95, 1.95].forEach((x, i) => { put(pill(0.42, 1.5), th, S.phone, x, -1.7 + i * 0.3, 0.12, { r: [0.1, 0, i ? 0.42 : -0.42] }); }); put(roundBox(3.6, 2.2, 1.2, 0.5), th, S.phone, 0, -3.6, -0.75);
    S.night = sky(60, 60, (c, w, h) => { c.fillStyle = stops(c, h, [[0, "#2b2147"], [0.5, "#5a3a5c"], [1, "#a35c4c"]]); c.fillRect(0, 0, w, h); const r = seeded(5); for (let i = 0; i < 40; i++) { c.globalAlpha = 0.1 + r() * 0.2; c.fillStyle = ["#ffcf7a", "#ff8f6b", "#8fb4ff"][i % 3]; c.beginPath(); c.arc(r() * w, r() * h, 12 + r() * 44, 0, 7); c.fill(); } }, 0, 0, 40, scene, { fog: false });
  },
  train(S, g) {
    S.scene.background = new T.Color("#141a3c"); const steel = mat("#6f86b8"), rex = mat("#2f5fa8"), cream = mat("#c9c2b4");
    put(roundBox(14, 12, 0.3, 0.1), cream, g, 0, 4.6, -2.9);
    S.view = Array.from({ length: 2 }, (_, i) => sky(24, 5, (c, w, h) => { c.fillStyle = stops(c, h, [[0, "#10183f"], [0.7, "#2d3f7c"], [1, "#46518c"]]); c.fillRect(0, 0, w, h); const r = seeded(7); for (let k = 0; k < 16; k++) { c.fillStyle = "#0b1230"; c.beginPath(); c.ellipse(k * w / 16, h * 0.98, 70, 50 + r() * 60, 0, 0, 7); c.fill(); } for (let k = 0; k < 8; k++) { c.fillStyle = "#ffcf7a"; c.fillRect(k * w / 8 + 40 + r() * 40, h * (0.6 + r() * 0.2), 7, 7); } }, i * 24, 4.35, -2.72, g));
    [[0, 6.75, 14, 1.9], [0, 1.6, 14, 2.6], [-4.8, 4.4, 5.2, 4], [4.8, 4.4, 5.2, 4]].forEach(([x, y, w, h]) => put(roundBox(w, h, 0.16, 0.05), cream, g, x, y, -2.6)); put(roundBox(4.7, 3.2, 0.1, 0.1), mat("#aab4cc", { alpha: 0.12 }), g, 0, 4.35, -2.5, { cast: false, line: false });
    [2.92, 5.78].forEach((y) => put(roundBox(5.1, 0.24, 0.3, 0.06), steel, g, 0, y, -2.45)); [-2.42, 0, 2.42].forEach((x) => put(roundBox(x ? 0.24 : 0.12, 2.9, 0.3, 0.05), steel, g, x, 4.35, -2.45)); [3.5, 4.05, 4.6, 5.15].forEach((y) => put(pill(0.045, 4.5), steel, g, 0, y, -2.35, { r: [0, 0, Math.PI / 2] }));
    [-1, 1].forEach((k) => { put(roundBox(3.6, 0.36, 2.6, 0.14), rex, g, k * 3.6, 7.1, -1.1); put(roundBox(3.6, 0.12, 2.7, 0.05), steel, g, k * 3.6, 6.86, -1.1); [-2.2, 0].forEach((z) => put(pill(0.05, 2.6), steel, g, k * 2.1, 8.5, z)); put(roundBox(2.8, 2.6, 0.5, 0.2), rex, g, k * 2.6, 1.4, -2.2); });
    put(roundBox(1.5, 0.14, 1.3, 0.06), steel, g, 0, -0.14, 1.0); put(roundBox(11, 1.0, 1.6, 0.25), rex, g, 0, -0.85, 2.0); put(roundBox(11, 4, 1.2, 0.1), mat("#27447a"), g, 0, -3.2, 2.0);
    const chai = group(g, 0.1, -0.07, 1.25); chai.scale.setScalar(0.85); put(tube(0.2, 0.15, 0.42), mat("#c9713c"), chai, 0, 0.21, 0); put(roundBox(0.62, 0.05, 0.4, 0.02), mat("#fff3dc"), g, -0.42, -0.03, 1.3, { r: [0, 0.3, 0] });
  },
  car(S, g) {
    S.scene.background = new T.Color("#0a0e26"); const dark = mat("#4a3a4e"), trim = mat("#6e5868");
    S.view = Array.from({ length: 2 }, (_, i) => sky(30, 9, (c, w, h) => { c.fillStyle = stops(c, h, [[0, "#0a1030"], [0.55, "#1c2a62"], [0.62, "#121a3c"], [1, "#1d2036"]]); c.fillRect(0, 0, w, h); const r = seeded(3); for (let k = 0; k < 22; k++) { c.fillStyle = "#0a1128"; c.beginPath(); c.ellipse(k * w / 22, h * 0.6, 34, 30 + r() * 40, 0, 0, 7); c.fill(); } for (let k = 0; k < 7; k++) { c.fillStyle = ["#ffcf7a", "#ff8f6b"][k % 2]; c.beginPath(); c.arc(k * w / 7 + r() * 60, h * 0.56, 6, 0, 7); c.fill(); } }, i * 30, 3.4, -5.2, g));
    [-1.75, 1.75].forEach((x) => { put(roundBox(2.5, 3.0, 0.7, 0.35), mat("#7c4a52"), g, x, 0.9, -1.05); put(roundBox(1.25, 0.85, 0.5, 0.24), mat("#7c4a52"), g, x, 3.0, -1.15); });
    put(roundBox(10, 1.2, 4.6, 0.4), trim, g, 0, 6.2, -1.6); [-1, 1].forEach((k) => { put(roundBox(0.42, 5.6, 0.5, 0.16), trim, g, k * 4.0, 3.6, -3.4, { r: [0, 0, k * 0.1] }); put(roundBox(0.36, 6.4, 0.5, 0.16), trim, g, k * 4.15, 3.4, 1.7, { r: [0.12, 0, k * 0.2] }); put(roundBox(0.5, 3.2, 5.4, 0.2), dark, g, k * 4.3, -0.2, -0.8); }); put(roundBox(8, 1.9, 0.5, 0.2), dark, g, 0, 0.4, -3.5);
    put(roundBox(10, 1.2, 1.7, 0.4), dark, g, 0, -0.66, 2.3); put(roundBox(10, 4, 1, 0.2), mat("#33273a"), g, 0, -2.9, 2.6); put(roundBox(1.7, 0.6, 0.1, 0.06), mat("#1c1626"), g, 0, -0.5, 3.17); put(roundBox(1.3, 0.34, 0.05, 0.03), mat("#35c2a5", { glow: 0.8 }), g, 0, -0.48, 3.23, { line: false });
    const w = group(g, -1.6, 0.42, 1.95); w.rotation.x = -0.42; put(new T.TorusGeometry(0.82, 0.1, 12, 40), mat("#241c2c"), w); put(roundBox(1.5, 0.18, 0.12, 0.05), mat("#241c2c"), w); put(ball(0.22, 16), mat("#a8323a"), w, 0, 0, 0.03, { s: [1, 1, 0.5] });
    const m = group(g, 0, 5.15, 1.4); put(roundBox(1.7, 0.55, 0.16, 0.12), mat("#241c2c"), m); put(roundBox(1.5, 0.4, 0.05, 0.05), mat("#7d92c8", { glow: 0.25 }), m, 0, 0, 0.09, { line: false }); const h = group(g, 0, 4.7, 1.5); S.hang = h; put(pill(0.02, 0.5), mat("#ffc23c"), h, 0, -0.25, 0, { line: false }); [["#ff9f2e", -0.55], ["#57b46a", -0.8], ["#e0212f", -1.02]].forEach(([c, y]) => put(ball(0.13, 14), mat(c), h, 0, y, 0));
  },
  kitchen(S, g) {
    S.scene.background = new T.Color("#e9b878"); const tile = paint(512, 512); tile.g.fillStyle = "#f0d9b0"; tile.g.fillRect(0, 0, 512, 512); for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { tile.g.fillStyle = (i + j) % 2 ? "#f4e2c2" : "#8fc0b4"; rr(tile.g, i * 128 + 4, j * 128 + 4, 120, 120, 8); tile.g.fill(); } tile.map.wrapS = tile.map.wrapT = T.RepeatWrapping; tile.map.repeat.set(5, 4);
    const w = new T.Mesh(new T.PlaneGeometry(16, 13), new T.MeshToonMaterial({ map: tile.map, gradientMap: ramp })); w.position.set(0, 4, -3); w.receiveShadow = true; g.add(w);
    const steel = mat("#c3ccd8"), wood = mat("#a5633a"); [6.6, 8.6].forEach((y) => { put(roundBox(9, 0.2, 1.1, 0.06), wood, g, 0, y, -2.5); for (let i = 0; i < 9; i++) { const c = i % 3 === 1 ? mat(["#e4574c", "#f2b441", "#57b46a"][i % 3]) : steel, r = 0.3 + (i % 2) * 0.07; put(tube(r, r, 0.75), c, g, -3.8 + i * 0.95, y + 0.48, -2.5); put(tube(r * 1.06, r * 1.06, 0.12), steel, g, -3.8 + i * 0.95, y + 0.9, -2.5); } });
    const win = group(g, 0, 4.2, -2.9); put(roundBox(3.1, 2.9, 0.2, 0.08), wood, win); put(roundBox(2.7, 2.5, 0.12, 0.03), mat("#ffd08a", { glow: 0.5 }), win, 0, 0, 0.08, { line: false }); [-0.9, -0.3, 0.3, 0.9].forEach((x) => put(pill(0.05, 2.4), mat("#6b4a3a"), win, x, 0, 0.18)); [["#c3ccd8", -3.6, 0.5], ["#8a5a4a", 3.3, 0.42], ["#c3ccd8", 4.2, 0.36]].forEach(([c, x, r]) => { const p = group(g, x, 4.7, -2.7); put(tube(r, r, 0.14), mat(c), p, 0, 0, 0, { r: [Math.PI / 2, 0, 0] }); put(pill(0.05, 0.7), mat("#3b3340"), p, 0, r + 0.42, 0); });
    put(roundBox(12, 0.3, 2.2, 0.08), mat("#3f4a5c"), g, 0, -0.16, 1.9); put(roundBox(12, 4, 1.8, 0.08), mat("#c9683f"), g, 0, -2.3, 1.9); [-2.4, 0, 2.4].forEach((x) => { put(roundBox(2.2, 2.2, 0.1, 0.06), mat("#dd7d4e"), g, x, -1.7, 2.85); put(ball(0.09, 10), steel, g, x + 0.8, -1.2, 2.95); });
    const st = group(g, 0, 0, 1.95); put(roundBox(1.5, 0.16, 0.9, 0.05), steel, st, 0, 0.08, 0); put(tube(0.44, 0.4, 0.55), mat("#d8dee8"), st, 0, 0.46, 0); put(tube(0.47, 0.47, 0.08), steel, st, 0, 0.76, 0); put(ball(0.07, 10), mat("#241c2c"), st, 0, 0.86, 0); put(pill(0.06, 0.7), mat("#241c2c"), st, 0.75, 0.56, 0, { r: [0, 0, Math.PI / 2] }); S.steam = [0, 1, 2, 3].map(() => put(ball(0.2, 14), new T.MeshBasicMaterial({ color: "#fff8ea", transparent: true }), st, 0, 0, 0, { cast: false, line: false }));
    [["#e4574c", -2.95, 2.5], ["#e4574c", -2.68, 2.72], ["#f2b441", 2.9, 2.55]].forEach(([c, x, z]) => put(ball(0.18, 16), mat(c), g, x, 0.16, z)); 
  },
  tick(S, t, D, shot) {
    const run = D.set === "car" ? 5 : 7; S.view && S.view.forEach((m, i) => { const w = D.set === "car" ? 30 : 24; m.position.x = ((i * w - t * run) % (2 * w) + 3 * w) % (2 * w) - w; });
    const beat = D.set === "kitchen" ? 0.5 + sway(t * 4, 1) * 0.15 : (() => { const q = (t * 0.42) % 1; return Math.exp(-(((q - 0.5) / 0.1) ** 2)) * 2.0; })(); S.sweep.intensity = beat; S.sweep.position.x = D.set === "kitchen" ? 2 : 9 - ((t * 0.42) % 1) * 18;
    if (S.hang) S.hang.rotation.z = Math.sin(t * 2.6) * 0.14; S.steam && S.steam.forEach((m, i) => { const q = (t * 0.45 + i / 4) % 1; m.position.set(Math.sin(q * 5 + i) * 0.12, 0.95 + q * 1.3, 0); m.scale.setScalar(0.4 + q * 1.1); m.material.opacity = 0.42 * (1 - q); });
    S.set.position.y = D.set === "kitchen" ? 0 : Math.sin(t * 9) * 0.012; const phone = shot.cam === "screen"; S.phone.visible = S.night.visible = phone;
  },
  shot(S, s, p, face) {
    const f = face(s.who), x = Math.sign(f.x) || 0, n = S.actors.length, shake = [0, 0];
    if (s.cam === "screen") return [V(0.5 - p * 0.3, 0.1, 76 - p), V(0, -0.35, 60), 27, 15.6, 0.5];
    if (s.cam === "two") return [V(0.6 - p * 0.9, 2.9, (n > 2 ? 21.4 : 20) - p * 0.8), V(0, 2.75, 0), 27, 20, 0.25];
    if (s.cam === "over") return [V(-x * 4.4, 2.75, 9.6 - p * 0.5), V(f.x + x * 0.2, f.y - 0.45, 0), 29, 10.6, 1.2];
    if (s.cam === "tight") return [V(f.x - x * 0.9, f.y - 0.2, f.z + 8.9 - p * 0.6), V(f.x - x * 0.12, f.y - 0.5, f.z), 29, 8.7, 1.0];
    return [V(f.x - x * 2.3, f.y - 0.05, f.z + 9.8 - p * 0.6), V(f.x, f.y - 0.5, f.z), 29, 10, 1.0];
  },
  aim: { screen: [0, 0.6, 3.4], down: [0, 0.2, 2.4], side: [-7, 3, 3], up: [2, 8, 4], ahead: [0, 3, 30] },
};
