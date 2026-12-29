// Studio Host: a night studio with depth, and a host who points at what she talks about.
const HAIR = "#3a1d2b", HAIR_L = "#6b3347", TOP = "#e8a21f";
const LOOK = {
  skin: "#f0b48d", shade: "#cf8462", blush: "#ea6a5e", line: "#2c1720", iris: "#4f7f5a", lip: "#c4485a", lipLine: "#9c3345", browColor: "#3a1d2b", brow: 5, nose: 0.8, lash: true, earring: "#ffcf4a",
  top: TOP, topDark: "#b8730f", cuff: "#ffd98a", long: true,
  hairBack: ({ yaw, lag, t }) => { const s = -lag * 26, w = Math.sin(t * 1.7) * 5; return P(`M-188 -60C-214 -262 214 -262 188 -60C${236 + s} 40 ${214 + s + w} 150 ${238 + s + w} 236C${176 + s} 262 ${120 + s} 250 ${100 + s} 220H${-100 + s}C${-120 + s} 250 ${-176 + s} 262 ${-238 + s + w} 236C${-214 + s + w} 150 ${-236 + s} 40 -188 -60Z`, HAIR)
    + L(`M${-196 + s} 40Q${-190 + s} 140 ${-208 + s + w} 214M${196 + s} 40Q${190 + s} 140 ${208 + s + w} 214M${-168 + s} 80Q${-160 + s} 160 ${-170 + s + w} 226M${168 + s} 80Q${160 + s} 160 ${170 + s + w} 226`, HAIR_L, 8, 'opacity=".8"'); },
  hairFront: ({ yaw, lag, t }) => { const x = yaw * 26, l = -lag * 14; return P(`M${-176 - yaw * 6} 34C${-206} -120 -150 -236 6 -232C150 -230 206 -130 ${178 - yaw * 6} 40C${172} -10 ${160 + x * 0.4} -50 ${132 + x} -88C${70 + x} -84 ${-10 + x} -112 ${-50 + x} -152C${-76 + x} -92 ${-150 + x * 0.6} -60 ${-176 - yaw * 6} 34Z`, HAIR)
    + L(`M${-40 + x} -176C${-80 + x} -110 -140 -90 -166 -20M${-20 + x} -186C${30 + x} -130 ${90 + x} -120 ${140 + x * 0.6} -84M${20 + x} -204C${80 + x} -180 140 -150 162 -80`, HAIR_L, 8, 'opacity=".85"')
    + P(`M${-196 + l} 20C${-206 + l} 90 ${-190 + l} 120 ${-182 + l} 170C${-160 + l} 120 ${-158 + l} 70 ${-166} 0Z`, HAIR) + P(`M${196 + l} 20C${206 + l} 90 ${190 + l} 120 ${182 + l} 170C${160 + l} 120 ${158 + l} 70 ${166} 0Z`, HAIR); },
  torso: () => P("M-262 760L-268 170C-268 86 -210 50 -120 30L0 70L120 30C210 50 268 86 268 170L262 760Z", "#1d6f73") + P("M-120 30L0 70L120 30C104 80 60 116 0 120C-60 116 -104 80 -120 30Z", "#155458")
    + P("M-130 26C-220 48 -272 90 -272 172L-268 780H-86C-104 520 -116 240 -96 34Z", TOP) + P("M130 26C220 48 272 90 272 172L268 780H86C104 520 116 240 96 34Z", TOP)
    + L("M-96 40C-114 240 -104 520 -88 780M96 40C114 240 104 520 88 780", "#b8730f", 9) + [250, 370, 490].map((y) => C(-122, y, 9, "#fff1d0")).join("") + R(140, 236, 96, 104, "#b8730f", 14, 'opacity=".35"'),
  collar: () => P("M-128 20L-96 -8C-78 60 -40 92 -26 104L-98 132C-124 100 -134 60 -128 20Z", "#f6b53a") + P("M128 20L96 -8C78 60 40 92 26 104L98 132C124 100 134 60 128 20Z", "#f6b53a") + L("M-60 58Q0 128 60 58", "#ffe3a3", 6) + C(0, 96, 13, "#ffe3a3"),
};

