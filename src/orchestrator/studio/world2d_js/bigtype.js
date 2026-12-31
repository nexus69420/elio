// Big Type: the spoken words are the picture. Every card is a phrase with its own way of moving.
const X0 = 60, X1 = 960, Y0 = 236, Y1 = 1588, BW = X1 - X0, BH = Y1 - Y0, INK = "#101012", PAPER = "#ffffff";
const SKINS = [[A, legible(INK, A, 4.5), lum(A) > 0.55 ? INK : PAPER], [INK, PAPER, legible(A, INK)], [PAPER, INK, legible(A, PAPER, 2.6)], [INK, legible(A, INK), PAPER], [A, inkOn(A), INK]];
const EASE = 0.1;  // a word starts this long before it is said and lands on it
const say = (s) => deva(s) ? s : s.toUpperCase();

// ---- which card moves how. Never the same move twice within three cards.
const HOW = (() => {
  const out = [], cycle = ["accordion", "stack", "tower", "push", "tilt"]; let turn = 0;
  D.cards.forEach((c, k) => {
    const n = c.w1 - c.w0, longest = Math.max(...D.words.slice(c.w0, c.w1).map((w) => clean(w[0]).length)), key = clean(D.words[c.w0 + c.key][0]);
    const fits = { accordion: n >= 2, stack: n >= 3, push: n >= 2 && n <= 4 && longest > 2, tilt: n >= 3 && longest < 15, tower: n >= 3 && key.length >= 4 && key.length < 13 && (c.key === 0 || c.key === n - 1) };
    let how = c.image ? "photo" : c.num >= 0 ? (n > 1 && c.num === 0 && out[k - 1] !== "sidenumber" ? "sidenumber" : "number") : n === 1 ? "single" : c.strike >= 0 ? "stack" : c.list ? "accordion" : "";
    for (let i = 0; !how && i < cycle.length; i++) { const x = cycle[(turn + i) % cycle.length]; if (fits[x] && x !== out[k - 1] && x !== out[k - 2]) { how = x; turn += i + 1; } }
    out.push(how || cycle.find((x) => fits[x] && x !== out[k - 1]) || "accordion");
  });
  return out;
})();
const skinOf = (k) => SKINS[k % SKINS.length];

