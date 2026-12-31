// Clear Explainer: one line crosses one big canvas and turns into whatever is being explained.
// Every stretch of speech is a station: a 1080x1920 field of colour. The line comes in at the top and leaves at the bottom.
const INK = "#0d1726", hueGap = (a, b) => { const h = (c) => { const [r, g, u] = hex(c), m = Math.max(r, g, u), d = m - Math.min(r, g, u) || 1; return (m === r ? (g - u) / d + 6 : m === g ? (u - r) / d + 2 : (r - g) / d + 4) % 6 * 60; }; const d = Math.abs(h(a) - h(b)); return Math.min(d, 360 - d); };
const Y = hueGap(A, "#ffc93c") > 38 ? "#ffc93c" : "#86d3ff", LW = 22, CX = 510, GUT = 1424, TOP = 196;
const theme = (bg, line, soft) => ({ bg, fg: contrast(INK, bg) > contrast("#ffffff", bg) ? INK : "#ffffff", line, soft, on: inkOn(line) === "#ffffff" ? "#ffffff" : INK });
const PALE = "#e6edf2", FIELDS = [theme(PALE, legible(A, PALE, 2.4, INK), tint(PALE, A, 0.16)), theme(A, legible(Y, A, 2, INK), tint(A, inkOn(A), 0.14)), theme("#ffffff", legible(A, "#ffffff", 2.4, INK), tint("#ffffff", A, 0.13)),
  theme(Y, legible(A, Y, 2.8, INK), tint(Y, INK, 0.12)), theme(INK, Y, tint(INK, "#ffffff", 0.13))];
const U = D.units, field = (k) => FIELDS[[0, 1, 2, 4, 3][k % 5]];

// ---- where the stations are: down, right, down, left, so the way never crosses itself
const SPOT = (() => { let x = 0, y = 0; return U.map((u, k) => { if (k) { const m = (k - 1) % 4; if (m === 0 || m === 2) y += H; else x += m === 1 ? W : -W; } return [x, y]; }); })();

