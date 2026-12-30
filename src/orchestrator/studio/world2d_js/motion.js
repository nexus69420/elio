// Shared by the formats without characters (worlds_motion.py): real font cuts, measured ink, and boxes that text always fits.
let sizes = {};
/** The ink of a line of type at size 1: advance width, and how far it reaches up, down, left and right of its origin. */
function ink(s, face) {
  const id = face + "|" + s;
  if (!sizes[id]) {
    ruler.font = `400 200px ${D.faces[face]}`;
    const m = ruler.measureText(s);
    sizes[id] = { w: m.width / 200, up: m.actualBoundingBoxAscent / 200, down: m.actualBoundingBoxDescent / 200, l: -m.actualBoundingBoxLeft / 200, r: m.actualBoundingBoxRight / 200 };
    sizes[id].h = Math.max(0.2, sizes[id].up + sizes[id].down); sizes[id].iw = Math.max(0.05, sizes[id].r - sizes[id].l);
  }
  return sizes[id];
}
const css = (face) => `style="font-family:${D.faces[face].replace(/"/g, "'")};font-weight:400"`;
const tx = (s, x, y, size, fill, face, anchor = "start", extra = "") =>
  `<text x="${n1(x)}" y="${n1(y)}" font-size="${n1(size)}" text-anchor="${anchor}" fill="${fill}" ${css(face)} ${extra}>${esc(s)}</text>`;
/** Type whose ink fills the box exactly, stretched if need be. */
const slab = (s, x, y, w, h, fill, face, extra = "") => {
  const m = ink(s, face), sx = w / m.iw / 100, sy = h / m.h / 100;
  return `<g transform="translate(${n1(x - m.l * 100 * sx)} ${n1(y + m.up * 100 * sy)}) scale(${sx.toFixed(4)} ${sy.toFixed(4)})"><text font-size="100" fill="${fill}" ${css(face)} ${extra}>${esc(s)}</text></g>`;
};
/** Words in rows no wider than max, as large as `size` allows with at most `lines` rows. A single long word shrinks to fit. */
function rowsFit(words, face, max, size, lines, least = 26) {
  const tries = (z) => {
    const rows = [[]]; let w = 0;
    words.forEach((word, i) => { const ww = ink(word, face).w * z, gap = 0.26 * z; if (w && w + gap + ww > max) { rows.push([]); w = 0; } rows[rows.length - 1].push(i); w += (w ? gap : 0) + ww; });
    return { rows, over: words.some((word) => ink(word, face).w * z > max) };
  };
  let got = tries(size);
  while ((got.rows.length > lines || got.over) && size > least) { size *= 0.95; got = tries(size); }
  for (let m = max; got.rows.length > 1;) {  // even rows rather than a last word on its own
    m *= 0.95; const was = max; max = m; const next = tries(size); max = was; if (next.rows.length > got.rows.length || next.over || m < was * 0.5) break; got = next;
  }
  return { size, rows: got.rows, xs: got.rows.map((row) => { let x = 0; return row.map((i) => { const at = x; x += (ink(words[i], face).w + 0.26) * size; return at; }); }), ws: got.rows.map((row) => row.reduce((sum, i) => sum + ink(words[i], face).w * size, 0) + (row.length - 1) * 0.26 * size) };
}
const contrast = (a, b) => { const l = (c) => { const [r, g, u] = hex(c).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * r + 0.7152 * g + 0.0722 * u; }; const x = l(a), y = l(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
const legible = (c, on, least = 3, ink1 = "#101012") => contrast(c, on) >= least ? c : contrast(ink1, on) > contrast("#ffffff", on) ? ink1 : "#ffffff";
const inOut = (k) => { k = clamp(k); return k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2; };
const outExpo = (k) => k >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp(k));
/** 0 until just before `at`, full size exactly at `at`, then a small settle. */
const land = (t, at, lead = 0.1) => t <= at - lead ? 0 : t < at ? outCubic((t - at + lead) / lead) : 1 + 0.05 * Math.sin((t - at) * 38) * Math.exp(-(t - at) * 14);
const unitAt = (list, t, early = 0) => { let k = 0; while (k + 1 < list.length && t >= list[k + 1].a - early - 1e-3) k++; return k; };
const clean = (s) => String(s).replace(/^[\s"“”'(]+|[\s"“”'),.!?;:।…]+$/g, "") || String(s);
const deva = (s) => /[\u0900-\u097F]/.test(s);
// Text is measured, so everything is laid out again once the real fonts are in.
const relayout = [];
if (document.fonts && document.fonts.load)
  Promise.all(Object.values(D.faces).flatMap((f) => f.split(",").slice(0, 2)).map((f) => document.fonts.load(`40px ${f.trim()}`, "Aaहिन्दी0₹").catch(() => 0)))
    .then(() => { sizes = {}; relayout.forEach((f) => f()); Object.keys(layers).forEach((k) => { layers[k] = "?"; }); frame(clamp(tl.time(), 0, D.total)); });