const FRAMES = D.shots.map((s, k) => s.show === "image" || s.show === "list" ? (s.first ? "wide" : k % 2 ? "wide" : "side") : s.show === "word" ? (k % 3 === 1 ? "side" : "close") : s.first && s.beat % 2 ? "wide" : k % 3 === 0 ? "close" : "side");
FRAMES[0] = D.shots[0].show === "image" || D.shots[0].show === "list" ? "wide" : "side";
const CAMS = { close: { x: 540, y: 1216, s: 1.5 }, side: { x: 392, y: 1262, s: 1.18 }, wide: { x: 540, y: 1330, s: 1.0 } };
const PICK = (k) => { const s = D.shots[k]; if (FRAMES[k] !== "close") return s.show === "stat" && k % 2 ? "count" : ["show", "reach"][k % 2];
  return { worried: "stop", curious: "shrug", wow: "wow", excited: "explain", happy: s.kind === "cta" ? "thumb" : "chest" }[s.mood] || ["explain", "think", "count", "chest"][k % 4]; };
const AIM = (k) => FRAMES[k] === "close" ? [[0.12, -0.16, 0.02][k % 3], 0, [3, -3, 1][k % 3], 0, 0.05] : FRAMES[k] === "side" ? [0.5, -0.35, 4, 0.75, -0.55] : [[0.18, -0.2][k % 2], -0.35, [3, -2][k % 2], [0.3, -0.2][k % 2], -0.6];

const WALL = (() => {
  let s = R(-200, 0, 1480, H, "url(#wall)");
  for (let i = 0; i < 9; i++) s += R(-160 + i * 160, 0, 3, 1500, "#ffffff", 0, 'opacity=".035"');
  // window with a city at night
  s += R(-60, 250, 420, 800, "#0b1f33", 22) + R(-40, 270, 380, 760, "url(#night)", 12) + C(250, 400, 54, "#ffeebf") + C(272, 388, 46, "#29476f");
  for (let i = 0; i < 14; i++) { const x = -40 + i * 28, h = 150 + rnd(i) * 300; s += R(x, 1030 - h, 26 + rnd(i + 9) * 14, h, i % 2 ? "#12304b" : "#0d263d"); for (let j = 0; j < 9; j++) if (rnd(i * 13 + j) > 0.45) s += R(x + 6 + (j % 2) * 12, 1046 - h + Math.floor(j / 2) * 34, 7, 11, rnd(i + j) > 0.3 ? "#ffd27a" : "#8fd6ff", 1); }
  s += R(142, 270, 14, 760, "#0b1f33") + R(-40, 640, 380, 14, "#0b1f33") + R(-80, 1040, 470, 34, "#1d4763", 8);
  s += P("M-80 230H420V262H-80Z", "#7a3b2e") + P("M-80 250C-20 520 -60 860 -80 1120H-200V250Z", "#c65b3f") + P("M330 250C376 520 330 820 420 1080C450 800 430 500 440 250Z", "#c65b3f") + L("M364 262C396 520 366 800 414 1040M-50 262C-10 520 -40 800 -64 1080", "#9d4330", 9);
  // shelves
  for (const [y, n] of [[470, 0], [800, 1], [1120, 2]]) {
    s += R(660, y, 520, 24, "#7b4a2f", 4) + R(660, y + 24, 520, 12, "#4e2c1c", 0, 'opacity=".7"');
    let x = 690; for (let i = 0; x < 1080; i++) { const q = rnd(n * 31 + i), w = 26 + q * 30, h = 110 + rnd(n * 7 + i * 3) * 110; if (i % 6 === 4) { s += n === 1 ? P(`M${x} ${y}h90l-14 -70h-62Z`, "#e9e2d0") + ["-40 -150", "0 -190", "44 -150", "-20 -120", "26 -130"].map((d) => P(`M${x + 45} ${y - 66}q${d.split(" ")[0] / 2 - 20} ${d.split(" ")[1] / 2} ${d}q${-d.split(" ")[0] / 2 + 26} ${-d.split(" ")[1] / 2} ${-d.split(" ")[0]} ${-d.split(" ")[1]}Z`, "#3f8f62")).join("") : C(x + 46, y - 52, 50, "#e7c04b") + C(x + 46, y - 52, 30, "#17324a"); x += 110; } else { s += R(x, y - h, w, h, ["#d9573f", "#e9b949", "#3f8f8a", "#efe5cf", "#815a9a", "#4b78b8"][Math.floor(q * 6)], 3) + R(x + 5, y - h + 18, w - 10, 7, "#fff", 0, 'opacity=".4"'); x += w + 3; } }
  }
  return s;
})();
const DEFS = lin("wall", [[0, "#1c4460"], [0.65, "#17324a"], [1, "#0e2032"]]) + lin("night", [[0, "#1a2f57"], [0.7, "#55457a"], [1, "#d77a6a"]]) + lin("desk", [[0, "#8a5334"], [0.25, "#6a3b24"], [1, "#381c12"]]) + rad("lamp", [[0, "#ffc06a", 0.6], [1, "#ffc06a", 0]]) + rad("vig", [[0.55, "#050b14", 0], [1, "#050b14", 0.62]]) + lin("board", [[0, "#fffaf0"], [1, "#f3e6cf"]]);