// ---- the line
const meter = document.createElementNS("http://www.w3.org/2000/svg", "path"), lengths = {};
const long = (d) => { if (!(d in lengths)) { meter.setAttribute("d", d); lengths[d] = meter.getTotalLength(); } return lengths[d]; };
const point = (d, k) => { const n = long(d); meter.setAttribute("d", d); const p = meter.getPointAtLength(n * k); return [p.x, p.y]; };
/** A way through points with rounded corners. */
function way(pts, r = 64) {
  let d = `M${n1(pts[0][0])} ${n1(pts[0][1])}`;
  for (let i = 1; i < pts.length; i++) {
    const [x, y] = pts[i], [px, py] = pts[i - 1]; if (i === pts.length - 1) { d += `L${n1(x)} ${n1(y)}`; break; }
    const [nx, ny] = pts[i + 1], a = Math.hypot(x - px, y - py), b = Math.hypot(nx - x, ny - y), q = Math.min(r, a / 2, b / 2); if (q < 1) continue;
    d += `L${n1(x - (x - px) / a * q)} ${n1(y - (y - py) / a * q)}Q${n1(x)} ${n1(y)} ${n1(x + (nx - x) / b * q)} ${n1(y + (ny - y) / b * q)}`;
  }
  return d;
}
const drawn = (d, k, color, w = LW, extra = "") => k <= 0 ? "" : `<path d="${d}" fill="none" stroke="${color}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${k < 1 ? `stroke-dasharray="${n1(long(d) * k)} ${n1(long(d) + 60)}"` : ""} ${extra}/>`;
const pop = (t, at, d = 0.3) => t < at ? 0 : outBack((t - at) / d, 1.5);
const fit = (s, face, w, most) => Math.min(most, w / ink(s, face).iw);
const upWord = (s, x, y, size, fill, face, t, at, anchor = "start") => { const k = outExpo(span(t, at - 0.08, at + 0.2)); if (t < at - 0.08) return ""; return tx(s, x, y + (1 - k) * size * 0.35, size, fill, face, anchor, `opacity="${clamp(k * 1.6).toFixed(2)}"`); };
/** A block of set type: rows of words that rise in as they are said, the key word on a marker of colour. */
function set(words, x, y, w, size, lines, t, c, { mark = "", anchor = "start", face = "heavy", mid = true, ghost = false } = {}) {
  words = words.map((q, i) => i ? q : [caps(q[0]), ...q.slice(1)]);
  const f = rowsFit(words.map((q) => q[0]), face, w, size, lines), hi = words.some((q) => deva(q[0])), lead = f.size * (hi ? 1.42 : 1.12), y0 = y + f.size * 0.36 - (mid ? (f.rows.length - 1) * lead / 2 : 0); let back = "", front = "";
  f.rows.forEach((row, j) => row.forEach((i, n) => {
    const [s, at, key] = words[i], px = x + (anchor === "middle" ? -f.ws[j] / 2 : 0) + f.xs[j][n], py = y0 + j * lead, m = ink(s, face), k = outExpo(span(t, at - 0.14, at + 0.1));
    // the place of a word still to come, so a station is never a blank field
    if (ghost && t < at) back += `<g opacity="${(1 - span(t, at - 0.12, at)).toFixed(2)}">${R(px, py - f.size * 0.56, m.w * f.size, f.size * 0.4, c.soft, n1(f.size * 0.2))}</g>`;
    if (key && mark && t > at - 0.14) back += R(px - f.size * 0.13, py - f.size * (hi ? 1.02 : 0.88), (m.w + 0.26) * f.size * k, f.size * (hi ? 1.4 : 1.13), mark, n1(f.size * 0.12));
    front += upWord(s, px, py, f.size, key && mark ? legible(c.fg, mark, 4, INK) : c.fg, face, t, at);
  }));
  return back + front;
}
const disc = (x, y, r, fill, k) => k > 0 ? C(x, y, r * k, fill) : "";
const draws = (name, x, y, size, color, w, t, at) => t < at ? "" : icon(name, x, y, size, color, w, clamp((t - at) / 0.5));
const caps = (s) => deva(s) ? s : s[0].toUpperCase() + s.slice(1);

