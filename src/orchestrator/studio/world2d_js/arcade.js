// Pocket Arcade: a 270x480 pixel grid, four screen pixels to each. The story is a level.
const PW = 270, PH = 480, FL = 330;
const cv = document.createElement("canvas"); cv.width = PW; cv.height = PH; cv.style.imageRendering = "pixelated";
document.getElementById("w2").insertBefore(cv, document.getElementById("w2back").nextSibling);
const g = cv.getContext("2d"), r = Math.round;
const px = (x, y, w, h, c) => { g.fillStyle = c; g.fillRect(r(x), r(y), Math.max(0, r(w)), Math.max(0, r(h))); };
// 5x7 letters from space to Z, one number per column, the lowest bit at the top
const FONT = "0,0,0,0,0;0,0,95,0,0;0,7,0,7,0;20,127,20,127,20;36,42,127,42,18;35,19,8,100,98;54,73,85,34,80;0,5,3,0,0;0,28,34,65,0;0,65,34,28,0;8,42,28,42,8;8,8,62,8,8;0,80,48,0,0;8,8,8,8,8;0,96,96,0,0;32,16,8,4,2;62,81,73,69,62;0,66,127,64,0;66,97,81,73,70;33,65,69,75,49;24,20,18,127,16;39,69,69,69,57;60,74,73,73,48;1,113,9,5,3;54,73,73,73,54;6,73,73,41,30;0,54,54,0,0;0,86,54,0,0;0,8,20,34,65;20,20,20,20,20;65,34,20,8,0;2,1,81,9,6;50,73,121,65,62;126,17,17,17,126;127,73,73,73,54;62,65,65,65,34;127,65,65,34,28;127,73,73,73,65;127,9,9,9,1;62,65,65,81,50;127,8,8,8,127;0,65,127,65,0;32,64,65,63,1;127,8,20,34,65;127,64,64,64,64;127,2,4,2,127;127,4,8,16,127;62,65,65,65,62;127,9,9,9,6;62,65,81,33,94;127,9,25,41,70;70,73,73,73,49;1,1,127,1,1;63,64,64,64,63;31,32,64,32,31;127,32,24,32,127;99,20,8,20,99;3,4,120,4,3;97,81,73,69,67".split(";").map((s) => s.split(",").map(Number));
const plain = (s) => String(s).replace(/[‘’]/g, "'").replace(/[“”]/g, '"').replace(/[–—]/g, "-").replace(/…/g, "...").toUpperCase();
const latin = (s) => /^[ -Z]*$/.test(plain(s));
const soft = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
const textW = (s, k) => { if (latin(s)) return plain(s).length * 6 * k - k; soft.setTransform(1, 0, 0, 1, 0, 0); soft.font = `800 ${9 * k}px ${D.font}`; return Math.ceil(soft.measureText(s).width); };
const kept = {};
const harden = (w, h, cut) => { const data = soft.getImageData(0, 0, w, h), im = document.createElement("canvas"); for (let i = 3; i < data.data.length; i += 4) data.data[i] = data.data[i] > cut ? 255 : 0; im.width = w; im.height = h; im.getContext("2d").putImageData(data, 0, 0); return im; };
/** Text on the grid. Scripts without pixel letters are drawn small and cut to hard pixels. */
function say(s, x, y, k, c, mid = false, edge = "") {
  if (mid) x -= textW(s, k) / 2;
  x = r(x); y = r(y);
  if (edge) for (const [a, b] of [[-1, 0], [1, 0], [0, -1], [0, 1], [1, 1], [-1, 1]]) say(s, x + a * Math.min(k, 2), y + b * Math.min(k, 2), k, edge);
  if (latin(s)) { g.fillStyle = c; [...plain(s)].forEach((ch, i) => (FONT[ch.charCodeAt(0) - 32] || []).forEach((col, cx) => { for (let b = 0; b < 7; b++) if (col >> b & 1) g.fillRect(x + (i * 6 + cx) * k, y + b * k, k, k); })); return; }
  const id = s + k + c;
  if (!kept[id]) { const w = textW(s, k) + 4, h = 15 * k; soft.canvas.width = w; soft.canvas.height = h; soft.font = `800 ${9 * k}px ${D.font}`; soft.textBaseline = "alphabetic"; soft.fillStyle = c; soft.fillText(s, 2, 11 * k); kept[id] = harden(w, h, 105); }
  g.drawImage(kept[id], x - 2, y - 4 * k);
}
/** Icons, cut to the grid. */
function pic(name, x, y, size, c, w = 2.3) {
  const id = [name, size, c, w].join();
  if (!kept[id]) {
    soft.canvas.width = soft.canvas.height = size; soft.strokeStyle = c; soft.lineCap = soft.lineJoin = "round"; soft.lineWidth = w; soft.setTransform(size / 26, 0, 0, size / 26, size / 26, size / 26);
    const doc = new DOMParser().parseFromString(`<svg xmlns="http://www.w3.org/2000/svg">${D.icons[name] || ""}</svg>`, "image/svg+xml");
    doc.querySelectorAll("svg *").forEach((e) => { const v = (n) => parseFloat(e.getAttribute(n) || 0), p = new Path2D(e.tagName === "path" ? e.getAttribute("d") : "");
      if (e.tagName === "circle" || e.tagName === "ellipse") p.ellipse(v("cx"), v("cy"), v("r") || v("rx"), v("r") || v("ry"), 0, 0, 7); else if (e.tagName === "rect") p.roundRect(v("x"), v("y"), v("width"), v("height"), v("rx")); else if (e.tagName === "line") { p.moveTo(v("x1"), v("y1")); p.lineTo(v("x2"), v("y2")); } else if (/^poly/.test(e.tagName)) { const n = e.getAttribute("points").trim().split(/[\s,]+/).map(Number); for (let i = 0; i < n.length; i += 2) p[i ? "lineTo" : "moveTo"](n[i], n[i + 1]); if (e.tagName === "polygon") p.closePath(); }
      soft.stroke(p); });
    kept[id] = harden(size, size, 110); soft.setTransform(1, 0, 0, 1, 0, 0);
  }
  g.drawImage(kept[id], r(x - size / 2), r(y - size / 2));
}
const TH = {
  village: { sky: ["#5fc8f0", "#8fdcf5", "#c5f0ee"], far: "#6cb8c9", mid: "#4f9e6b", top: "#6fd24f", top2: "#3f9e3a", dirt: "#a8623a", dirt2: "#84472b", gem: "#ffd84d" },
  city: { sky: ["#3b3b8f", "#7a4fa8", "#f0788a"], far: "#50408c", mid: "#352c66", top: "#9aa4c8", top2: "#6b7299", dirt: "#4a4770", dirt2: "#37345a", gem: "#5fe0ff" },
  night: { sky: ["#141637", "#1f2352", "#34367a"], far: "#2a2f6b", mid: "#1b2050", top: "#4fa8a0", top2: "#2c6f78", dirt: "#33396b", dirt2: "#252a54", gem: "#ff8ae0" },
  room: { sky: ["#e8a56b", "#f2bf85", "#f7d6a0"], far: "#d18a5c", mid: "#b56b4a", top: "#d9573f", top2: "#a83a30", dirt: "#7a4632", dirt2: "#5c3226", gem: "#ffe36e" },
  office: { sky: ["#3f8f9e", "#62b3b3", "#a5dcc8"], far: "#4f9aa3", mid: "#357483", top: "#d4dcec", top2: "#94a2c0", dirt: "#525f86", dirt2: "#3d486b", gem: "#ffd84d" },
  sea: { sky: ["#38a8e0", "#74cdf0", "#ffe0b0"], far: "#4fb8d8", mid: "#2f8ab8", top: "#f7dc92", top2: "#d9b062", dirt: "#c99250", dirt2: "#a6733c", gem: "#ff7d6e" },
  forest: { sky: ["#2f6f5c", "#4f9a6c", "#a5d987"], far: "#3f7f5f", mid: "#235a48", top: "#8fd24f", top2: "#4f8f33", dirt: "#6e4a30", dirt2: "#523422", gem: "#ff5d6e" },
};
const RUN = D.shots.map((s, k) => ["list", "image"].includes(s.show) || ["work", "sleep", "think", "argue", "phone", "wave"].includes(DOES[k]) ? 0 : DOES[k] === "run" ? 118 : DOES[k] === "push" ? 34 : 72);
const gone = D.shots.reduce((out, s, k) => [...out, out[k] + RUN[k] * (s.b - s.a)], [0]);
const travel = (t) => { const k = shotAt(t); return gone[k] + RUN[k] * (t - D.shots[k].a); };
const hills = (y, amp, wide1, c, x) => { for (let i = 0; i < PW; i += 3) { const u = i + x, h = amp * (0.55 + 0.3 * Math.sin(u / wide1) + 0.22 * Math.sin(u / wide1 * 2.3 + 1)); px(i, y - h, 3, PH, c); } };
const disc = (x, y, q, c) => { for (let j = -q; j <= q; j += 2) { const w = Math.sqrt(q * q - j * j); px(x - w, y + j, w * 2, 2, c); } };
function sky(t, name, th) {
  const [a, b, c] = th.sky, x = travel(t); px(0, 0, PW, PH, a); px(0, 120, PW, 400, b); px(0, 220, PW, 300, c);
  for (const [y, k] of [[120, a], [220, b]]) for (let j = 0; j < 4; j++) for (let i = 0; i < PW; i += (j + 1) * 3) px(i + (j % 2) * 2, y + j * 4, 2, 2, k);
  if (name === "night" || name === "city") for (let i = 0; i < 46; i++) if ((Math.floor(t * 3) + i) % 7) { const q = rnd(i) > 0.8 ? 2 : 1; px((rnd(i) * 300 - x * 0.03 + 6000) % 300 - 10, 20 + rnd(i + 70) * 170, q, q, "#fff3cf"); }
  if (name !== "room") disc(205, 92, 22, name === "night" ? "#ffeeb8" : name === "city" ? "#ffd0a0" : "#fff2a8"); if (name === "night") disc(214, 86, 18, a);
  if (!["night", "room", "office"].includes(name)) for (let i = 0; i < 4; i++) { const cx = (i * 96 - x * 0.12 - t * 3 + 40000) % 384 - 60, cy = 70 + (i * 53) % 90; px(cx, cy, 44, 9, "#fff"); px(cx + 7, cy - 7, 24, 7, "#fff"); px(cx + 14, cy - 11, 12, 4, "#fff"); px(cx + 3, cy + 9, 38, 2, tint(b, "#ffffff", 0.5)); }
  if (name === "city" || name === "office") { for (const [d, col, w, base] of [[0.15, th.far, 34, 130], [0.35, th.mid, 46, 84]]) for (let i = 0; i < 12; i++) { const n = i + Math.floor(x * d / w), bx = i * w - (x * d) % w - w, h = base + rnd(n + w) * 78; px(bx, FL - h, w - 3, h, col); for (let q = 0; q < 24; q++) if (rnd(n * 31 + q) > 0.5) px(bx + 5 + (q % 3) * ((w - 10) / 3), FL - h + 8 + Math.floor(q / 3) * 13, 4, 6, rnd(n + q) > 0.4 ? "#ffd873" : tint(col, "#ffffff", 0.2)); } }
  else if (name === "room") { for (let i = 0; i < 12; i++) px(i * 30 - (x * 0.1) % 30, 0, 12, FL, tint(th.sky[1], "#ffffff", 0.16)); for (let i = 0; i < 4; i++) { const bx = i * 130 - (x * 0.35) % 130; px(bx, 176, 70, 62, th.mid); px(bx + 4, 180, 62, 54, "#8fdcf5"); px(bx + 33, 180, 4, 54, th.mid); px(bx + 4, 205, 62, 4, th.mid); px(bx + 82, 262, 40, 82, th.far); for (let q = 0; q < 6; q++) px(bx + 86 + (q % 3) * 11, 268 + Math.floor(q / 3) * 26, 8, 20, ["#d9573f", "#3f8f8a", "#ffd84d", "#5a4a86"][q % 4]); } }
  else { hills(FL, 150, 60, th.far, x * 0.15); if (name === "sea") for (let j = 0; j < 12; j++) for (let i = 0; i < 14; i++) px((i * 24 + j * 9 - x * 0.3 + t * 6 + 9000) % 330 - 30, 262 + j * 7, 11, 1, "#d6f5fa"); hills(FL, name === "sea" ? 34 : 88, 34, th.mid, x * 0.35);
    for (let i = 0; i < 7; i++) { const n = i + Math.floor(x * 0.55 / 58), bx = i * 58 - (x * 0.55) % 58 - 30, h = 60 + rnd(n) * 46; px(bx + 14, FL - h * 0.5, 6, h * 0.5, th.dirt2); for (let q = 0; q < 4; q++) px(bx + 12 - q * 5, FL - h + q * 12, 10 + q * 10, 13, q % 2 ? th.top2 : tint(th.top2, "#000000", 0.14)); } }
}
function earth(t, th) {
  const x = travel(t), n0 = Math.floor(x / 16); px(0, FL, PW, PH, th.dirt);
  for (let j = 1; j < 9; j++) for (let i = -1; i < 18; i++) { const n = i + n0, bx = i * 16 - x % 16; px(bx, FL + j * 16, 16, 1, th.dirt2); px(bx + (j % 2 ? 0 : 8), FL + j * 16, 1, 16, th.dirt2); if (rnd(n * 7 + j * 3) > 0.8) px(bx + 5, FL + j * 16 + 5, 5, 4, th.dirt2); if (j > 2 && rnd(n * 3 + j * 11) > 0.9) { px(bx + 4, FL + j * 16 + 3, 8, 10, th.dirt2); px(bx + 5, FL + j * 16 + 4, 6, 7, th.gem); px(bx + 6, FL + j * 16 + 5, 2, 2, "#fff"); } }
  for (let i = -1; i < 18; i++) { const n = i + n0, bx = i * 16 - x % 16; px(bx, FL, 16, 7, th.top); px(bx, FL + 7, 16, 3, th.top2); px(bx + 3, FL + 10, 5, 3, th.top2); px(bx + 1, FL, 14, 1, tint(th.top, "#ffffff", 0.45)); if (rnd(n + 5) > 0.6) { px(bx + 4, FL - 4, 1, 4, th.top2); px(bx + 6, FL - 6, 1, 6, th.top2); px(bx + 8, FL - 3, 1, 3, th.top2); } else if (rnd(n + 9) > 0.78) { px(bx + 6, FL - 7, 2, 7, th.top2); px(bx + 4, FL - 11, 6, 5, th.gem); } }
}
const OUT = "#1a1530";
/** The hero: hooded cape, big eyes. (x, y) is between the feet; k is how many grid pixels one of ours takes. */
function hero(x, y, k, o) {
  const { step: st = 0, look = 0, m, md, open, air = 0, face = 1, down = 0, wave = 0, col = A, hold = false } = o, dk = dark(col, 0.28), lt = light(col, 0.35), skin = o.skin || "#f2b98a";
  const q = (a, b, w, h, c) => px(x + (face > 0 ? a : -a - w) * k, y + b * k, w * k, h * k, c), b = (!air && Math.abs(st) > 0.5 ? -1 : 0) + down;
  const flap = r(3 + Math.abs(st) * 4 + air * 5); q(-15 - flap, -27 + b, 9 + flap, 14, OUT); q(-14 - flap, -26 + b, 9 + flap, 12, dk); q(-14 - flap, -16 + b, 5, air ? 2 : 5, dk);
  const l1 = r(st * 5), up = air ? 4 : 0; for (const [lx, u] of [[-6 + l1, l1 > 0 ? 2 : 0], [2 - l1, l1 < 0 ? 2 : 0]]) { q(lx - 1, -11 - up, 7, 11 - u, OUT); q(lx, -11 - up, 5, 7 - u, "#3a3f73"); q(lx, -4 - up - u, 7, 4, "#6b3a2a"); }
  q(-10, -28 + b, 20, 18, OUT); q(-9, -27 + b, 18, 16, col); q(-9, -27 + b, 5, 12, lt); q(-9, -14 + b, 18, 3, dk); q(-2, -20 + b, 4, 4, "#ffe08a");
  const arm = wave ? [12, -44 + b + r(Math.sin(wave * 12) * 2), 6, 19] : hold ? [13, -44 + b, 6, 20] : air ? [9, -34 + b, 9, 6] : [6 + r(st * 3), -24 + b, 6, 11]; q(arm[0] - 1, arm[1] - 1, arm[2] + 2, arm[3] + 2, OUT); q(...arm, col); q(arm[0], arm[1] + (wave || hold || air ? 0 : arm[3] - 4), arm[2] > 7 ? 4 : arm[2], 5, skin);
  const t0 = -58 + b; q(-15, t0 + 5, 31, 26, OUT); q(-11, t0, 23, 34, OUT); q(-14, t0 + 6, 29, 24, col); q(-10, t0 + 1, 21, 32, col); q(-12, t0 + 5, 6, 20, lt); q(-4, t0 - 4, 7, 5, OUT); q(-3, t0 - 3, 5, 5, col);
  q(-8, t0 + 9, 23, 19, OUT); q(-7, t0 + 10, 21, 17, skin); q(-7, t0 + 10, 21, 3, dark(skin, 0.2));
  const ex = clamp(r(look * 2), -1, 1), eh = md[3] > 1.1 ? 8 : 7; for (const e of [-3, 7]) { if (open < 0.4) q(e, t0 + 17, 5, 2, OUT); else { q(e - 1, t0 + 13, 6, eh, "#fff"); q(e + 1 + ex, t0 + 15, 3, eh - 3, OUT); q(e + 1 + ex, t0 + 15, 1, 1, "#fff"); } q(e - 1, t0 + 11 - (md[0] > 0.5 ? 1 : 0), 6, 1, "#5a2f22"); }
  q(-6, t0 + 21, 3, 2, "#f0857a"); q(12, t0 + 21, 2, 2, "#f0857a");
  const [op] = m, lip = "#7a1f33"; if (op > 0.5) { q(1, t0 + 21, 6, 5, lip); q(2, t0 + 24, 4, 2, "#f0857a"); } else if (op > 0.12) q(1, t0 + 22, 6, 3, lip); else { q(1, t0 + 23, 6, 1, lip); const y1 = md[2] > 0.3 ? 22 : md[2] < 0 ? 24 : 0; if (y1) { q(0, t0 + y1, 1, 1, lip); q(7, t0 + y1, 1, 1, lip); } }
}
function blob(x, y, k, t, c = "#8a4fd0") {
  const s1 = Math.sin(t * 9), w = 18 + r(s1 * 2), h = 24 - r(s1 * 3), q = (a, b, ww, hh, col) => px(x + a * k, y + b * k, ww * k, hh * k, col);
  q(-w - 1, -h + 7, w * 2 + 2, h - 7, OUT); q(-w + 5, -h - 1, w * 2 - 10, h, OUT); q(-w, -h + 8, w * 2, h - 9, c); q(-w + 6, -h, w * 2 - 12, h - 1, c); q(-w + 5, -h + 4, 5, 5, light(c, 0.45)); q(-w + 3, -4, w * 2 - 6, 3, dark(c, 0.3));
  for (const e of [-12, 2]) { q(e, -h + 9, 9, 8, "#fff"); q(e + 1, -h + 12, 4, 5, OUT); } q(-13, -h + 7, 6, 2, OUT); q(-8, -h + 9, 3, 2, OUT); q(6, -h + 7, 6, 2, OUT); q(3, -h + 9, 3, 2, OUT); q(-8, -5, 14, 3, OUT); q(-6, -5, 3, 2, "#fff"); q(1, -5, 3, 2, "#fff");
}
const coin = (x, y, t, k = 1) => { const w = Math.max(2, Math.abs(r(Math.cos(t * 7) * 7))) * k; px(x - w - 1, y - 8 * k, w * 2 + 2, 16 * k, OUT); px(x - w, y - 7 * k, w * 2, 14 * k, "#ffc93d"); px(x - w * 0.4, y - 4 * k, Math.max(1, w * 0.6), 8 * k, "#fff0a0"); };
const heart = (x, y, c) => [[1, 0, 3], [6, 0, 3], [0, 1, 10], [0, 2, 10], [0, 3, 10], [1, 4, 8], [2, 5, 6], [3, 6, 4], [4, 7, 2]].forEach(([a, b, w]) => px(x + a, y + b, w, 1, c));
const plate = (x, y, w, h, c, edge = "#fff") => { px(x - 3, y - 1, w + 6, h + 2, OUT); px(x - 1, y - 3, w + 2, h + 6, OUT); px(x - 2, y, w + 4, h, edge); px(x, y - 2, w, h + 4, edge); px(x, y, w, h, c); };
const hearts = (t) => 3 - Math.min(2, D.shots.filter((s) => s.bad && s.at <= t).length);