function desk(t) {
  return P("M-60 1690Q540 1640 1140 1690V1960H-60Z", "url(#desk)") + L("M-60 1692Q540 1642 1140 1692", "#c98a5a", 8)
    + G(at(848, 1716, 1, 0), O(12, 74, 88, 16, "#1c0d08", 'opacity=".5"') + P("M-62 -66H62L52 76H-52Z", A) + O(0, -66, 62, 15, dark(A, 0.35)) + L("M58 -34C112 -40 108 40 52 36", A, 16) + [0, 1, 2].map((i) => { const u = (t * 0.45 + i / 3) % 1; return L(`M${-22 + i * 22} ${-90 - u * 90}q${14 * Math.sin(t * 2 + i)} -20 0 -40`, "#ffffff", 7, `opacity="${(0.4 * Math.sin(u * Math.PI)).toFixed(2)}"`); }).join(""))
    + G(at(170, 1760, 1, -6), R(-120, -34, 240, 40, "#e9b949", 6) + R(-108, -66, 220, 34, "#d9573f", 6) + R(-104, -28, 200, 8, "#fff", 0, 'opacity=".4"'))
    + L("M560 1960C560 1800 660 1790 640 1700", "#20242c", 22) + G(at(632, 1668, 1, -18), R(-46, -84, 92, 132, "#2b313c", 44) + R(-46, -26, 92, 14, A) + [0, 1, 2].map((i) => L(`M-30 ${-62 + i * 14}H30`, "#59616f", 5)).join(""));
}

/** What she is talking about, on a board that swings in where she points. */
function board(t, k) {
  const s = D.shots[k], b = D.beats[s.beat], big = FRAMES[k] === "wide";
  const start = big && !s.first && FRAMES[k - 1] === "wide" ? -9 : s.a, on = k ? spring(t - start - 0.04, 1.7, 7) : 1, w = big ? 800 : 560, h = big ? 500 : 400, x = big ? 540 : 704, y = big ? 440 : 398;
  let c = "";
  const inside = clamp((t - s.a) / 0.3) || (k ? 0 : 1);
  if (s.show === "list") {
    const rows = b.items.length, step = Math.min(116, (h - 60) / rows);
    c = b.items.map((it, i) => { const yy = -(rows - 1) * step / 2 + i * step, hot = t >= it.at - 0.05, q = hot ? outBack((t - it.at + 0.05) / 0.3) : 1, n = b.items.findIndex((v, j) => t >= v.at && (j === rows - 1 || t < b.items[j + 1].at)) === i;
      return G(at(0, yy, hot ? 0.9 + 0.1 * q : 1), R(-w / 2 + 34, -step / 2 + 7, w - 68, step - 14, n ? A : hot ? "#17324a" : "#e2d5bb", 22) + (it.i ? icon(it.i, -w / 2 + 88, 0, 58, n ? inkOn(A) : hot ? "#fff" : "#a99b80", 2.2) : T(String(i + 1), -w / 2 + 88, 18, 50, n ? inkOn(A) : hot ? "#fff" : "#a99b80")) + T(it.t, -w / 2 + 138, 17, 50, n ? inkOn(A) : hot ? "#ffffff" : "#a99b80", { anchor: "start", max: w - 215 })); }).join("");
  } else if (s.show === "stat") {
    const num = parseFloat(s.stat.replace(/,/g, "").replace(/^[^\d]*/, "")), q = k ? outCubic(span(t, s.a, Math.max(s.at + 0.15, s.a + 0.5))) : 1, shown = isNaN(num) ? s.stat : s.stat.replace(/[\d,.]*\d/, (num * q).toFixed(/\.\d/.test(s.stat) ? 1 : 0).replace(/\B(?=(\d{3})+$)/g, num > 9999 || s.stat.includes(",") ? "," : ""));
    const bars = 7; for (let i = 0; i < bars; i++) { const bh = (40 + i * i * 6.5) * outBack(span(t, s.a + i * 0.05, s.a + 0.4 + i * 0.05)); c += R(-w / 2 + 40 + i * ((w - 80) / bars), h / 2 - 34 - bh, (w - 80) / bars - 12, bh, i === bars - 1 ? A : "#dccdb0", 8); }
    c += T(shown, 0, big ? 22 : 16, big ? 250 : 200, "#17324a", { max: w - 80, weight: 900 });
  } else if (s.show === "cta") {
    c = R(-w / 2 + 40, -72, w - 80, 128, "#fff", 64, `stroke="#17324a" stroke-width="7"`) + C(-w / 2 + 104, -8, 42, A) + T(brief(s.key, 16), 20, 14, 66, "#17324a", { max: w - 230 }) + G(at(w / 2 - 80, 120 - 40 * outBack(span(t, s.at, s.at + 0.3)), 0.9, -18), hand("point", LOOK.skin, LOOK.shade).replace(/^/, ""));
  } else if (s.icon && s.show === "icon") {
    const z = big ? 250 : 210, q = k ? outCubic(span(t, s.a + 0.1, s.a + 0.6)) : 1;
    c = C(0, -44, z * 0.66 * (k ? outBack(span(t, s.a, s.a + 0.35)) : 1), A) + icon(s.icon, 0, -44, z * 0.86, inkOn(A), 2, q) + T(s.key, 0, h / 2 - 38, big ? 74 : 64, "#17324a", { max: w - 70 });
  } else c = wrap(s.key, 0, 0, big ? 150 : 120, "#17324a", w - 80, 2);
  const tilt = (1 - on) * 14 + Math.sin(t * 1.3) * 0.7;
  return G(at(x, y - 1000 * (1 - clamp(on, 0, 1.2)) * 0.6, 1, tilt), L(`M${-w * 0.32} ${-h / 2}V-900M${w * 0.32} ${-h / 2}V-900`, "#0a1826", 8) + R(-w / 2 + 16, -h / 2 + 22, w, h, "#050d16", 34, 'opacity=".4"') + R(-w / 2, -h / 2, w, h, "url(#board)", 34) + R(-w / 2 + 10, -h / 2 + 10, w - 20, h - 20, "none", 26, `stroke="${A}" stroke-width="5" opacity=".6"`) + C(-w * 0.32, -h / 2 + 4, 13, "#0a1826") + C(w * 0.32, -h / 2 + 4, 13, "#0a1826") + (s.show === "image" ? "" : c));
}