// ---- stations. way(k) gives the pieces of line [path, from, to]; art(k, t, c) everything around it
const VIEW = {
  /** Things that belong together, joined in the order they are said. */
  diagram: {
    spots: (u) => u.icons.length > 2 ? [[300, 420, 1], [720, 800, 0], [300, 1180, 1]] : [[330, 500, 1], [690, 1060, 0]],
    way(u) { const p = this.spots(u), r = 0, out = []; let from = [p[0][0], TOP];
      p.forEach(([x, y], i) => { const at = u.icons[i].at, mid = (from[1] + y) / 2; out.push([i ? way([from, [from[0], mid + 0], [x, mid], [x, y]]) : way([from, [x, y]]), i ? u.icons[i - 1].at + 0.3 : u.a - 0.2, Math.max(at, (i ? u.icons[i - 1].at : u.a) + 0.35)]); from = [x, y]; });
      out.push([way([from, [from[0], GUT]]), u.icons[p.length - 1].at + 0.35, u.icons[p.length - 1].at + 0.8]); return out; },
    art(u, t, c, k) { const p = this.spots(u), r = p.length > 2 ? 150 : 190; return p.map(([x, y, right], i) => { const n = u.icons[i], g = pop(t, n.at - 0.05), idle = 1 + 0.02 * Math.sin(t * 2.4 + i * 2), s = caps(n.t), room = right ? 960 - x - r - 40 : x - r - 40 - 60, size = fit(s, "heavy", room, 104);
      return disc(x, y, r + 26, c.bg, 1) + (g < 1 ? C(x, y, r - 8, "none", `stroke="${c.soft}" stroke-width="16"`) : "") + disc(x, y, r * idle, i % 2 ? c.fg : c.line, g) + draws(n.i, x, y, r * 1.12, i % 2 ? c.bg : c.on, 1.9, t, n.at) + upWord(s, right ? x + r + 40 : x - r - 40, y + size * 0.34, size, c.fg, "heavy", t, n.at + 0.08, right ? "start" : "end"); }).join(""); },
  },
  /** One thing, large. The dial around it keeps turning. */
  icon: {
    way: (u, k) => k % 2 ? [[way([[84, TOP], [84, GUT]]), u.a - 0.2, u.at + 0.4]] : [[way([[CX, TOP], [CX, 330]]), u.a - 0.2, u.a + 0.2], [way([[CX, 1290], [CX, GUT]]), u.at + 0.3, u.at + 0.7]],
    art(u, t, c, k) {
      const n = u.icons[0], g = pop(t, u.a - 0.1, 0.4), age = t - u.a;
      if (k % 2) return G(at(600, 1010, 1, -4 + 2.5 * Math.sin(t * 0.9)), icon(n.i, 0, 0, 760, c.soft, 1.25, clamp((t - u.a + 0.2) / 1.1))) + set(u.phrase, 170, 500, 780, 180, 3, t, c, { mark: c.line, ghost: true });
      let dial = ""; for (let i = 0; i < 72; i++) { const q = i / 72 * Math.PI * 2 + t * 0.16, on = i / 72 < span(t, u.a, u.a + 1.2), r0 = 352, r1 = i % 6 ? 372 : 394; dial += L(`M${n1(CX + Math.sin(q) * r0)} ${n1(690 - Math.cos(q) * r0)}L${n1(CX + Math.sin(q) * r1)} ${n1(690 - Math.cos(q) * r1)}`, on ? c.line : c.soft, 7); }
      const words = u.phrase.length > 2 ? u.phrase.filter((w) => w[2]) : u.phrase;
      return dial + disc(CX, 690, 316, c.line, g) + draws(n.i, CX, 690, 350 * (1 + 0.03 * Math.sin(t * 2)), c.on, 1.7, t, Math.min(n.at, u.a + 0.4)) + set(words, CX, 1196, 860, 128, 1, t, c, { anchor: "middle", ghost: true });
    },
  },
  /** Set type, or a question mark bent out of the line itself. */
  word: {
    ask: "M300 520C300 330 420 236 540 236C690 236 780 340 780 470C780 660 520 660 520 860",
    way(u, k) { if (u.ask) return [[`M300 ${TOP}L300 520`, u.a - 0.25, u.a - 0.02], [this.ask, u.a - 0.02, u.a + 0.7]];
      return k % 2 ? [[way([[930, TOP], [930, 400], [84, 400], [84, 1290], [CX, 1290], [CX, GUT]]), u.a - 0.2, Math.max(u.at + 0.4, u.a + 1.2)]] : [[way([[84, TOP], [84, 1230], [930, 1230], [930, GUT]]), u.a - 0.2, Math.max(u.at + 0.5, u.a + 1.2)]]; },
    art(u, t, c, k) {
      if (u.ask) return disc(520, 985, 34 * (1 + 0.1 * Math.sin(t * 5)), c.line, pop(t, u.a + 0.7)) + set(u.phrase, CX, 1220, 860, 128, 2, t, c, { mark: c.line, anchor: "middle", ghost: true });
      return set(u.phrase, 170, k % 2 ? 850 : 740, 770, 210, 4, t, c, { mark: c.line, ghost: true });
    },
  },
  /** Steps on a spine. Each one lights up when it is said. */
  list: {
    y: (u, i) => { const n = u.items.length, step = Math.min(270, 900 / n); return (u.head ? 620 : 500) + i * step + (4 - n) * 22; },
    way(u) { const x = 158; let from = TOP, out = []; u.items.forEach((q, i) => { const y = this.y(u, i); out.push([way([[x, from], [x, y]]), i ? u.items[i - 1].at + 0.25 : u.a - 0.2, Math.max(q.at, (i ? u.items[i - 1].at : u.a) + 0.3)]); from = y; }); const l = u.items[u.items.length - 1].at; out.push([way([[x, from], [x, GUT]]), l + 0.4, l + 0.9]); return out; },
    art(u, t, c) {
      const now = u.items.filter((q) => t >= q.at - 0.02).length - 1, head = u.head.split(/\s+/).filter(Boolean).map((s, i) => [s, u.a + 0.05 + i * 0.09, false]);
      return (head.length ? set(head, 270, 370, 680, 104, 2, t, c, { face: "bold" }) : "") + u.items.map((q, i) => {
        const y = this.y(u, i), g = pop(t, q.at - 0.04), live = i === now ? 1 + 0.04 * Math.sin(t * 5) : 1, s = caps(clean(q.t)), f = rowsFit(s.split(/\s+/), "heavy", 676, 98, 2, 40), lead = f.size * (deva(s) ? 1.35 : 1.1), words = s.split(/\s+/);
        return C(158, y, 34, c.bg, `stroke="${c.soft}" stroke-width="12"`) + disc(158, y, 76 * live, i === now ? c.line : c.fg, g) + (g > 0 ? (q.i ? draws(q.i, 158, y, 84, i === now ? c.on : c.bg, 2.2, t, q.at) : drawn(`M${122} ${y + 2}l26 26l48 -54`, clamp((t - q.at) / 0.3), i === now ? c.on : c.bg, 14)) : "")
          + f.rows.map((row, j) => upWord(row.map((w) => words[w]).join(" "), 280, y + f.size * 0.35 - (f.rows.length - 1) * lead / 2 + j * lead, f.size, c.fg, "heavy", t, q.at + j * 0.06)).join("");
      }).join("");
    },
  },
  /** Two things the sentence sets against each other. */
  versus: {
    way: (u) => [[way([[CX, TOP], [CX, 300]]), u.a - 0.25, u.a], [way([[CX, 720], [CX, 900]]), Math.min(u.pair.l.at, u.pair.r.at) + 0.3, Math.max(u.pair.r.at, u.pair.l.at)], [way([[CX, 1330], [CX, GUT]]), u.pair.r.at + 0.5, u.pair.r.at + 0.8]],
    art(u, t, c) {
      const { l, r, good } = u.pair, last = Math.max(l.at, r.at), judge = pop(t, last + 0.35);
      return [[l, 250, 0], [r, 880, 1]].map(([side, y, i]) => {
        const g = pop(t, side.at - 0.12, 0.35); if (!g) return R(60, y, 900, 470, "none", 44, `stroke="${c.soft}" stroke-width="8" stroke-dasharray="26 26" stroke-dashoffset="${n1(-t * 40)}"`);
        const chosen = good === i, lost = good >= 0 && !chosen, bg = chosen || (good < 0 && i) ? c.line : tint(c.bg, c.fg, 0.1), fg = legible(c.fg, bg, 4, INK), dim = lost ? 1 - 0.45 * clamp(judge) : 1, words = side.t.split(/\s+/).map((s, j) => [j ? s : caps(s), side.at + j * 0.12, false]);
        const body = R(-450, -235, 900, 470, bg, 44) + G("", side.i ? icon(side.i, -275, 0, 210, fg, 1.8, clamp((t - side.at) / 0.5)) : "", `opacity="${dim}"`) + `<g opacity="${dim.toFixed(2)}">${set(words, side.i ? -130 : -380, 0, side.i ? 510 : 760, side.i ? 104 : 132, 3, t, { ...c, fg })}</g>`;
        const badge = good < 0 || !judge ? "" : G(at(390, -212, judge), C(0, 0, 66, chosen ? c.fg : "#e5342b", `stroke="${c.bg}" stroke-width="12"`) + (chosen ? L("M-28 2L-8 23L30 -20", c.bg, 14) : L("M-22 -22L22 22M22 -22L-22 22", "#ffffff", 14)));
        return G(at(CX, y + 235, g * (chosen ? 1 + 0.012 * Math.sin(t * 3) : 1), lost ? -1.6 * clamp(judge) : 0), body + badge);
      }).join("");
    },
  },
  /** The creator's own picture. The line runs round it and holds it. */
  photo: {
    way: (u) => [[way([[CX, TOP], [CX, 262]]), u.a - 0.3, u.a - 0.05], [way([[CX, 262], [938, 262], [938, 1130], [82, 1130], [82, 262], [CX, 262]], 40), u.a - 0.05, u.a + 0.9], [way([[CX, 1330], [CX, GUT]]), u.a + 1, u.a + 1.4]],
    art: (u, t, c) => set(u.phrase, CX, 1240, 860, 112, 1, t, c, { mark: c.line, anchor: "middle", ghost: true }),
  },
  /** A figure, drawn as what it is: a share of a ring, so many of a thing, a year on a scale, or a counter. */
  stat: {
    form(u) { const f = u.fig; return f.post.startsWith("%") && f.n <= 100 ? "ring" : /^\d{4}$/.test(f.t) && f.n > 1500 && f.n < 2100 ? "year" : !f.dec && !f.pre && !/^[km%]/i.test(f.post) && f.n > 1 && f.n <= 60 ? "units" : "count"; },
    way(u) {
      const at = u.at, form = this.form(u);
      if (form === "ring") return [[way([[CX, TOP], [CX, 318]]), u.a - 0.2, Math.max(u.a + 0.1, at - 0.4)], [way([[CX, 1082], [CX, GUT]]), at + 0.7, at + 1.1]];
      if (form === "year") return [[way([[CX, TOP], [CX, 560]]), u.a - 0.2, at], [way([[CX, 1270], [CX, GUT]]), at + 0.4, at + 0.8]];
      if (form === "units") return [[way([[84, TOP], [84, GUT]]), u.a - 0.2, at + 0.9]];
      return [[way([[84, TOP], [84, 960], [930, 960], [930, GUT]]), u.a - 0.2, Math.max(at + 0.35, u.a + 0.6)]];
    },
    art(u, t, c) {
      const f = u.fig, form = this.form(u), at1 = u.at, k = outCubic(span(t, at1 - 0.45, at1 + 0.05)), label = u.label ? caps(u.label) : "";
      const now = f.n < 1 ? 0 : Math.round(f.n * k), raw = String(now), digits = f.t.includes(",") ? group(raw, f.t) : raw, s = f.pre + digits + (k >= 1 ? f.dec : "") + f.post, full = f.t, seen = t >= at1 - 0.45, beat1 = 1 + 0.05 * Math.sin(clamp((t - at1) / 0.3) * Math.PI);
      if (form === "ring") {
        const r = 340, y = 700, share = (f.n + +(f.dec || 0)) / 100 * outCubic(span(t, at1 - 0.45, at1 + 0.55)), q = Math.min(0.9999, share) * Math.PI * 2, size = fit(full, "heavy", 440, 250);
        return C(CX, y, r, "none", `stroke="${c.soft}" stroke-width="84"`) + (share > 0 ? `<path d="M${CX} ${y - r}A${r} ${r} 0 ${q > Math.PI ? 1 : 0} 1 ${n1(CX + Math.sin(q) * r)} ${n1(y - Math.cos(q) * r)}" fill="none" stroke="${c.line}" stroke-width="84"/>` : "")
          + (share > 0 ? G(`rotate(${n1(q * 180 / Math.PI)} ${CX} ${y})`, R(CX - 7, y - r - 62, 14, 124, c.fg, 7)) : "") + (seen ? G(at(CX, y, beat1), tx(s, 0, size * 0.35 - (label ? 24 : 0), size, c.fg, "heavy", "middle")) : "") + (label ? upWord(label, CX, y + 164, fit(label, "bold", 400, 62), c.fg, "bold", t, at1 + 0.2, "middle") : "");
      }
      if (form === "year") {
        const slide = (1 - outCubic(span(t, u.a - 0.3, at1 + 0.1))) * 900 + 4 * Math.sin(t * 1.3); let out = "";
        for (let i = -14; i <= 14; i++) out += L(`M${n1(CX + i * 92 + slide % 92)} 640v${i % 5 ? 54 : 96}`, i ? c.soft : c.soft, 12);
        return out + L("M-20 640H1100", c.line, LW) + disc(CX, 640, 44, c.line, pop(t, at1 - 0.05)) + disc(CX, 640, 18, c.bg, pop(t, at1)) + (seen ? slab(full, 60, 800 + (1 - k) * 60, 900, 270, c.fg, "heavy", `opacity="${k.toFixed(2)}"`) : "") + (label ? upWord(label, CX, 1200, fit(label, "bold", 840, 84), c.fg, "bold", t, at1 + 0.25, "middle") : "");
      }
      if (form === "units") {
        const cols = f.n <= 9 ? Math.min(f.n, 3) : f.n <= 12 ? 4 : f.n <= 30 ? 6 : 10, rows = Math.ceil(f.n / cols), cell = Math.min(800 / cols, 700 / rows), name = u.unit, size = fit(full, "heavy", 460, 400), low = Math.max(0, (1130 - 420 - rows * cell) / 2); let out = "";
        for (let i = 0; i < f.n; i++) { const on = at1 - 0.3 + 0.9 * i / f.n, g = pop(t, on, 0.22), x = 160 + (i % cols + 0.5) * cell, y = 660 + low + (Math.floor(i / cols) + 0.5) * cell, wave = 1 + 0.07 * Math.max(0, Math.sin(t * 3 - i * 0.55)), z = cell * 0.42;
          out += R(x - z, y - z, z * 2, z * 2, c.soft, z * 0.32) + (g > 0 ? G(at(x, y, g * wave), R(-z, -z, z * 2, z * 2, c.line, n1(z * 0.32)) + (name && cell > 60 ? icon(name, 0, 0, z * 1.25, c.on, 2) : "")) : ""); }
        const shown = Math.min(f.n, Math.max(0, Math.ceil(span(t, at1 - 0.3, at1 + 0.6) * f.n))), lx = 170 + ink(full, "heavy").w * size + 34;
        return out + (shown ? tx(f.pre + shown + f.post, 160, 570 + low, size, c.fg, "heavy") : "") + (label ? upWord(label, lx, 570 + low, fit(label, "bold", 925 - lx, 110), c.fg, "bold", t, at1 + 0.2) : "");
      }
      const size = fit(full, "heavy", 800, 420), name = u.unit || (u.icons[0] || {}).i;
      return (name ? disc(285, 388, 136, c.line, pop(t, u.a + 0.1)) + draws(name, 285, 388, 158, c.on, 1.9, t, u.a + 0.2) : "") + (seen ? G(at(150, 890, beat1), tx(s, 0, 0, size, c.fg, "heavy")) : "") + (label ? upWord(label, 150, 1120, fit(label, "bold", 740, 130), c.fg, "bold", t, at1 + 0.2) : "");
    },
  },
  /** Where the line ends: what to do now. */
  finish: {
    way: (u) => [[way([[CX, TOP], [CX, 420]]), u.a - 0.2, u.a + 0.2]],
    art(u, t, c) { let out = ""; for (let i = 0; i < 4; i++) { const q = ((t - u.a) * 0.4 + i / 4) % 1; if (t > u.a) out += C(CX, 800, 400 + q * 420, "none", `stroke="${c.line}" stroke-width="${n1(16 * (1 - q))}" opacity="${(1 - q).toFixed(2)}"`); }
      const n = u.all.length < 5 && u.icons[0], on = { ...c, fg: c.on }; return out + disc(CX, 800, 420 * (1 + 0.012 * Math.sin(t * 3)), c.line, pop(t, u.a - 0.05, 0.45)) + (n ? draws(n.i, CX, 590, 190, c.on, 2, t, Math.min(n.at, u.a + 0.4)) : "") + (t < u.a - 0.02 ? "" : set(u.all, CX, n ? 860 : 800, n ? 640 : 680, 150, n ? 3 : 4, t, { ...on, soft: tint(c.line, c.on, 0.2) }, { anchor: "middle", ghost: true })); },
  },
};
/** Thousands marks where the script put them, whatever the count is at. */
function group(raw, like) { const indian = /\d,\d\d,\d{3}$/.test(like); return raw.replace(indian ? /\B(?=(\d\d)*(\d{3})$)/g : /\B(?=(\d{3})+$)/g, ","); }
const viewOf = (k) => { const u = U[k]; return VIEW[k && k === U.length - 1 && ["word", "icon", "diagram"].includes(u.show) && !u.ask ? "finish" : u.show]; };
const LINES = U.map((u, k) => {
  const own = viewOf(k).way(u, k).map(([d, a, b]) => [d, a, Math.max(b, a + 0.1)]); if (k === U.length - 1) return { own, link: null };
  const ends = own[own.length - 1][0].match(/-?[\d.]+/g).map(Number), from = ends.slice(-2), first = viewOf(k + 1).way(U[k + 1], k + 1)[0][0].match(/-?[\d.]+/g).map(Number), dx = SPOT[k + 1][0] - SPOT[k][0], dy = SPOT[k + 1][1] - SPOT[k][1], sx = first[0] + dx, sy = first[1] + dy;
  if (u.ask && u.show === "word") from[1] = 985;
  const side = dx > 0 ? W - 38 : 38;  // down past the frame, or up the side and in from the top
  const pts = dy ? [from, [from[0], H - 60], [sx, H - 60], [sx, sy]] : [from, [from[0], GUT + 40], [side, GUT + 40], [side, 90], [sx, 90], [sx, sy]];
  return { own, link: way(pts.filter((p, i) => !i || Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) > 2)) };
});
const GO = 0.42, SET = 0.16;  // the camera leaves this long before the next station is spoken of, and is there just after
const arriveAt = (k) => k ? U[k].a : -9;

