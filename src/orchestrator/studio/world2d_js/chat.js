// Chat Story: a conversation on Elio's own messaging screen. The first speaker holds the phone: their lines are typed
// on the keyboard and sent; everyone else's arrive after typing dots. Words fill in as they are read out.
const INK = "#0b2322", BG = "#0f4b4a", M = D.msgs, solo = D.names.length < 2;
const TINTS = [A, "#fff6e9", hexGap("#ffb3a1", A) > 60 ? "#ffb3a1" : "#b9d8ff"], X0 = 44, X1 = 980, TOP = 398, LOW = 1392, KEYS = 1606;
function hexGap(a, b) { const p = hex(a), q = hex(b); return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]); }
const side = (m) => m.sp === 0 ? 1 : 0, textOf = (m) => D.words.slice(m.w0, m.w1).map((w) => w[0]);
const own = (sp) => inkOn(TINTS[sp]) === "#ffffff" ? "#ffffff" : INK;

// ---- how each message is set, and how far down the thread it sits
let set = [];
function lay() {
  let y = 0;
  set = M.map((m, i) => {
    const words = textOf(m), chars = words.join(" ").length, loud = chars <= 12 && words.length <= 2, prev = M[i - 1], fresh = !prev || prev.sp !== m.sp;
    const f = rowsFit(words, loud ? "heavy" : "bold", loud ? 680 : 712, loud ? 128 : chars < 26 ? 80 : 68, loud ? 2 : 9, 34), hi = words.some(deva), lead = f.size * (hi ? 1.45 : 1.24);
    const pw = 620, ph = m.photo ? 560 : 0, w = Math.max(m.photo ? pw + 32 : 0, Math.max(...f.ws) + 84, 132), th = f.rows.length * lead + (loud ? 34 : 46), h = th + (m.photo ? ph + 20 : 0);
    const name = fresh && !side(m) && D.names[m.sp] && D.names.length > 2 ? 50 : 0;
    y += i ? (fresh ? 40 : 14) : 0; y += name; const top = y; y += h + (m.react ? 46 : 0);
    const x = side(m) ? X1 - w : X0 + (solo ? 0 : 104);
    return { m, words, f, lead, hi, w, h, th, x, y: top, end: y, fresh, name, loud, ph, face: loud ? "heavy" : "bold", tail: !M[i + 1] || M[i + 1].sp !== m.sp };
  });
}
lay(); relayout.push(lay);
/** When the next message starts to be written: while the one before is still being read, but never for long. */
const writing = M.map((m, i) => i ? Math.max(m.a - 1.15, mix(M[i - 1].a, m.a, 0.42)) : -1);