frame = (t) => {
  const k = shotAt(t), s = D.shots[k], f = FRAMES[k], cam = CAMS[f], push = 1 + 0.045 * span(t, s.a, s.b) + (k ? 0.05 * (1 - outCubic((t - s.a) / 0.25)) : 0);
  const p = headMove(t, AIM), late = headMove(Math.max(t - 0.12, 0), AIM);
  const o = { t, ...p, lag: late.yaw + (late.yaw - p.yaw) * 2, m: mouth(t), md: mood(t), open: blink(t, 2), gesture: gesture(t, PICK, f === "close" ? 0.76 : 1) };
  const zoom = f === "close" ? 1.34 : f === "side" ? 1.12 : 1, bx = f === "side" ? -40 : f === "close" ? [60, -60][k % 2] : 0;
  const back = G(`translate(${540 + bx} 900) scale(${(zoom * (1 + (push - 1) * 0.4)).toFixed(3)}) translate(-540 -900)`, WALL + C(1010, 330, 330, "url(#lamp)"));
  const who = G(at(cam.x, cam.y + 40, cam.s * push), human(o, LOOK));
  const stage = back + R(0, 0, W, H, "url(#vig)") + (f === "close" ? "" : board(t, k)) + O(cam.x, 1700, 420, 60, "#050b14", 'opacity=".35"') + who;
  const sticker = f === "close" && s.icon ? (() => { const q = spring(t - s.at + 0.1, 2.2, 8); return q > 0 || !k ? G(at(866, 372, k ? q : 1, 10 + Math.sin(t * 2) * 3), C(6, 10, 118, "#050b14", 'opacity=".4"') + C(0, 0, 118, "#fffaf0") + C(0, 0, 100, A) + icon(s.icon, 0, 0, 122, inkOn(A), 2.1)) : ""; })() : "";
  paint("w2back", svg(stage + (s.show === "image" ? "" : sticker + desk(t)), DEFS));
  paint("w2front", s.show === "image" ? svg(who + desk(t)) : "");
  photo(t, (q) => f === "wide" ? { x: 166, y: 216, w: 748, h: 448, r: 22, s: q } : f === "close" ? { x: 640, y: 170, w: 380, h: 380, r: 40, s: q, turn: 5 } : { x: 446, y: 220, w: 516, h: 356, r: 22, s: q });
  caption(t, f === "close" ? 1500 : 1490, 92, (w, now, past) => [now ? `color:${inkOn(A)};background:${A};border-radius:20px;padding:2px 20px;margin:4px -8px;transform:rotate(-2deg)` : "color:#fff;text-shadow:0 5px 0 #0a1826,0 0 24px #0a1826,3px 3px 0 #0a1826,-3px 3px 0 #0a1826,-3px -3px 0 #0a1826,3px -3px 0 #0a1826", w]);
};