/** The words of a card in rows: leading words alone, small words gathered. */
function rowsOf(c, most = 6, from = 0, to = c.w1 - c.w0, solo = false) {
  let rows = [];
  for (let i = from; i < to; i++) {
    const z = i === c.num ? 3 : c.size[i], word = clean(D.words[c.w0 + i][0]), last = rows[rows.length - 1], stop = i > from && /[,;:.!?।]$/.test(D.words[c.w0 + i - 1][0]);
    if (!solo && last && !stop && z < 2 && last.z < 2 && (last.s + word).length < 15) { last.i.push(i); last.s += " " + word; last.z = Math.max(last.z, z); } else rows.push({ i: [i], s: word, z });
  }
  while (rows.length > most) {  // join the two shortest neighbours
    let best = 0; for (let i = 1; i + 1 < rows.length; i++) if ((rows[i].s + rows[i + 1].s).length < (rows[best].s + rows[best + 1].s).length) best = i;
    const [a, b] = rows.splice(best, 2); rows.splice(best, 0, { i: [...a.i, ...b.i], s: a.s + " " + b.s, z: Math.max(a.z, b.z) });
  }
  return rows.map((r) => { const big = solo || r.z >= 2 || rows.length === 1 || (r.i.length === 1 && r.s.length > 8), face = big ? "hard" : "thin", s = big ? say(r.s) : r.s; return { ...r, big, face, s, at: D.words[c.w0 + r.i[0]][1], m: ink(s, face) }; });
}
/** Rows given a size and a place in a column: leading rows as wide as the column, small ones small. Ink never touches ink. */
function column(rows, x, y, w, h, { gap = 30, grow = 1.75, small = 132, tall = 620, low = true } = {}) {
  const least = 0.5;
  let z = rows.map((r) => r.big ? Math.min(w / r.m.iw, tall / r.m.h) : Math.min(w / r.m.iw, small));
  const free = h - gap * (rows.length - 1), sum = z.reduce((n, s, i) => n + s * rows[i].m.h, 0);
  if (sum > free) z = z.map((s) => s * free / sum);
  const flex = rows.reduce((n, r, i) => n + (r.big ? z[i] * r.m.h : 0), 0), spare = Math.max(0, free - rows.reduce((n, r, i) => n + z[i] * r.m.h, 0));
  const pull = flex ? Math.min(grow, 1 + spare / flex) : 1;
  const hs = rows.map((r, i) => Math.max(least, z[i] * r.m.h * (r.big ? (rows.some((q) => deva(q.s)) ? Math.min(pull, 1.3) : pull) : 1)));
  let at = y + (low ? h - hs.reduce((a, b) => a + b, 0) - gap * (rows.length - 1) : 0) * (low === "mid" ? 0.5 : 1);
  return rows.map((r, i) => { const box = { ...r, x, y: at, w: z[i] * r.m.iw, h: hs[i] }; at += hs[i] + gap; return box; });
}
/** One row, its words arriving one by one in their own time. */
function arrive(c, b, t, fill, { how = "rise", hit = "" } = {}) {
  const m = b.m, sx = b.w / m.iw, sy = b.h / m.h;
  return b.i.map((i, n) => {
    const w = D.words[c.w0 + i], k = land(t, w[1], EASE); if (!k) return "";
    const before = b.i.slice(0, n).map((j) => clean(D.words[c.w0 + j][0])).join(" ") + (n ? " " : ""), one = clean(w[0]), s = b.big ? say(one) : one, own = ink(s, b.face);
    const x = b.x + ((n ? ink(b.big ? say(before) : before, b.face).w : 0) + own.l - m.l) * sx, y = b.y + (m.up - own.up) * sy, bw = own.iw * sx, bh = own.h * sy, color = hit && i === c.key ? hit : fill;
    const word = slab(s, x, y, bw, bh, color, b.face);
    if (how === "slam" && b.big) { const z = 1 + (1 - k) * 0.7; return `<g transform="translate(${n1(x + bw / 2)} ${n1(y + bh / 2)}) scale(${z.toFixed(3)}) translate(${n1(-x - bw / 2)} ${n1(-y - bh / 2)})" opacity="${clamp(k * 2.4).toFixed(2)}">${word}</g>`; }
    if (k >= 1 && t > w[1] + 0.4) return word;
    const pad = 12, dy = (1 - k) * (bh + pad * 2);
    return `<svg x="${n1(x - pad)}" y="${n1(y - pad)}" width="${n1(bw + pad * 2)}" height="${n1(bh + pad * 2)}" viewBox="${n1(x - pad)} ${n1(y - pad)} ${n1(bw + pad * 2)} ${n1(bh + pad * 2)}">${G(`translate(0 ${n1(dy)})`, word)}</svg>`;
  }).join("");
}
/** Where each word of a row stands, as [time, left, top, right, bottom]. */
const spots = (c, b) => b.i.map((i, n) => { const say1 = (x) => b.big ? say(x) : x, sx = b.w / b.m.iw, x = b.x + (n ? ink(say1(b.i.slice(0, n).map((j) => clean(D.words[c.w0 + j][0])).join(" ") + " "), b.face).w * sx : 0); return [D.words[c.w0 + i][1], x, b.y, Math.min(b.x + b.w, x + ink(say1(clean(D.words[c.w0 + i][0])), b.face).iw * sx), b.y + b.h]; });
/** The camera holds what has been said so far as large as the page allows, and backs off as each word lands. */
function camera(all, t, body, { x = X0, y = Y0, w = BW, h = BH, most = 4.2, until = 1e9, side = 0 } = {}) {
  const list = [...all].sort((a, b) => a[0] - b[0]), box = [1e9, 1e9, -1e9, -1e9]; let cam = null;
  for (const [at, x0, y0, x1, y1] of list) {
    if (cam && t < at - EASE - 0.05) break;
    box[0] = Math.min(box[0], x0); box[1] = Math.min(box[1], y0); box[2] = Math.max(box[2], x1); box[3] = Math.max(box[3], y1);
    const z = Math.min(most, w / (box[2] - box[0]), h / (box[3] - box[1])), next = [z, x - box[0] * z + side * (w - (box[2] - box[0]) * z), y + h / 2 - (box[1] + box[3]) / 2 * z];
    const k = cam ? outExpo(span(t, at - EASE - 0.05, at + 0.12)) : 1; cam = cam ? cam.map((v, i) => mix(v, next[i], k)) : next;
  }
  const back = outExpo(span(t, until - 0.14, until + 0.2)); cam = [mix(cam[0], 1, back), mix(cam[1], 0, back), mix(cam[2], 0, back)];
  return `<g transform="translate(${n1(cam[1])} ${n1(cam[2])}) scale(${cam[0].toFixed(4)})">${body}</g>`;
}
const lastIn = (c) => D.words[c.w1 - 1][1];
/** A slow push that keeps a held card alive and never leaves the safe area. */
const breathe = (c, t, body, cx = X0, cy = Y1) => { const z = 0.962 + 0.038 * smooth(span(t, c.a, Math.max(c.b, c.a + 1.6))); return `<g transform="translate(${cx} ${cy}) scale(${z.toFixed(4)}) translate(${-cx} ${-cy})">${body}</g>`; };
const kept = {};
const once = (k, make) => kept[k] || (kept[k] = make());
relayout.push(() => Object.keys(kept).forEach((k) => delete kept[k]));