/** A bubble: round, with the corner next to its owner cut to a point. */
function bubble(x, y, w, h, fill, right, tail, extra = "") {
  const r = Math.min(46, h / 2), q = tail ? 40 : r;
  return right ? P(`M${n1(x + r)} ${n1(y)}H${n1(x + w - r)}Q${n1(x + w)} ${n1(y)} ${n1(x + w)} ${n1(y + r)}V${n1(y + h - q)}${tail ? `Q${n1(x + w + 2)} ${n1(y + h - 8)} ${n1(x + w + 26)} ${n1(y + h)}` : `Q${n1(x + w)} ${n1(y + h)} ${n1(x + w - q)} ${n1(y + h)}`}H${n1(x + r)}Q${n1(x)} ${n1(y + h)} ${n1(x)} ${n1(y + h - r)}V${n1(y + r)}Q${n1(x)} ${n1(y)} ${n1(x + r)} ${n1(y)}Z`, fill, extra)
    : P(`M${n1(x + r)} ${n1(y)}H${n1(x + w - r)}Q${n1(x + w)} ${n1(y)} ${n1(x + w)} ${n1(y + r)}V${n1(y + h - r)}Q${n1(x + w)} ${n1(y + h)} ${n1(x + w - r)} ${n1(y + h)}${tail ? `H${n1(x - 26)}Q${n1(x - 2)} ${n1(y + h - 8)} ${n1(x)} ${n1(y + h - q)}` : `H${n1(x + r)}Q${n1(x)} ${n1(y + h)} ${n1(x)} ${n1(y + h - r)}`}V${n1(y + r)}Q${n1(x)} ${n1(y)} ${n1(x + r)} ${n1(y)}Z`, fill, extra);
}
/** Someone in the chat: a shape of their own and the first letter of their name. */
function avatar(sp, x, y, r, live = 0) {
  const c = TINTS[sp], name = clean(D.names[sp] || ""), first = name ? (deva(name) ? ink(name, "heavy") && [...new Intl.Segmenter("hi", { granularity: "grapheme" }).segment(name)][0].segment : name[0].toUpperCase()) : "";
  const shape = sp === 0 ? C(0, 0, r, c) : sp === 1 ? R(-r * 0.92, -r * 0.92, r * 1.84, r * 1.84, c, n1(r * 0.5)) : P(`M0 ${-r * 1.08}L${r * 1.02} ${-r * 0.5}V${r * 0.5}L0 ${r * 1.08}L${-r * 1.02} ${r * 0.5}V${-r * 0.5}Z`, c, `stroke="${c}" stroke-width="${r * 0.2}" stroke-linejoin="round"`);
  return G(at(x, y, 1 + live * 0.05), shape + (first ? tx(first, 0, r * (deva(first) ? 0.34 : 0.38), r * 1.05, own(sp), "heavy", "middle") : C(0, -r * 0.2, r * 0.3, own(sp)) + P(`M${-r * 0.5} ${r * 0.6}Q0 ${-r * 0.1} ${r * 0.5} ${r * 0.6}Z`, own(sp))));
}
/** Little drawn answers. No words are put in anyone's mouth. */
function reaction(kind, x, y, k, t) {
  const face = (mouth, brow = "") => C(0, 0, 34, "#ffd45c") + C(-12, -6, 5, INK) + C(12, -6, 5, INK) + mouth + brow, wob = Math.sin(t * 6) * 6 * Math.exp(-Math.max(0, k - 1));
  const art = kind === "heart" ? P("M0 30C-46 -2 -30 -34 -8 -26Q-2 -24 0 -16Q2 -24 8 -26C30 -34 46 -2 0 30Z", "#ff5468") : kind === "sad" ? face(L("M-13 18Q0 6 13 18", INK, 5), P("M17 0Q26 14 17 18Q8 14 17 0Z", "#58b7f2")) : kind === "wow" ? face(O(0, 15, 8, 10, INK), L("M-18 -20Q-12 -26 -6 -21M18 -20Q12 -26 6 -21", INK, 4)) : face(P("M-17 5H17Q14 26 0 26Q-14 26 -17 5Z", INK), L("M-17 -8L-8 -5M17 -8L8 -5", INK, 5));
  return G(at(x, y, k, wob * 0.4), C(0, 0, 48, "#ffffff", `stroke="${BG}" stroke-width="8"`) + art);
}
/** Notes to self: the lines worth keeping stand out on paper of another colour. */
const tintOf = (i) => solo && (set[i].loud || /\d/.test(textOf(M[i]).join(" "))) ? 1 : M[i].sp;
const HOT = legible(A, "#1b5553", 2);
const readAt = (i) => D.words[i][1];

