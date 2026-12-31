// Shared acting and drawing helpers. Everything is a function of the time in seconds; nothing keeps state between frames.
const W = 1080, H = 1920, A = D.accent;
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const mix = (a, b, k) => a + (b - a) * k;
const span = (t, a, b) => clamp((t - a) / Math.max(b - a, 1e-4));
const smooth = (k) => k * k * (3 - 2 * k);
const outCubic = (k) => 1 - Math.pow(1 - clamp(k), 3);
const outBack = (k, s = 1.7) => { k = clamp(k) - 1; return 1 + (s + 1) * k * k * k + s * k * k; };
const inCubic = (k) => Math.pow(clamp(k), 3);
/** A spring let go at 0 that settles on 1. */
const spring = (t, f = 2.4, d = 6) => t <= 0 ? 0 : 1 - Math.exp(-d * t) * Math.cos(2 * Math.PI * f * t);
const bump = (t, at, up = 0.12, down = 0.35) => t < at ? smooth(span(t, at - up, at)) : 1 - smooth(span(t, at, at + down));
/** Repeatable "random" number in [0, 1) for any number. */
const rnd = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
/** Smooth wandering value in [-1, 1]. */
const drift = (t, seed) => { const i = Math.floor(t), f = smooth(t - i); return mix(rnd(i + seed * 57.3), rnd(i + 1 + seed * 57.3), f) * 2 - 1; };
const n1 = (v) => Math.round(v * 10) / 10;
const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const hex = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
const tint = (c, to, k) => { const a = hex(c), b = hex(to); return "#" + a.map((v, i) => Math.round(mix(v, b[i], k)).toString(16).padStart(2, "0")).join(""); };
const dark = (c, k) => tint(c, "#000000", k), light = (c, k) => tint(c, "#ffffff", k);
const lum = (c) => { const [r, g, b] = hex(c); return (0.3 * r + 0.59 * g + 0.11 * b) / 255; };
const inkOn = (c) => lum(c) > 0.55 ? "#17130f" : "#ffffff";

// ---- svg pieces
const P = (d, fill = "none", extra = "") => `<path d="${d}" fill="${fill}" ${extra}/>`;
const L = (d, stroke, w, extra = "") => `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${extra}/>`;
const C = (x, y, r, fill, extra = "") => `<circle cx="${n1(x)}" cy="${n1(y)}" r="${n1(Math.max(r, 0))}" fill="${fill}" ${extra}/>`;
const O = (x, y, rx, ry, fill, extra = "") => `<ellipse cx="${n1(x)}" cy="${n1(y)}" rx="${n1(Math.max(rx, 0))}" ry="${n1(Math.max(ry, 0))}" fill="${fill}" ${extra}/>`;
const R = (x, y, w, h, fill, r = 0, extra = "") => `<rect x="${n1(x)}" y="${n1(y)}" width="${n1(Math.max(w, 0))}" height="${n1(Math.max(h, 0))}" rx="${r}" fill="${fill}" ${extra}/>`;
const G = (tf, body, extra = "") => `<g transform="${tf}" ${extra}>${body}</g>`;
const at = (x, y, s = 1, r = 0, sy = s) => `translate(${n1(x)} ${n1(y)}) rotate(${n1(r)}) scale(${Math.round(s * 1000) / 1000} ${Math.round(sy * 1000) / 1000})`;
const svg = (body, defs = "") => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}"><defs>${defs}</defs>${body}</svg>`;
const lin = (id, stops, x2 = 0, y2 = 1) => `<linearGradient id="${id}" x1="0" y1="0" x2="${x2}" y2="${y2}">${stops.map(([o, c, a = 1]) => `<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`).join("")}</linearGradient>`;
const rad = (id, stops, extra = "") => `<radialGradient id="${id}" ${extra}>${stops.map(([o, c, a = 1]) => `<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`).join("")}</radialGradient>`;
/** An icon centred on (x, y); k from 0 to 1 draws it on. */
const icon = (name, x, y, size, color, w = 2, k = 1) => D.icons[name] ?
  `<svg x="${n1(x - size / 2)}" y="${n1(y - size / 2)}" width="${n1(size)}" height="${n1(size)}" viewBox="-1 -1 26 26" fill="none" stroke="${color}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"${k < 1 ? ` stroke-dasharray="1" stroke-dashoffset="${(1 - k).toFixed(3)}"` : ""}>${D.icons[name]}</svg>` : "";