const CARDS = {
  /** A poster: everything flush left, the lead rows as wide as the page. A bar underlines the word that matters, or strikes it out. */
  stack(c, k, t, [bg, fg, hi]) {
    const boxes = once(k, () => column(rowsOf(c), X0, Y0, BW, BH, { low: k % 2 ? true : "mid", gap: 38 })), key = boxes.find((b) => b.i.includes(c.key)), at = D.words[c.w0 + c.key][1];
    const cross = c.strike >= 0, g = outExpo(span(t, at + (cross ? 0.28 : 0.12), at + (cross ? 0.5 : 0.4))), th = Math.max(16, Math.min(46, key.h * 0.11));
    const bar = !g ? "" : cross ? G(`translate(${key.x - 26} ${n1(key.y + key.h * 0.52)}) rotate(-2.5)`, R(0, -th / 2, (key.w + 40) * g, th, hi)) : R(key.x, key.y + key.h + 11, key.w * g, 16, hi);
    return breathe(c, t, camera(boxes.flatMap((b) => spots(c, b)), t, boxes.map((b) => arrive(c, b, t, fg, { how: "slam", hit: cross ? "" : hi })).join("") + bar));
  },
  /** Rows share one page. The word being said takes the room and squeezes the ones before it. */
  accordion(c, k, t) {
    const rows = once(k, () => rowsOf(c, 5)), end = lastIn(c), hold = smooth(span(t, end + 0.3, end + 0.7)), key = rows.findIndex((r) => r.i.includes(c.key));
    const grow = rows.map((r, i) => i ? clamp(1 - Math.pow(1 - span(t, r.at - EASE, r.at + 0.16), 3)) : 1);
    const share = rows.map((r, i) => grow[i] * ((r.big ? 1.25 : 0.5) + (r.big ? 2.3 : 0.7) * mix(1 - (grow[i + 1] || 0), i === key ? 1 : 0, hold) + 0.16 * Math.sin(t * 2.1 + i * 1.9) * (r.big ? 1 : 0)));
    const all = share.reduce((a, b) => a + b, 0); let y = Y0 - 30, out = ""; const room = BH + 60;
    const paint1 = [[INK, PAPER], [A, inkOn(A)], [PAPER, INK]];
    rows.forEach((r, i) => {
      const h = room * share[i] / all, [bg, fg] = paint1[(i + k) % 3], top = i ? y : -10, low = i === rows.length - 1 || !grow.slice(i + 1).some((g) => g > 0) ? H + 10 : y + h;
      if (grow[i] > 0) {
        out += R(-10, top, W + 20, low - top + 1, bg);
        const pad = Math.min(30, h * 0.14), hh = h - pad * 2, sx = BW / r.m.iw, most = r.big ? (deva(r.s) ? 1.5 : 2.7) : deva(r.s) ? 1.15 : 1.5, z = Math.min(sx, r.big ? 9999 : 460), th = Math.min(hh, z * r.m.h * most), slim = Math.min(1, th / (z * r.m.h * 0.88));
        if (hh > 14) out += arrive(c, { ...r, x: X0, y: y + pad + (hh - th) / 2, w: z * r.m.iw * slim, h: th }, t, fg);
      }
      y += h;
    });
    return out;
  },
  /** The lead word stands on its side, floor to ceiling; the rest of the phrase stacks beside it. */
  tower(c, k, t, [bg, fg, hi]) {
    const left = c.key === 0, n = c.w1 - c.w0, TW = 330;
    const p = once(k, () => { const s = say(clean(D.words[c.w0 + c.key][0])), m = ink(s, "hard"), long = Math.min(BH, m.iw * TW / m.h * 1.9);
      return { s, long, boxes: column(rowsOf(c, 6, left ? 1 : 0, left ? n : n - 1, n < 6), left ? X0 + TW + 56 : X0, Y0, BW - TW - 56, BH, { small: 118, tall: n < 4 ? 900 : 560, low: "mid", grow: 2.6 }) }; });
    const at = D.words[c.w0 + c.key][1], g = land(t, at, 0.14), x = left ? X0 : X1 - TW, slide = (1 - Math.min(g, 1)) * 1500, block = left ? R(-10, -10, x + TW + 38, H + 20, hi) : R(x - 28, -10, W, H + 20, hi), on = legible(bg, hi, 3);
    // said first, it owns the page until the next word needs room
    const second = left ? outExpo(span(t, D.words[c.w0 + 1][1] - 0.14, D.words[c.w0 + 1][1] + 0.18)) : 1, off = (1 - second) * (W + 20);
    const word = G(`translate(${n1(x + (1 - second) * (510 - TW / 2 - X0))} ${n1(left ? Y1 + slide : Y1 - slide)}) rotate(-90)`, slab(p.s, 0, 0, p.long, TW, on, "hard"));
    const wipe = left ? 1 : outExpo(span(t, at - 0.14, at + 0.1));
    return G(`translate(${n1(left ? off : (1 - wipe) * 460)} 0)`, (left ? R(-W - 30, -10, W + 30, H + 20, hi) : "") + block) + (g ? word : "") + breathe(c, t, camera(p.boxes.flatMap((b) => spots(c, b)), t, p.boxes.map((b) => arrive(c, b, t, fg, { how: "slam" })).join(""), left ? { x: X0 + TW + 56, w: BW - TW - 56 } : { until: at }), left ? X0 + TW + 56 : X0, 912);
  },
  /** One idea at a time, each shoving the last one off the page. */
  push(c, k, t) {
    const rows = once(k, () => rowsOf(c, 4)), paint1 = [[PAPER, INK], [INK, PAPER], [A, inkOn(A)]];
    let j = 0; while (j + 1 < rows.length && t >= rows[j + 1].at - 0.12) j++;
    const side = (i) => [[0, 1], [1, 0], [0, -1], [-1, 0]][(i + k) % 4];
    const panel = (i) => {
      const r = rows[i], [bg, fg] = paint1[(i + k) % 3], z = r.big ? Math.min(BW / r.m.iw, 900 / r.m.h) : Math.min(BW / r.m.iw, 520), tall = r.big ? Math.min(BH, z * r.m.h * (deva(r.s) ? 1.4 : 2.5)) : z * r.m.h * (deva(r.s) ? 1.1 : 1.35), age = Math.max(0, t - r.at), sq = 1 - 0.13 * Math.exp(-age * 9) + Math.min(0.06, age * 0.03);
      return R(-10, -10, W + 20, H + 20, bg) + arrive(c, { ...r, x: X0, y: (Y0 + Y1) / 2 - tall * sq * 0.47, w: z * r.m.iw, h: tall * sq * 0.94 }, t, fg);
    };
    const p = j ? outExpo(span(t, rows[j].at - 0.12, rows[j].at + 0.2)) : 1, [dx, dy] = side(j);
    return (p < 1 ? G(`translate(${n1(-dx * p * W)} ${n1(-dy * p * H)})`, panel(j - 1)) : "") + G(`translate(${n1(dx * (1 - p) * W)} ${n1(dy * (1 - p) * H)})`, panel(j));
  },
  /** Strips of tape across a tilted page, thrown in from alternating sides. */
  tilt(c, k, t, [bg, fg]) {
    const boxes = once(k, () => column(rowsOf(c, 6), 130, Y0 + 90, 760, BH - 180, { gap: 62, small: 126, tall: 330, grow: 1.5, low: "mid" })), turn = k % 2 ? 6.5 : -6.5, paint1 = [[fg, bg], [bg === A ? PAPER : A, bg === A ? INK : inkOn(A)]];
    return G(`rotate(${turn} 510 912)`, camera(boxes.flatMap((b) => spots(c, { ...b, x: 510 - b.w / 2 })), t, G(`translate(0 ${n1(mix(16, -16, span(t, c.a, c.b)))})`, boxes.map((b, i) => {
      const g = outExpo(span(t, b.at - 0.14, b.at + 0.2)); if (t < b.at - 0.14) return "";
      const from = i % 2 ? 1 : -1, [pc, tc] = b.big ? paint1[i % 2] : [null, fg], x = 510 - b.w / 2 + from * -7 * Math.max(0, t - b.at);
      return (pc ? R(from < 0 ? -1500 : W + 1500 - 4080 * g, b.y - 24, 4080 * g, b.h + 48, pc) : "") + arrive(c, { ...b, x }, t, tc);
    }).join("")), { x: 140, y: Y0 + 90, w: 740, h: BH - 180, most: 2.6, side: 0.5 }));
  },
  /** One word owns the page, with its own echo rolling behind it. */
  single(c, k, t, [bg, fg, hi]) {
    const s = say(clean(D.words[c.w0][0])), m = ink(s, "hard"), at = D.words[c.w0][1], z = Math.min(BW / m.iw, 1000 / m.h), h = Math.min(BH * 0.62, z * m.h * (deva(s) ? 1.35 : 1.9)), g = land(t, at, 0.12), rh = 210, rw = Math.max(260, m.iw * rh / m.h) + 90, y = (Y0 + Y1) / 2 - h / 2, w = z * m.iw;
    let out = "";
    for (let j = 0; j < 9; j++) { const off = ((t * 90 * (j % 2 ? 1 : -1) + j * 170) % rw + rw) % rw; for (let i = -1; i * rw < W + rw; i++) out += slab(s, i * rw - off + (j % 2 ? 0 : rw), j * (rh + 26) - 130, rw - 90, rh, "none", "hard", `stroke="${fg}" stroke-opacity=".34" stroke-width="1.4"`); }
    const zoom = mix(1.8, 1, Math.min(g, 1)) + (g > 1 ? g - 1 : 0);
    return out + (g ? R(-10, y - 60, W + 20, h + 120, bg) + G(`translate(510 ${n1(y + h / 2)}) scale(${n1(zoom * 100) / 100})`, slab(s, -w / 2, -h / 2, w, h, hi, "hard")) : "");
  },
  /** A figure as large as the page allows. Its digits roll and stop as it is said, and the colour cuts with them. */
  number(c, k, t, [bg, fg, hi]) {
    const n = c.w1 - c.w0;
    const p = once(k, () => {
      const s = say(clean(D.words[c.w0 + c.num][0])), m = ink(s, "hard"), up = c.num ? column(rowsOf(c, 2, 0, c.num).map((r) => ({ ...r })), X0, Y0, BW, 330, { small: 128, tall: 170, grow: 1, low: false }) : [], down = c.num < n - 1 ? rowsOf(c, 3, c.num + 1, n) : [];
      const h0 = up.length ? up[up.length - 1].y + up[up.length - 1].h - Y0 + 56 : 0, h2 = down.length ? Math.min(440, 170 * down.length) : 0, room = BH - h0 - (h2 ? h2 + 56 : 0), z = BW / m.iw, h = Math.min(room, z * m.h * (deva(s) ? 1.4 : 2.1)), w = Math.min(BW, m.iw * z);
      const y = Y0 + h0 + (room - h) * (h2 && h0 ? 0.5 : h0 ? 1 : 0);
      return { s, y, h, w, up, down: down.length ? column(down, X0, y + h + 56, BW, Math.min(Y1 - y - h - 56, 480), { small: 128, tall: 260, grow: 1.4, low: false }) : [] };
    });
    const at = D.words[c.w0 + c.num][1], cut = t >= at - 0.02, block = outExpo(span(t, at - 0.06, at + 0.16)), under = hi, on = legible(bg, hi, 3), sway = 1 + 0.02 * smooth(span(t, at, c.b));
    const top = p.y - 34, low = p.y + p.h + 34;
    return breathe(c, t, camera([...p.up, ...p.down].flatMap((b) => spots(c, b)).concat([[at, X0, p.y, X0 + p.w, p.y + p.h]]), t, (cut || block ? R(-3000, mix((top + low) / 2, top, block), 7000, (low - top) * block, under) : "")
      + p.up.map((b) => arrive(c, b, t, fg, { how: "slam" })).join("") + roll(p.s, X0, p.y + p.h * (1 - sway) / 2, p.w, p.h * sway, on, t, at) + p.down.map((b) => arrive(c, b, t, fg, { how: "slam" })).join("")));
  },
  /** The same figure on its side, top to bottom, with its words in the margin. */
  sidenumber(c, k, t, [bg, fg, hi]) {
    const n = c.w1 - c.w0, TW = 440;
    const p = once(k, () => { const s = say(clean(D.words[c.w0 + c.num][0])), m = ink(s, "hard"), rows = [...rowsOf(c, 3, 0, c.num, n < 6), ...rowsOf(c, 4, c.num + 1, n, n < 6)]; return { s, long: Math.min(BH, m.iw * TW / m.h * 2), boxes: column(rows, X0 + TW + 60, Y0, BW - TW - 60, BH, { small: 104, tall: 560, grow: 2.4, low: "mid" }) }; });
    const at = D.words[c.w0 + c.num][1], block = outExpo(span(t, at - 0.1, at + 0.14));
    const alone = c.num ? 1 : outExpo(span(t, D.words[c.w0 + 1][1] - 0.14, D.words[c.w0 + 1][1] + 0.18));
    return R(-10, H - (H + 20) * block, mix(W + 20, X0 + TW + 40, alone), H + 20, hi) + G(`translate(${n1(X0 + (1 - alone) * (510 - TW / 2 - X0))} ${Y1}) rotate(-90)`, roll(p.s, 0, 0, p.long, TW, legible(bg, hi, 3), t, at)) + breathe(c, t, camera(p.boxes.flatMap((b) => spots(c, b)), t, p.boxes.map((b) => arrive(c, b, t, fg, { how: "slam" })).join(""), c.num ? { until: at } : { x: X0 + TW + 60, w: BW - TW - 60 }), X0 + TW + 60, 912);
  },
  /** The creator's own picture above, the words on a block of colour below. */
  photo(c, k, t, [bg, fg, hi]) {
    const boxes = once(k, () => column(rowsOf(c, 4), X0, 1090, BW, Y1 - 1090, { gap: 26, small: 104, tall: 240, grow: 1.2 }));
    return R(-10, 1030, W + 20, 900, bg) + R(0, 1030, W * outExpo(span(t, c.a, c.a + 0.5)), 18, hi) + boxes.map((b) => arrive(c, b, t, fg, { how: "slam", hit: hi })).join("");
  },
};
/** Digits roll upward and stop at `at`; everything that is not a digit just stands there. */
function roll(s, x, y, w, h, fill, t, at) {
  const m = ink(s, "hard"), go = t < at ? 1 - outCubic(span(t, at - 0.34, at)) : 0;
  if (t < at - 0.34) return "";
  if (!go) return slab(s, x, y, w, h * 1, fill, "hard");
  const sx = w / m.iw / 100, sy = h / m.h / 100; let pen = -m.l * 100, body = "";
  [...s].forEach((ch, i) => { const q = ink(ch, "hard");
    if (/\d/.test(ch)) { const pos = (+ch) - go * (7 + i * 2), lo = Math.floor(pos), f = pos - lo; for (const j of [0, 1]) body += tx(String(((lo + j) % 10 + 10) % 10), pen + q.w * 50, (j - f) * m.h * 118, 100, fill, "hard", "middle"); } else body += tx(ch, pen, 0, 100, fill, "hard");
    pen += q.w * 100; });
  return `<svg x="${n1(x)}" y="${n1(y)}" width="${n1(w)}" height="${n1(h)}">${G(`translate(0 ${n1(m.up * 100 * sy)}) scale(${sx.toFixed(4)} ${sy.toFixed(4)})`, body)}</svg>`;
}

frame = (t) => {
  const T = 0.13, k = unitAt(D.cards, t, T * 0.6), c = D.cards[k], draw = (j, u) => { const s = skinOf(j); return (HOW[j] === "photo" ? "" : R(-10, -10, W + 20, H + 20, s[0])) + CARDS[HOW[j]](D.cards[j], j, u, s); };
  // cards cut on the beat; every third one shoves the last off instead
  const from = c.a - T * 0.6, p = k && k % 3 === 0 && HOW[k] !== "photo" && HOW[k - 1] !== "photo" ? outCubic(span(t, from, from + 0.24)) : 1, way = [[0, 1], [1, 0]][(k / 3 | 0) % 2];
  photo(t, () => ({ x: 0, y: 0, w: W, h: 1040, s: 1.02 + 0.06 * span(t, c.a, c.b) }));
  paint("w2front", svg(p < 1 ? G(`translate(${n1(-way[0] * p * W)} ${n1(-way[1] * p * H)})`, draw(k - 1, t)) + G(`translate(${n1(way[0] * (1 - p) * W)} ${n1(way[1] * (1 - p) * H)})`, draw(k, t)) : draw(k, t)));
};