frame = (t) => {
  const tp = Math.floor(t * 24 + 0.001) / 24, k = shotAt(t), s = D.shots[k], act = DOES[k], b = D.beats[s.beat], name = HERE[k], th = TH[name], age = t - s.a, st = lastStress(t);
  g.setTransform(1, 0, 0, 1, 0, 0);
  const hit = s.bad && t >= s.at && t < s.at + 0.35; if (hit) g.translate(Math.floor(t * 30) % 2 ? 2 : -2, 0);
  sky(tp, name, th); earth(tp, th);
  const run1 = RUN[k], panel = ["list", "image", "stat"].includes(s.show), close = !run1 && !panel, K = close ? 3 : 2, foe = s.bad || act === "argue", friend = PAIR[k] && !foe && !["list", "image"].includes(s.show), hx = s.show === "list" || s.show === "image" ? 70 : close ? (foe || friend || act === "work" ? 76 : s.icon ? 100 : 135) : friend ? 128 : 92;
  // a jump that peaks on the stressed word
  const rise = st.next < 0.2 ? 1 - st.next / 0.2 : 0, fall = st.age < 0.26 ? 1 - st.age / 0.26 : 0, jump = act === "sleep" || act === "work" ? 0 : Math.max(outCubic(rise), 1 - Math.pow(1 - fall, 2)) * (close ? 14 : 40);
  const foot = FL + (close ? 34 : 1), phase = travel(tp) / 13, gait = run1 ? Math.sin(phase) : 0, m = mouth(t), md = mood(t), open = act === "sleep" ? 0 : blink(t, 6);
  // the block overhead holds the idea
  const bx = close ? 192 : 135, by = close ? 108 : 116, kick = st.age < 0.18 ? -r(8 * Math.sin(st.age / 0.18 * Math.PI)) : 0, drop = k ? r((1 - Math.min(outBack(age / 0.25), 1)) * -120) : 0;
  if (s.show === "stat") { const q = k ? outCubic(span(t, s.a, Math.max(s.at + 0.2, s.a + 0.5))) : 1, num = parseFloat(s.stat.replace(/,/g, "").replace(/^[^\d]*/, "")), txt = isNaN(num) ? s.stat : s.stat.replace(/[\d,.]*\d/, (num * q).toFixed(/\.\d/.test(s.stat) ? 1 : 0)), z = clamp(Math.floor(226 / textW(s.stat, 1)), 2, 9); plate(14, 64, 242, 122, "#241c4a", A); say("SCORE", 135, 73, 2, "#fff", true); say(txt, 135, 131 - z * 3.5, z, "#ffd84d", true, "#7a2f1f"); for (let i = 0; i < 12; i++) px(24 + i * 19, 175, 14, 5, i / 12 < q ? A : "#453a78"); }
  else if (s.show === "list") { const n = b.items.length; plate(20, 62, 230, 34 + n * 32, "#241c4a", A); say(brief(b.kicker || "ITEMS FOUND", 18), 135, 71, 2, A, true); b.items.forEach((it, i) => { const y = 92 + i * 32, hot = t >= it.at - 0.05, z = textW(it.t, 2) > 182 ? 1 : 2; px(28, y, 26, 26, hot ? A : "#453a78"); if (hot) { if (it.i) pic(it.i, 41, y + 13, 24, inkOn(A)); else say(String(i + 1), 41, y + 6, 2, inkOn(A), true); say(it.t, 62, y + (z === 2 ? 6 : 10), z, t - it.at < 0.25 ? "#ffd84d" : "#fff"); } else say("?", 41, y + 6, 2, "#8078b0", true); }); }
  else if (s.show === "image") plate(33, 64, 204, 142, "#111", A);
  else if (s.icon) { const y = by + kick + drop, z = close ? 64 : 76; if (!close) for (const i of [-1, 1]) { const x1 = bx + i * (z / 2 + 15); px(x1 - 11, y - 11, 22, 22, OUT); px(x1 - 10, y - 10, 20, 20, th.dirt); px(x1 - 10, y - 10, 20, 2, light(th.dirt, 0.35)); px(x1 - 1, y - 10, 1, 20, th.dirt2); px(x1 - 10, y - 1, 20, 1, th.dirt2); } plate(bx - z / 2, y - z / 2, z, z, "#ffc93d", "#fff3c0"); px(bx - z / 2, y + z / 2 - 5, z, 5, "#d98f20"); for (const [a, c] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) px(bx + a * (z / 2 - 5) - 2, y + c * (z / 2 - 6) - 2, 3, 3, "#a8601a"); pic(s.icon, bx, y - 1, z - 14, OUT, 2.1); }
  else { const key = brief(s.key, 12), z = clamp(Math.floor(236 / Math.max(1, textW(key, 1))), 2, 5); say(key, 135, (close ? 84 : 122) + kick, z, "#fff", true, OUT); }
  if (!panel) { for (let i = 0; i < 3 && st.age < 0.7; i++) { const u = st.age / 0.7; coin(bx + (i - 1) * 26 * (0.4 + u), by - 44 - Math.sin(u * Math.PI) * 14 + i * 5, t + i); } if (st.age < 0.6 && st.n) say("+100", bx + 26, by + 46 - st.age * 20, 1, "#fff", false, OUT); }
  if (run1) for (let i = 0; i < 4; i++) { const x1 = ((i * 96 + 200 - travel(tp)) % 384 + 384) % 384 - 20; if (x1 > hx + 14) coin(x1, FL - 24 - (i % 2) * 22, t + i * 0.4); }
  if (act === "push") { const x1 = hx + 52; px(x1 - 21, FL - 41, 42, 42, OUT); px(x1 - 20, FL - 40, 40, 40, "#b9773f"); px(x1 - 20, FL - 40, 40, 5, "#e0a060"); px(x1 - 20, FL - 5, 40, 5, "#84472b"); for (let i = 0; i < 26; i += 2) px(x1 - 14 + i, FL - 33 + i, 4, 3, "#84472b"); }
  if (act === "work" && close) { const x1 = hx + 60; px(x1, foot - 58, 124, 8, OUT); px(x1 + 1, foot - 57, 122, 6, "#a8623a"); px(x1 + 8, foot - 50, 8, 50, "#84472b"); px(x1 + 104, foot - 50, 8, 50, "#84472b"); px(x1 + 24, foot - 114, 76, 54, OUT); px(x1 + 27, foot - 111, 70, 46, "#1f3f4f"); for (let i = 0; i < 6; i++) px(x1 + 32, foot - 106 + i * 7, (tp * 60 + i * 23) % 58, 3, i % 2 ? A : "#6fe0a0"); }
  if (foe && !["list", "image"].includes(s.show)) blob(close ? 206 : 218 - (hit ? 14 : 0), close ? FL + 32 : FL, close ? 2 : 1, tp); else if (friend && !(act === "work" && close)) hero(close ? 196 : hx - 62, foot, K, { step: run1 ? Math.sin(phase + 2) : 0, m: MOUTHS.M, md: MOODS.happy, open: blink(t, 11), face: close ? -1 : 1, col: "#4fb8d8", skin: "#a86b45" });
  if (act === "wave" || s.kind === "cta") { const x1 = 236; px(x1, FL - 150, 4, 150, OUT); px(x1 + 1, FL - 149, 2, 149, "#e8ecf7"); px(x1 - 1, FL - 154, 6, 6, "#ffd84d"); const up = r(60 * (k ? 1 - outCubic(age / 0.6) : 0)); for (let i = 0; i < 40; i++) px(x1 - i, FL - 144 + up + i * 0.35 + r(Math.sin(t * 6 + i * 0.2) * 2), 1, 28 - i * 0.7, i % 12 < 6 ? A : light(A, 0.25)); }
  hero(hx, foot - jump, K, { step: gait, look: s.icon ? 1 : drift(t, 3), m, md, open, air: jump > 6 ? 1 : 0, down: act === "fall" || act === "sleep" ? 3 : run1 ? 0 : r(Math.sin(t * 4) * 0.8 + 0.5), wave: act === "wave" ? t : 0, hold: act === "hold" || act === "show" });
  if (act === "sleep") for (let i = 0; i < 3; i++) { const u = (t * 0.5 + i / 3) % 1; say("Z", hx + 50 + u * 26, 210 - u * 50, 2 + r(u * 2), "#fff", false, OUT); }
  if (act === "cheer") for (let i = 0; i < 40; i++) { const u = (t * 0.7 + rnd(i)) % 1; px(rnd(i + 9) * PW, 50 + u * 290, 4, 3, [A, "#ffd84d", "#5fe0ff", "#fff"][i % 4]); }
  if (hit && Math.floor(t * 20) % 2) { g.globalAlpha = 0.25; px(-4, 0, PW + 8, PH, "#ff3050"); g.globalAlpha = 1; }
  g.setTransform(1, 0, 0, 1, 0, 0);
  // a new level wipes in as blocks
  if (k && s.first && age < 0.2) for (let j = 0; j < 30; j++) for (let i = 0; i < 17; i++) if ((i + j * 0.6) / 35 > (age + 0.03) / 0.23) px(i * 16, j * 16, 16, 16, OUT);
  px(0, 0, PW, 34, OUT); px(0, 34, PW, 2, A); say("LV" + (s.beat + 1), 12, 14, 2, "#fff"); for (let i = 0; i < 3; i++) heart(66 + i * 14, 16, i < hearts(t) ? "#ff4f6e" : "#4a4270"); coin(134, 20, 0, 0.7); say(String(st.n * 100).padStart(5, "0"), 146, 14, 2, "#ffd84d"); px(214, 17, 46, 7, "#4a4270"); px(215, 18, 44 * t / D.total, 5, A);
  const c = D.captions ? D.caps.find((q) => t >= q.a - 1e-3 && t < q.b) : null;
  if (c) {
    const words = c.i.map((i) => D.words[i][0]), now = c.i.reduce((best, i) => t >= D.words[i][1] - 0.03 ? i : best, c.i[0]); let z = 3, rows;
    for (; z > 0; z--) { rows = [[]]; let w = 0; words.forEach((word, i) => { const ww = textW(word, z) + 5 * z; if (w && w + ww > 214) { rows.push([]); w = 0; } rows[rows.length - 1].push([word, c.i[i]]); w += ww; }); if (rows.length < 3 && words.every((v) => textW(v, z) < 208)) break; }
    const lead = z * (latin(words.join(" ")) ? 10 : 13), h = rows.length * lead + 10, y0 = 371 - h / 2; plate(18, y0, 212, h, "#241c4a", "#fff");
    rows.forEach((row, j) => { let x = 124 - (row.reduce((sum, [word]) => sum + textW(word, z), 0) + (row.length - 1) * 5 * z) / 2; for (const [word, i] of row) { say(word, x, y0 + 5 + (lead - 7 * z) / 2 + j * lead, z, i === now ? "#ffd84d" : i < now ? "#ffffff" : "#a59cd6"); x += textW(word, z) + 5 * z; } });
  }
  photo(t, () => ({ x: 132, y: 256, w: 816, h: 568 }));
};