function station(k, t, now) {
  const u = U[k], c = field(k), v = viewOf(k), late = Math.min(t, u.b + 0.3); let line = "", tip = null;
  for (const [d, a, b] of LINES[k].own) { const q = smooth(span(t, a, b)); if (q > 0 && t >= a) { line += drawn(d, q, c.line); if (q < 1) tip = point(d, q); } }
  const link = LINES[k].link, q = link ? smooth(span(t, u.b - GO - 0.05, u.b + 0.02)) : 0;
  if (q > 0) { line += drawn(link, q, c.line); if (q < 1) tip = point(link, q); }
  let before = k ? "" : drawn(way([[Number(LINES[0].own[0][0].match(/-?[\d.]+/)[0]), -30], LINES[0].own[0][0].match(/-?[\d.]+/g).slice(0, 2).map(Number)]), 1, c.line);
  if (k) { const from = LINES[k - 1].link, p = smooth(span(t, u.a - GO - 0.05, u.a + 0.02)); if (p > 0) before = G(`translate(${SPOT[k - 1][0] - SPOT[k][0]} ${SPOT[k - 1][1] - SPOT[k][1]})`, drawn(from, p, c.line)); }
  const head = tip ? C(tip[0], tip[1], 30, c.line) + C(tip[0], tip[1], 13, c.bg) : "";
  return { line: before + line + head, art: v.art(u, late, c, k) };
}
/** What the camera sees: [centre x, centre y, zoom]. */
function view(t) {
  const k = unitAt(U, t, GO), u = U[k], p = k ? inOut(span(t, u.a - GO, u.a + SET)) : 1, [x, y] = SPOT[k], [ox, oy] = SPOT[Math.max(k - 1, 0)], push = (j) => 1 + 0.028 * smooth(span(t, U[j].a, Math.max(U[j].b, U[j].a + 2)));
  return { k, p, x: mix(ox, x, p) + W / 2 + 3 * drift(t * 0.5, 4), y: mix(oy, y, p) + H / 2 + 5 * drift(t * 0.5, 9), z: mix(push(Math.max(k - 1, 0)), push(k), p) * (1 - 0.2 * Math.sin(Math.PI * p)) };
}
function speech(t) {
  const g = D.captions ? D.caps.find((c) => t >= c.a - 1e-3 && t < c.b) : null; if (!g) return "";
  const words = g.i.map((i) => D.words[i][0]), own = window.__cap || {}, f = rowsFit(words, "heavy", 800, 62 * (own.k || 1), 2, 30), hi = words.some(deva), lead = f.size * (hi ? 1.4 : 1.2), w = Math.max(...f.ws) + 72, h = f.rows.length * lead + 34, y = own.y || 1514, k = g.a > 0 ? outBack(span(t, g.a, g.a + 0.16)) : 1;
  return G(at(CX, y, 0.92 + 0.08 * k), R(-w / 2, -h / 2, w, h, INK, 22, `stroke="#ffffff" stroke-opacity=".16" stroke-width="3"`) + f.rows.map((row, j) => row.map((i, n) => tx(words[i], -f.ws[j] / 2 + f.xs[j][n], -h / 2 + 17 + lead * (j + 0.5) + f.size * (hi ? 0.3 : 0.35), f.size, t >= D.words[g.i[i]][1] - 0.03 && (n + 1 >= 0) && !(g.i[i + 1] !== undefined && t >= D.words[g.i[i + 1]][1] - 0.03) ? Y : "#ffffff", "heavy")).join("")).join(""));
}
frame = (t) => {
  const v = view(t), tf = `translate(${W / 2} ${H / 2}) scale(${v.z.toFixed(4)}) translate(${n1(-v.x)} ${n1(-v.y)})`, shown = [v.k - 1, v.k, v.k + 1].filter((k) => k >= 0 && k < U.length && Math.abs(SPOT[k][0] + W / 2 - v.x) < W * 1.15 && Math.abs(SPOT[k][1] + H / 2 - v.y) < H * 1.15);
  const all = U.map((u, k) => k).filter((k) => Math.abs(k - v.k) < 6 && Math.abs(SPOT[k][0] + W / 2 - v.x) < W * 1.3 && Math.abs(SPOT[k][1] + H / 2 - v.y) < H * 1.3);
  let ground = "", front = "";
  for (const k of all) ground += R(SPOT[k][0] - 1, SPOT[k][1] - 1, W + 2, H + 2, field(k).bg);
  for (const k of shown) { const s = station(k, t, v); front += `<svg x="${SPOT[k][0]}" y="${SPOT[k][1]}" width="${W}" height="${H}">${s.line + s.art}</svg>`; }
  paint("w2back", svg(R(0, 0, W, H, tint(INK, "#ffffff", 0.06)) + G(tf, ground)));
  paint("w2front", svg(G(tf, front) + speech(t)));
  photo(t, (g, b) => { const k = U.findIndex((u) => D.beats[u.beat] === b), [sx, sy] = SPOT[k], cx = W / 2 + (sx + CX - v.x) * v.z, cy = H / 2 + (sy + 696 - v.y) * v.z; return { x: cx - 420, y: cy - 426, w: 840, h: 852, r: 34, s: v.z * (0.9 + 0.1 * Math.min(1, g)) }; });
};