const ruler = document.createElement("canvas").getContext("2d");
const wide = (s, size, weight = 800, font = D.font) => { ruler.font = `${weight} ${size}px ${font}`; return ruler.measureText(s).width; };
/** One line of text, made smaller if it would be wider than max. */
function T(s, x, y, size, fill, { max = 0, anchor = "middle", weight = 800, font = "", extra = "" } = {}) {
  if (max) { const w = wide(s, size, weight, font || D.font); if (w > max) size *= max / w; }
  return `<text x="${n1(x)}" y="${n1(y)}" font-size="${n1(size)}" font-weight="${weight}" text-anchor="${anchor}" fill="${fill}" ${font ? `style="font-family:${font.replace(/"/g, "'")}"` : ""} ${extra}>${esc(s)}</text>`;
}
/** Text in up to `lines` lines inside a box, centred on (x, y). */
function wrap(s, x, y, size, fill, max, lines = 3, o = {}) {
  const words = String(s).split(/\s+/).filter(Boolean);
  let rows = [];
  for (; size > 20; size *= 0.93) {
    rows = [];
    for (const w of words) {
      const last = rows[rows.length - 1];
      if (last !== undefined && wide(last + " " + w, size, o.weight || 800) <= max) rows[rows.length - 1] = last + " " + w;
      else rows.push(w);
    }
    if (rows.length <= lines && rows.every((r) => wide(r, size, o.weight || 800) <= max)) break;
  }
  const lead = size * 1.12, top = y - (rows.length - 1) * lead / 2 + size * 0.35;
  return rows.map((r, i) => T(r, x, top + i * lead, size, fill, { max, ...o })).join("");
}
/** The longest end of a sentence that is short enough for a sign. */
const brief = (s, n = 34) => { const w = String(s).trim().split(/\s+/); let out = ""; for (const x of w) { if ((out + " " + x).length > n) break; out += (out ? " " : "") + x; } out = (out || String(s).slice(0, n)).replace(/[,;:।.]+$/, "");
  for (let i = 0; i < 3 && /\s/.test(out); i++) out = out.replace(/\s+(the|a|an|of|from|to|and|or|but|has|have|is|are|was|in|on|at|for|with|that|my|your|his|her|its|no|not|he|she|it|you|we|by|as|who|ki|ke|ka|ko|se|mein|hai|aur|है|की|के|का|को|से|में|और)$/i, "").replace(/[,;:।.]+$/, ""); return out; };

// ---- who says what, when
const shotAt = (t) => { let k = 0; while (k + 1 < D.shots.length && t >= D.shots[k + 1].a - 1e-3) k++; return k; };
const wordAt = (t) => { for (let i = D.words.length - 1; i >= 0; i--) if (t >= D.words[i][1] - 1e-3) return i; return 0; };
const stresses = D.words.filter((w) => w[3]).map((w) => w[1]);
/** Seconds since the last stressed word, and how many there have been. */
const lastStress = (t) => { let n = 0; while (n < stresses.length && stresses[n] <= t) n++; return { n, age: n ? t - stresses[n - 1] : 9, next: n < stresses.length ? stresses[n] - t : 9 }; };
const punch = (t) => { const s = lastStress(t); return Math.max(Math.exp(-s.age * 5) * clamp(s.age / 0.07), s.next < 0.07 ? 0 : 0); };

// ---- mouths. A shape is [open, wide, round, teeth, tongue]
const MOUTHS = { M: [0, 0.9, 0, 0, 0], A: [1, 0.95, 0.1, 0.7, 0.7], E: [0.45, 1.25, 0, 1, 0.3], O: [0.8, 0.62, 0.9, 0.1, 0.4], U: [0.36, 0.42, 1, 0, 0],
  F: [0.16, 0.95, 0, 1, 0], L: [0.5, 0.95, 0.1, 0.6, 1], S: [0.24, 1.1, 0, 1, 0] };