function message(i, t) {
  const s = set[i], m = s.m, c = TINTS[tintOf(i)], fg = own(tintOf(i)), right = side(m), age = t - m.a + 0.06; if (age < 0 && i) return "";
  const k = i ? outBack(age / 0.26, 1.35) : 1, ax = right ? s.x + s.w : s.x, ay = s.y + s.h;
  let words = "";
  const y0 = s.y + (m.photo ? s.ph + 20 : 0) + (s.th - s.f.rows.length * s.lead) / 2;
  s.f.rows.forEach((row, j) => row.forEach((n, q) => {
    const id = m.w0 + n, on = span(t, readAt(id) - 0.06, readAt(id) + 0.08), x = s.x + 42 + s.f.xs[j][q], y = y0 + s.lead * (j + 0.5) + s.f.size * (s.hi ? 0.3 : 0.36), w = ink(s.words[n], s.face).w * s.f.size;
    if (id === m.key && on > 0) words += R(x - 7, y + s.f.size * (s.hi ? 0.32 : 0.12), (w + 14) * outExpo(span(t, readAt(id), readAt(id) + 0.35)), s.f.size * 0.12, c === A ? fg : legible(A, c, 1.5, INK), 5);
    words += tx(s.words[n], x, y, s.f.size, fg, s.face, "start", `opacity="${mix(0.34, 1, on).toFixed(2)}"`);
  }));
  const said = t > m.said, tick = right && s.tail && i === lastMine(t) && said ? L(`M${X1 - 58} ${s.end + 24}l10 10l18 -20m-2 20l18 -20`, TINTS[1], 5, `opacity="${clamp((t - m.said) * 4).toFixed(2)}"`) : "";
  const body = (s.name ? tx(D.names[m.sp], s.x + 6, s.y - 16, 38, TINTS[m.sp], "bold") : "") + bubble(s.x, s.y, s.w, s.h, c, right, s.tail) + (m.photo ? G(at(s.x + s.w / 2, s.y + 16 + s.ph / 2), R(16 - s.w / 2, -s.ph / 2, s.w - 32, s.ph, tint(c, INK, 0.82), 32) + C(0, 0, 74, c) + P("M-20 -34L38 0L-20 34Z", INK)) : "") + words;
  return G(`translate(${n1(ax)} ${n1(ay)}) scale(${Math.max(0.01, k).toFixed(3)}) translate(${n1(-ax)} ${n1(-ay)})`, body) + (!right && s.tail && !solo ? avatar(m.sp, X0 + 38, s.y + s.h - 40, 40, t < m.said ? Math.sin(t * 7) : 0) : "")
    + (m.react && t > m.said - 0.1 ? reaction(m.react, right ? s.x + 6 : Math.min(930, s.x + s.w - 6), s.y + s.h - 6, outBack((t - m.said + 0.1) / 0.32, 2.4), t) : "") + tick;
}
const lastMine = (t) => { let k = -1; M.forEach((m, i) => { if (m.sp === 0 && t >= m.a) k = i; }); return k; };
const dotsH = 104;
/** How far the thread has moved up: the newest thing always sits above the message box. */
function thread(t) {
  let y = 0;
  M.forEach((m, i) => {
    const s = set[i], grow = i ? outCubic(span(t, m.a - 0.1, m.a + 0.2)) : 1, before = i ? set[i - 1].end : 0;
    if (!side(m) && i) { const w = outCubic(span(t, writing[i], writing[i] + 0.22)); y = mix(y, before + 38 + s.name + dotsH, w); }
    y = mix(y, s.end + (m.react ? 12 : 0), grow);
  });
  return y;
}
const latin = "qwertyuiopasdfghjklzxcvbnm", hindi = "कखगघचछजझटठडढणतथदधनपफबभमयरल";
const script = M.some((m) => textOf(m).some(deva)) ? hindi : latin, ROWS = [[0, 10], [10, 19], [19, 26]];
/** The keyboard: decoration below the safe area, its keys going down with what is being typed. */
function keyboard(t, typed) {
  const ch = typed && typed.last ? typed.last.toLowerCase() : "", hit = !ch ? -1 : /\s/.test(ch) ? 99 : script.slice(0, 26).indexOf([...ch][0]); let out = R(-10, KEYS, W + 20, 330, "#0a3534");
  ROWS.forEach(([a, b], j) => { const n = b - a, w = 1020 / 10, x0 = (W - n * w) / 2; for (let i = a; i < b; i++) { const on = i === hit, x = x0 + (i - a) * w + 6, y = KEYS + 22 + j * 76; out += R(x, y + (on ? 4 : 0), w - 12, 64, on ? HOT : "#1b5553", 14) + tx(script[i], x + w / 2 - 6, y + 45 + (on ? 4 : 0), 36, on ? inkOn(HOT) : "#cfe3e0", "text", "middle"); } });
  return out + R(270, KEYS + 250, 540, 60, hit === 99 ? HOT : "#1b5553", 14);
}
/** What is in the message box now: the next line of the one who holds the phone, being typed. */
function typing(t) {
  const i = M.findIndex((m, j) => j && m.sp === 0 && t >= writing[j] && t < m.a - 0.04); if (i < 0) return null;
  const parts = typeof Intl.Segmenter === "function" ? [...new Intl.Segmenter("hi", { granularity: "grapheme" }).segment(textOf(M[i]).join(" "))].map((q) => q.segment) : [...textOf(M[i]).join(" ")], k = span(t, writing[i] + 0.05, M[i].a - 0.16), n = Math.floor(parts.length * k);
  return { text: parts.slice(0, n).join(""), last: k < 1 && n ? parts[n - 1] : "", done: k >= 1 };
}
function composer(t) {
  const now = typing(t), y = 1424, w = 804, room = w - 96, z = 50, s = now ? now.text : "", over = Math.max(0, ink(s, "text").w * z - room), next = M.find((m, i) => m.sp === 0 && i && t >= m.a - 0.16 && t < m.a + 0.2), press = next ? 1 - 0.16 * Math.sin(Math.PI * span(t, next.a - 0.16, next.a + 0.16)) : 1, live = now && now.text;
  return R(-10, y - 24, W + 20, KEYS - y + 24, "#0c403f") + R(X0, y, w, 156, "#1b5553", 60)
    + `<svg x="${X0 + 46}" y="${y}" width="${room + 8}" height="156">${G(`translate(${n1(-over)} 0)`, tx(s, 0, 96, z, "#ffffff", "text") + (Math.floor(t * 2.2) % 2 && !live ? "" : R(ink(s, "text").w * z + 5, 46, 5, 64, HOT, 2)))}</svg>`
    + G(at(X0 + w + 88, y + 78, press), C(0, 0, 66, live || next ? HOT : "#1b5553") + P("M-22 -26L30 0L-22 26L-14 0Z", live || next ? inkOn(HOT) : "#7fa5a2", `stroke="${live || next ? inkOn(HOT) : "#7fa5a2"}" stroke-width="6" stroke-linejoin="round"`));
}
function header(t) {
  const others = solo ? [0] : D.names.map((_, i) => i).slice(1), now = unitAt(M, t), who = M[now].sp, busy = M.findIndex((m, i) => i && m.sp && t >= writing[i] && t < m.a), r = 56, y = 292;
  const names = solo ? (D.names[0] || (script === hindi ? "मेरे नोट्स" : "My notes")) : others.map((i) => D.names[i]).filter(Boolean).join(", "), x = X0 + 56 + (others.length - 1) * 84 + 92;
  let dots = ""; for (let i = 0; i < 3; i++) dots += C(x + 12 + i * 30, 336, 8 + (busy >= 0 ? 2.5 * Math.sin(t * 9 - i * 0.9) : 0), busy >= 0 ? HOT : "#4f8784");
  return R(-10, -10, W + 20, 386, "#0c403f") + others.map((i, n) => avatar(i, X0 + 58 + n * 84, y, r, who === i && t < M[now].said ? Math.sin(t * 7) : 0)).join("") + tx(names || "", x, names ? 300 : 300, Math.min(58, 58 * (930 - x) / Math.max(1, ink(names || " ", "heavy").w * 58)), "#ffffff", "heavy") + (solo ? "" : dots);
}
/** Wallpaper: the three people's shapes, large and faint, drifting slower than the thread. */
function paper(t, up) {
  let out = ""; const step = 430, off = (up * 0.35 + t * 9) % (step * 2);
  for (let j = -1; j < 7; j++) for (let i = 0; i < 3; i++) { const x = i * 440 + (j % 2 ? 60 : 280), y = j * step - off + 300, q = (i * 2 + j + 9) % 3; out += G(at(x, y, 1, (i + j) * 17 + t * 2), q === 0 ? C(0, 0, 92, "#135452") : q === 1 ? R(-84, -84, 168, 168, "#135452", 44) : P("M0 -98L92 -48V48L0 98L-92 48V-48Z", "#135452", `stroke="#135452" stroke-width="18" stroke-linejoin="round"`)); }
  return out;
}
frame = (t) => {
  const end = thread(t), up = Math.max(0, end - (LOW - TOP - 24)), base = TOP + Math.max(0, LOW - TOP - 24 - end) * 0.42 - up + 6 * drift(t * 0.4, 3), now = unitAt(M, t);
  let body = "";
  M.forEach((m, i) => {
    const s = set[i]; if (s.end + base < TOP - 240 || s.y - 80 + base > LOW + 300) return;
    if (t >= m.a - 0.06 || !i) body += message(i, t);
    else if (!side(m) && t >= writing[i]) {
      const k = outBack((t - writing[i]) / 0.25, 1.3), y = set[i - 1].end + 38 + s.name; let dots = ""; for (let j = 0; j < 3; j++) dots += C(s.x + 48 + j * 38, y + 52 - 9 * Math.max(0, Math.sin(t * 8 - j * 0.8)), 12, own(m.sp), `opacity="${(0.45 + 0.55 * Math.max(0, Math.sin(t * 8 - j * 0.8))).toFixed(2)}"`);
      body += G(`translate(${s.x} ${n1(y + dotsH)}) scale(${k.toFixed(3)}) translate(${-s.x} ${n1(-y - dotsH)})`, bubble(s.x, y, 172, dotsH, TINTS[m.sp], 0, true) + dots) + avatar(m.sp, X0 + 38, y + dotsH - 40, 40);
    }
  });
  paint("w2back", svg(R(0, 0, W, H, BG) + paper(t, up)));
  paint("w2front", svg(G(`translate(0 ${n1(base)})`, body) + header(t) + composer(t) + keyboard(t, typing(t))));
  D.beats.forEach((b, n) => {  // a picture stays in the thread after its line, so it is placed here rather than by photo()
    if (!b.image) return;
    const el = document.getElementById("w2p" + n), i = M.findIndex((m) => m.beat === n && m.photo), s = set[i]; if (!s) return;
    const film = el.firstElementChild.tagName === "VIDEO", on = t >= b.a - 1e-3 && (!film || t < b.b), k = i ? outBack((t - s.m.a + 0.06) / 0.26, 1.35) : 1; el.style.display = on ? "block" : "none"; if (!on) return;
    const pw = s.w - 32, x = s.x + 16, y = s.y + 16 + base, ox = (side(s.m) ? s.x + s.w : s.x) - x, oy = s.y + s.h + base - y;
    el.style.cssText = `display:block;z-index:2;width:${n1(pw)}px;height:${s.ph}px;border-radius:32px;transform-origin:${n1(ox)}px ${n1(oy)}px;transform:translate(${n1(x)}px,${n1(y)}px) scale(${Math.max(0.01, k).toFixed(3)});clip-path:inset(${n1(Math.max(0, TOP - 22 - y))}px 0 ${n1(Math.max(0, y + s.ph - LOW - 8))}px 0 round 32px)`;
  });
};
