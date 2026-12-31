// Pocket Creature: a fuzzy know-it-all who lives in a jacket pocket.
const FUR = "#ff7d3f", FUR_L = "#ffb066", FUR_D = "#c94a1f", BLUE = "#33568f", LINE = "#1b2c52";
const step = (t, n) => Math.floor(t * n) / n;
/** A furry outline round an egg; the tufts shiver a few times a second. */
function fuzz(rx, ry, n, tuft, t, seed, flat = 0) {
  let d = "";
  for (let i = 0; i <= n; i++) {
    const at1 = (j, out) => { const a = j / n * Math.PI * 2 - Math.PI / 2, q = rnd((j % n) + seed * 40) * 0.6 + 0.7 + 0.14 * Math.sin(step(t, 8) * 19 + j * 2.1), r = 1 + out * q; const y = Math.sin(a), wide1 = y > 0 ? 1 + flat * y : 1; return [Math.cos(a) * rx * wide1 * r, y * ry * r]; };
    const [x, y] = at1(i, tuft), [mx, my] = at1(i + 0.45, -tuft * 0.2);
    d += (i ? "L" : "M") + n1(x) + " " + n1(y) + (i < n ? `Q${n1(mx)} ${n1(my)} ${n1(mx)} ${n1(my)}` : "Z");
  }
  return d;
}
const JACKET = (() => {
  let s = R(0, 0, W, H, "url(#denim)");
  for (let i = -20; i < 60; i++) s += L(`M${i * 38} -20L${i * 38 - 700} 1960`, i % 2 ? "#ffffff" : "#0f2148", 3, 'opacity=".06"');
  s += P("M-20 -20H420L300 420L-20 620Z", "#294a80") + P("M1100 -20H690L800 420L1100 620Z", "#294a80") + L("M396 -20L280 402L-20 588M714 -20L820 402L1100 588", "#ffc46b", 6, 'stroke-dasharray="22 14"');
  s += L("M420 -20L300 420L-20 620M690 -20L800 420L1100 620", LINE, 7, 'opacity=".55"') + P("M420 -20H690L556 210Z", "#f1e4cc") + L("M556 210V1960", LINE, 9, 'opacity=".5"') + L("M530 220V1960M584 220V1960", "#ffc46b", 5, 'stroke-dasharray="22 14" opacity=".8"');
  for (const y of [330, 880]) s += C(556, y + 6, 36, "#13244a", 'opacity=".5"') + C(556, y, 34, "#c98f45") + C(556, y, 24, "none", 'stroke="#7d5220" stroke-width="5"') + C(548, y - 9, 7, "#ffe2ae");
  // enamel pins
  s += G(at(140, 760, 1, -12), C(4, 7, 58, "#10204a", 'opacity=".45"') + C(0, 0, 56, "#ffd23e", 'stroke="#fff" stroke-width="6"') + C(-18, -10, 7, LINE) + C(18, -10, 7, LINE) + L("M-24 12Q0 36 24 12", LINE, 8));
  s += G(at(958, 790, 1, 10), P("M-26 -66H30L10 -14H42L-28 74L-6 4H-40Z", "#10204a", 'opacity=".45" transform="translate(5 8)"') + P("M-26 -66H30L10 -14H42L-28 74L-6 4H-40Z", "#46d6b5", 'stroke="#fff" stroke-width="6" stroke-linejoin="round"'));
  s += G(at(930, 500, 1, -8), C(5, 7, 50, "#10204a", 'opacity=".45"') + C(0, 0, 48, "#ff5d8f", 'stroke="#fff" stroke-width="6"') + P("M0 28C-44 -4 -22 -34 0 -14C22 -34 44 -4 0 28Z", "#fff"));
  return s;
})();
const pocketFront = (t, y) => {
  const lip = `M60 ${y + 30}Q540 ${y - 16} 1020 ${y + 30}`;
  return P(`${lip}V1960H60Z`, "#10204a", 'opacity=".45" transform="translate(12 -10)"') + P(`${lip}L1010 1960H70Z`, "url(#pocket)") + [...Array(28)].map((_, i) => L(`M${80 + i * 36} ${y + 40}L${i * 36 - 160} 1960`, "#ffffff", 3, 'opacity=".05"')).join("")
    + P(`${lip}L1020 ${y + 112}Q540 ${y + 66} 60 ${y + 112}Z`, "#4672b5") + L(`M72 ${y + 50}Q540 ${y + 4} 1008 ${y + 50}M72 ${y + 94}Q540 ${y + 48} 1008 ${y + 94}M88 ${y + 124}V1960M992 ${y + 124}V1960`, "#ffc46b", 7, 'stroke-dasharray="24 15"') + L(lip, "#7fa6df", 6, 'opacity=".7"')
    + [[104, y + 72], [976, y + 72]].map(([x, yy]) => C(x, yy, 19, "#c98f45") + C(x, yy, 9, "#7d5220") + C(x - 5, yy - 6, 4, "#ffe2ae")).join("")
    + G(at(1000, y + 260, 1, 0), R(-22, -46, 62, 92, A, 6) + L("M-10 -26H26M-10 0H26M-10 26H14", inkOn(A), 6));
};
function eye(x, y, r, o) {
  const { open, gx, gy, md, id } = o, h = r * Math.max(open, 0.05) * (0.86 + 0.14 * md[3]);
  if (open < 0.16) return C(x, y, r * 1.02, FUR_L) + L(`M${x - r * 0.8} ${y + 4}Q${x} ${y + r * 0.5} ${x + r * 0.8} ${y + 4}`, LINE, 12);
  const px = x + gx * r * 0.4, py = y + gy * r * 0.36, pr = r * (0.42 + 0.1 * clamp(md[3] - 0.9));
  return `<clipPath id="${id}"><ellipse cx="${n1(x)}" cy="${n1(y)}" rx="${r}" ry="${n1(h)}"/></clipPath>` + O(x, y, r + 9, h + 9, FUR_D) + O(x, y, r, h, "#fffdf4") + `<g clip-path="url(#${id})">` + O(x, y + r * 0.8, r, r * 0.5, "#dfe6ef") + C(px, py, pr, LINE) + C(px + pr * 0.36, py - pr * 0.4, pr * 0.32, "#fff") + C(px - pr * 0.36, py + pr * 0.38, pr * 0.15, "#fff")
    + O(x, y - h * 1.6 - md[0] * r * 0.1 + clamp(-md[1]) * r * 0.5 + clamp(-md[0]) * r * 0.9, r * 1.3, h, FUR) + (md[4] > 0.05 ? O(x, y + h * (1.82 - md[4] * 0.55), r * 1.3, h, FUR) : "") + "</g>";
}
function creature(o) {
  const { t, m, md, lean, lag, holdL, holdR } = o, [op, wd, ro, te, to] = m;
  let s = "";
  // sprout: a stalk with a leaf that arrives late
  const lx = -lag * 60, ly = -790 - o.up * 26;
  s += L(`M10 -640Q${10 + lx * 0.3} -720 ${lx} ${ly}`, "#2f7d4f", 17) + G(at(lx, ly, 1, lx * 0.5 - 14), P("M0 6C20 -70 96 -84 136 -52C112 4 56 28 0 6Z", "#57c27a") + P("M0 6C-14 -48 -70 -66 -104 -40C-86 4 -40 20 0 6Z", "#3fa566") + L("M4 2Q60 -26 116 -46M-4 2Q-44 -12 -86 -34", "#2f7d4f", 6));
  s += G("translate(0 -300)", P(fuzz(268, 352, 44, 0.075, t, 1, 0.12), FUR_D, 'transform="translate(0 10)"') + P(fuzz(262, 346, 44, 0.07, t, 1, 0.12), FUR) + P(fuzz(178, 210, 30, 0.08, t, 2), FUR_L, 'transform="translate(0 210)"'));
  for (let i = 0; i < 9; i++) { const x = -190 + i * 48, y = -520 + Math.abs(i - 4) * 46 + rnd(i) * 30; if (Math.abs(i - 4) > 1) s += L(`M${n1(x)} ${n1(y)}q6 16 -4 30`, FUR_D, 8, 'opacity=".6"'); }
  // brows
  const by = -600 - md[0] * 16;
  const face1 = `translate(${n1(lean * 20 + o.gx * 14)} ${n1(o.gy * 10)})`;
  let f = eye(-92, -448, 94, { ...o, id: "ea" }) + eye(100, -464, 112, { ...o, id: "eb" });
  f += L(`M-164 ${n1(by + 26 - md[1] * 18)}Q-104 ${n1(by - 14)} -44 ${n1(by + 20 - md[0] * 20)}`, "#7d2a10", 21) + L(`M50 ${n1(by - 4 - md[0] * 20)}Q116 ${n1(by - 40)} 184 ${n1(by + 10 - md[1] * 22)}`, "#7d2a10", 21);
  f += O(0, -352, 34, 24, "#a5371b") + O(-8, -360, 11, 7, "#ffb79a");
  const w = (128 * wd + 26) * (1 - ro * 0.12), h = op * 178, y = -286, up = md[2] * 34;
  if (op < 0.06) f += L(`M${n1(-w)} ${n1(y - up)}Q0 ${n1(y + up * 1.4 + 6)} ${n1(w)} ${n1(y - up)}`, "#7d2a10", 15) + (md[2] > 0 ? R(26, y + up * 0.5 - 2, 34, 34, "#fffaf0", 8, 'transform="rotate(-4 40 -280)"') : "");
  else { const d = `M${n1(-w)} ${n1(y - up)}C${n1(-w * 0.5)} ${n1(y - 10 + up * 0.3)} ${n1(w * 0.5)} ${n1(y - 10 + up * 0.3)} ${n1(w)} ${n1(y - up)}C${n1(w * 0.96)} ${n1(y + h * 1.25)} ${n1(-w * 0.96)} ${n1(y + h * 1.25)} ${n1(-w)} ${n1(y - up)}Z`;
    f += `<clipPath id="gob"><path d="${d}"/></clipPath>` + P(d, "#5b1226", `stroke="#7d2a10" stroke-width="13" stroke-linejoin="round"`) + `<g clip-path="url(#gob)">` + O(0, y + h * 1.02, w * 0.66, h * 0.42 + 8, "#ff6f86") + L(`M0 ${n1(y + h * 0.72)}V${n1(y + h * 1.2)}`, "#d94c66", 7) + R(-w * 0.42, y - 26, 48, 58 + op * 14, "#fffaf0", 12) + R(w * 0.14, y - 26, 54, 66 + op * 14, "#fffaf0", 12) + "</g>"; }
  s += G(face1, f);
  // arms
  for (const [side, target] of [[-1, holdL], [1, holdR]]) {
    const sx = side * 226, sy = -210, [x, y2] = target, mx = (sx + x) / 2 + side * 60, my = (sy + y2) / 2 + 50;
    s += L(`M${sx} ${sy}Q${n1(mx)} ${n1(my)} ${n1(x)} ${n1(y2)}`, FUR_D, 62) + L(`M${sx} ${sy}Q${n1(mx)} ${n1(my)} ${n1(x)} ${n1(y2)}`, FUR, 50);
    const a = Math.atan2(y2 - my, x - mx) * 180 / Math.PI;
    s += G(at(x, y2, 1, a), [-38, 0, 38].map((q) => L(`M6 ${q * 0.5}L${54 - Math.abs(q) * 0.3} ${q}`, FUR_D, 44)).join("") + C(4, 0, 42, FUR_D) + C(4, 0, 36, FUR) + [-38, 0, 38].map((q) => L(`M6 ${q * 0.5}L${54 - Math.abs(q) * 0.3} ${q}`, FUR, 33)).join(""));
  }
  return s;
}
const MODE = D.shots.map((s, k) => s.show === "list" || s.show === "stat" || s.show === "image" || s.show === "cta" ? "sign" : k === 0 ? "sign" : s.bad && k % 2 ? "peek" : s.show === "icon" ? (k % 3 ? "hold" : "sign") : k % 3 === 0 ? "sign" : "face");
const VIEW = { sign: [540, 1386, 1.02], hold: [470, 1386, 1.18], face: [540, 1390, 1.46], peek: [540, 1400, 1.5] };
const DEFS = lin("denim", [[0, "#406aa9"], [1, "#264578"]]) + lin("pocket", [[0, "#3e68a8"], [1, "#294a80"]]) + rad("vig", [[0.55, "#0c1838", 0], [1, "#0c1838", 0.6]]);
function sign(t, k) {
  const s = D.shots[k], b = D.beats[s.beat], list = s.show === "list", w = 800, h = list ? 440 : 400;
  let c = "";
  if (list) { const n = b.items.length, step1 = (h - 40) / n; c = b.items.map((it, i) => { const y = -h / 2 + 20 + step1 * (i + 0.5), hot = t >= it.at - 0.05, q = hot ? outBack((t - it.at + 0.05) / 0.22, 3) : 0; return (it.i ? icon(it.i, -w / 2 + 84, y, 66, hot ? FUR_D : "#c9bb9d", 2.4) : R(-w / 2 + 54, y - 28, 56, 56, "none", 12, `stroke="${hot ? FUR_D : "#c9bb9d"}" stroke-width="8"`) + (hot ? L(`M${-w / 2 + 66} ${y}l16 18l34 -44`, "#2f9d5c", 13) : "")) + G(at(-w / 2 + 146, y + 20, hot ? 0.85 + 0.15 * q : 1), T(it.t, 0, 0, 60, hot ? LINE : "#c9bb9d", { anchor: "start", max: w - 190 })); }).join(""); }
  else if (s.show === "stat") c = G(at(0, 70, k ? 0.8 + 0.2 * outBack(span(t, s.at - 0.08, s.at + 0.2), 4) : 1, -4), T(s.stat, 0, 0, 280, FUR_D, { max: w - 90, extra: `stroke="${LINE}" stroke-width="10" paint-order="stroke"` })) + [0, 1, 2, 3, 4, 5].map((i) => { const q = span(t, s.at, s.at + 0.6); return L(`M${Math.cos(i * 1.05) * 330} ${Math.sin(i * 1.05) * 150}l${Math.cos(i * 1.05) * 60 * q} ${Math.sin(i * 1.05) * 40 * q}`, A, 13, `opacity="${n1(1 - q)}"`); }).join("");
  else if (s.show === "icon" && s.icon) c = C(-w / 2 + 180, 0, 138, A) + icon(s.icon, -w / 2 + 180, 0, 188, inkOn(A), 2.2) + wrap(s.key, 145, 0, 110, LINE, w - 380, 2);
  else if (s.show !== "image") c = wrap(s.kind === "cta" ? brief(s.key, 16) + "!" : s.key, 0, 0, 170, FUR_D, w - 110, 2);
  const tape = [[-w / 2 + 30, -h / 2 + 4, -38], [w / 2 - 30, -h / 2 + 4, 38]].map(([x, y, r]) => G(at(x, y, 1, r), R(-70, -22, 140, 44, A, 3, 'opacity=".9"'))).join("");
  return R(-w / 2 + 14, -h / 2 + 20, w, h, "#0c1838", 14, 'opacity=".45"') + R(-w / 2, -h / 2, w, h, "#fff8e6", 14) + (s.show === "image" ? "" : [1, 2, 3, 4].map((i) => L(`M${-w / 2 + 16} ${-h / 2 + i * h / 5}H${w / 2 - 16}`, "#d7e4ef", 4)).join("") + c) + tape;
}
frame = (t) => {
  const k = shotAt(t), s = D.shots[k], mode = MODE[k], [vx, vy, vs] = VIEW[mode], age = t - s.a;
  // down into the pocket for a blink, then out like a cork
  const same = k && D.shots[k - 1].beat === s.beat && MODE[k - 1] === mode && mode === "sign", next = s.b - t, last = k === D.shots.length - 1;
  const rise = !k || same ? 1 : spring(age, 1.9, 6.5), dip = last || (D.shots[k + 1].beat === s.beat && MODE[k + 1] === "sign" && mode === "sign") ? 0 : 1 - span(next, 0, 0.09);
  const hop = punch(t), vel = !k || same ? 0 : (spring(age, 1.9, 6.5) - spring(age - 0.03, 1.9, 6.5)) * 2.2;
  const sy = 1 + clamp(vel, -0.12, 0.26) + Math.sin(t * 5.2) * 0.012 + hop * 0.09 - dip * 0.1, sx = 1 / Math.sqrt(sy);
  const down = (mode === "peek" ? 270 : 0) + (1 - rise) * 560 + dip * 170 - hop * 30;
  const mdn = mood(t), lean = drift(t * 1.3, 4) + (k % 2 ? 0.4 : -0.4), before = drift((t - 0.18) * 1.3, 4) + (k % 2 ? 0.4 : -0.4);
  const gx = mode === "hold" ? 0.8 : clamp((rnd(Math.floor(t * 1.4)) - 0.5) * 1.1, -1, 1), gy = mode === "sign" ? -0.75 * (1 - span(age, 0.5, 0.7)) + 0.05 : mode === "hold" ? -0.45 : 0.05;
  const flap = Math.sin(t * 9) * 22 * (mouth(t)[0] > 0.1 ? 1 : 0.3), signY = -920;
  const holdL = mode === "sign" ? [-330, signY + 150] : mode === "peek" ? [-250, -300] : [-330 - flap * 0.4, -330 + flap - hop * 150];
  const holdR = mode === "sign" ? [330, signY + 150] : mode === "peek" ? [250, -300] : mode === "hold" ? [290, -640 - hop * 30] : [330 + flap * 0.4, -350 - flap - hop * 150];
  const push = 1 + 0.05 * span(t, s.a, s.b), who = creature({ t, m: mouth(t), md: mdn, open: blink(t, 7), gx, gy, lean, lag: (lean - before) * 1.4 - (gx * 0.1), up: vel * 3, holdL, holdR });
  const board1 = G(at(0, signY - 70, 1 / 0.98, Math.sin(t * 3.1) * 1.6), sign(t, k));
  const sticker = mode === "hold" && s.icon ? G(at(330, -800, 1, 8 + Math.sin(t * 4) * 5), C(8, 12, 142, "#0c1838", 'opacity=".4"') + C(0, 0, 142, "#fff8e6") + C(0, 0, 122, A) + icon(s.icon, 0, 0, 152, inkOn(A), 2.2)) : "";
  const zoom = { sign: 1, hold: 1.06, face: 1.16, peek: 1.22 }[mode] * push;
  const body = (inner) => G(`translate(${vx} ${n1(vy + down * vs)}) rotate(${n1(lean * 2.4)}) scale(${(vs * push * sx).toFixed(3)} ${(vs * push * sy).toFixed(3)})`, inner);
  const back = G(`translate(540 960) scale(${zoom.toFixed(3)}) translate(-540 -960)`, JACKET) + R(0, 0, W, H, "url(#vig)") + O(540, vy + 24, 440, 46, "#0c1838");
  const back1 = back + body((mode === "sign" ? board1 : "") + (s.show === "image" ? "" : who + sticker));
  paint("w2back", svg(back1 + (s.show === "image" ? "" : pocketFront(t, vy)), DEFS));
  paint("w2front", s.show === "image" ? svg(body(who) + pocketFront(t, vy), lin("pocket", [[0, "#3e68a8"], [1, "#294a80"]])) : "");
  photo(t, () => ({ x: vx - 370, y: vy + down * vs + (signY - 70) * vs * push * sy - 176, w: 740, h: 352, r: 8, turn: Math.sin(t * 3.1) * 1.6 + lean * 2.4 }));
  caption(t, 1572, 100, (w, now) => [`margin:0 8px;color:${now ? A : "#fff8e6"};text-shadow:0 6px 0 #14244a,4px 4px 0 #14244a,-4px 4px 0 #14244a,-4px -4px 0 #14244a,4px -4px 0 #14244a,0 -4px 0 #14244a;transform:rotate(${now ? -3 : 0}deg) scale(${now ? 1.12 : 1})`, w]);
};