const SOUND = [[/[mbpमबपभफ]/, "M"], [/[fvw]/, "F"], [/[aâāअआाह]/, "A"], [/[eiyéíइईिीेैएय]/, "E"], [/[oóओऔोौ]/, "O"], [/[uúउऊुूव]/, "U"], [/[ltdnrलटडतदनर]/, "L"], [/[szcjxgkqhकखगचछजसशष]/, "S"], [/[0-9]/, "A"]];
const spoken = D.words.map(([text, s, e]) => {
  let seq = [];
  for (const ch of text.toLowerCase()) for (const [re, m] of SOUND) if (re.test(ch)) { if (seq[seq.length - 1] !== m) seq.push(m); break; }
  if (!seq.length) seq = ["A", "M"];
  const most = Math.max(1, Math.round((e - s) / 0.085));
  if (seq.length > most) { const open = seq.filter((m) => "AEO".includes(m)); const pick = open.length >= most ? open : seq; seq = Array.from({ length: most }, (_, i) => pick[Math.floor(i * pick.length / most)]); }
  return { s, e, seq };
});
/** The mouth at a moment, blended between neighbouring sounds; closed between words. */
function mouth(t) {
  const shape = (u) => {
    for (const w of spoken) if (u >= w.s && u < w.e) return MOUTHS[w.seq[Math.min(w.seq.length - 1, Math.floor((u - w.s) / (w.e - w.s) * w.seq.length))]];
    return MOUTHS.M;
  };
  const near = [-0.035, 0, 0.035].map((d) => shape(t + d)), k = [0.25, 0.5, 0.25];
  return [0, 1, 2, 3, 4].map((i) => near.reduce((sum, m, j) => sum + m[i] * k[j], 0));
}
/** 1 = open, 0 = shut. */
function blink(t, seed = 1) {
  let at = 0.9 + rnd(seed) * 1.2, n = 0, open = 1;
  while (at < t + 0.2) { open = Math.min(open, clamp(Math.abs(t - at) / 0.085)); at += 1.7 + rnd(seed + ++n * 3.7) * 2.6; if (rnd(seed + n * 9.1) > 0.8) at -= 1.4; }
  return open;
}
// ---- moods: [inner brow, outer brow, smile, eye size, lower lid]
const MOODS = { happy: [0.1, 0.35, 1, 0.9, 0.45], excited: [0.6, 0.7, 0.85, 1.02, 0.15], worried: [0.85, -0.35, -0.7, 1.05, 0], curious: [0.7, 0.05, 0.1, 1.05, 0.05], wow: [1, 1, 0.2, 1.25, 0], sly: [-0.5, 0.3, 0.6, 0.86, 0.35], calm: [0.1, 0.1, 0.5, 1, 0.1] };
const moodOf = (k) => { const s = D.shots[k]; return s.mood || ["calm", "happy", "sly", "curious", "happy"][k % 5]; };
function mood(t) {
  const k = shotAt(t), now = MOODS[moodOf(k)], was = MOODS[moodOf(Math.max(k - 1, 0))], f = k ? smooth(span(t, D.shots[k].a, D.shots[k].a + 0.22)) : 1;
  return now.map((v, i) => mix(was[i], v, f));
}

// ---- captions
const capBox = document.getElementById("w2cap");
let capKey = "";
/** Draw the caption that belongs to t: centred on y, `make(word, now, past)` styles each word. */
function caption(t, y, size, make, boxStyle = "") {
  const g = D.captions ? D.caps.find((c) => t >= c.a - 1e-3 && t < c.b) : null;
  const now = g ? g.i.reduce((best, i) => t >= D.words[i][1] - 0.03 ? i : best, g.i[0]) : -1;
  const age = g ? t - g.a : 0;
  if (!g) { if (capKey !== "") { capBox.innerHTML = ""; capKey = ""; } return; }
  const own = window.__cap || {};  // where and how big the creator wants them
  if (own.y) y = own.y;
  let fit = size *= own.k || 1;
  const line = g.i.map((i) => D.words[i][0]).join(" "), w = wide(line.toUpperCase(), size, 800);
  if (w > 1500) fit *= 1500 / w;
  const longest = Math.max(...g.i.map((i) => wide(D.words[i][0].toUpperCase(), fit, 800)));
  if (longest > 800) fit *= 800 / longest;
  capBox.style.cssText = `font-size:${n1(fit)}px;top:${n1(y)}px;transform:translateY(-50%) scale(${g.a > 0 ? (0.86 + 0.14 * outBack(age / 0.16)).toFixed(3) : 1});${boxStyle}`;
  const html = g.i.map((i) => { const [style, word] = make(D.words[i][0], i === now, i < now); return `<span style="${style}">${esc(word)}</span>`; }).join("");
  if (html !== capKey) { capBox.innerHTML = html; capKey = html; }
}

// ---- the creator's photos
function photo(t, place) {
  D.beats.forEach((b, n) => {
    if (!b.image) return;
    const el = document.getElementById("w2p" + n), on = t >= b.a - 1e-3 && t < b.b;
    if (!on) { el.style.display = "none"; return; }
    const p = place(outBack(b.a > 0.05 ? (t - b.a) / 0.4 : 1), b);
    el.style.cssText = `display:block;width:${n1(p.w)}px;height:${n1(p.h)}px;border-radius:${p.r || 0}px;transform:translate(${n1(p.x)}px,${n1(p.y)}px) rotate(${n1(p.turn || 0)}deg) scale(${(p.s ?? 1).toFixed(3)});${p.css || ""}`;
  });
}

const layers = { w2back: "", w2front: "" };
function paint(id, html) { if (layers[id] !== html) { document.getElementById(id).innerHTML = html; layers[id] = html; } }

let frame = () => {};
function run() {
  // The setter runs on every seek, even one that silences callbacks, so a seek always repaints.
  let now = 0;
  const clock = { get t() { return now; }, set t(v) { now = v; frame(clamp(v, 0, D.total)); } };
  tl.fromTo(clock, { t: 0 }, { t: D.total, duration: D.total, ease: "none", immediateRender: false }, 0);
  frame(0);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { capKey = "?"; frame(clamp(tl.time(), 0, D.total)); });
}
