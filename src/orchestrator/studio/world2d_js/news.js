// Breaking Desk: a very serious anchor, a very silly tie.
const GREY = "#b9bcc6", GREY_D = "#83879a", SUIT = "#27315c", NAVY = "#101b46";
const LOOK = {
  skin: "#d99a6c", shade: "#b06f47", blush: "#d4593f", line: "#2a2030", iris: "#5b7fb8", lip: "#a8503f", lipLine: "#7d3429", browColor: "#7b7f90", brow: 11, nose: 1.5, lash: false,
  top: SUIT, topDark: "#18204a", cuff: "#ffffff", long: true,
  hairBack: () => P("M-178 40C-206 -190 206 -190 178 40C184 70 170 90 158 96H-158C-170 90 -184 70 -178 40Z", GREY_D),
  hairFront: ({ yaw, t }) => { const x = yaw * 24, [open] = mouth(t), y = open * 6, mx = yaw * 104; return P(`M${-174 - yaw * 8} 14C-206 -130 ${-150 + x} -236 ${-30 + x} -250C${60 + x} -276 ${180 + x} -230 ${168 + x * 0.4} -120C${190} -70 184 -20 ${172 - yaw * 8} 14C168 -40 ${156} -80 ${120 + x} -110C${50 + x} -96 ${-60 + x} -104 ${-108 + x} -134C${-130 + x} -90 -160 -50 ${-174 - yaw * 8} 14Z`, GREY)
    + L(`M${-120 + x} -160C${-70 + x} -220 ${50 + x} -240 ${130 + x} -190M${-90 + x} -140C${-30 + x} -180 ${70 + x} -190 ${140 + x} -140`, "#e4e6ec", 9)
    // the moustache rides the upper lip
    + P(`M${mx} ${84 + y * 0.3}C${mx + 34} ${64} ${mx + 88} ${78 - y} ${mx + 112} ${110 - y * 1.6}C${mx + 84} ${108 - y} ${mx + 40} ${122 - y * 0.2} ${mx} ${108 + y * 0.2}C${mx - 40} ${122 - y * 0.2} ${mx - 84} ${108 - y} ${mx - 112} ${110 - y * 1.6}C${mx - 88} ${78 - y} ${mx - 34} ${64} ${mx} ${84 + y * 0.3}Z`, GREY, `stroke="${GREY_D}" stroke-width="5"`); },
  torso: ({ t }) => { const sway = Math.sin(t * 2.1) * 2 + punch(t) * 5; return P("M-280 760L-286 176C-286 92 -224 54 -120 28L0 70L120 28C224 54 286 92 286 176L280 760Z", SUIT) + P("M-96 14L0 60L96 14L64 400L0 520L-64 400Z", "#ffffff")
    + G(`rotate(${n1(sway)} 0 60)`, P("M-34 66L34 66L24 116L-24 116Z", dark(A, 0.15)) + P("M-24 114H24L54 420L0 490L-54 420Z", A) + [170, 250, 330, 410].map((y, i) => G(at(i % 2 ? 14 : -10, y, 1, i * 40), O(0, 0, 17, 10, "#ffd84d") + P("M12 0L28 -11V11Z", "#ffd84d") + C(-8, -2, 3, "#222"))).join(""))
    + P("M-100 14C-150 44 -180 60 -196 74L-150 190L-196 214L-30 560L-60 300Z", "#33407a", `stroke="#18204a" stroke-width="7"`) + P("M100 14C150 44 180 60 196 74L150 190L196 214L30 560L60 300Z", "#33407a", `stroke="#18204a" stroke-width="7"`) + P("M-216 262l70 -12l10 44h-86Z", "#fff"); },
  collar: () => P("M-104 -6L-64 -30L-8 66L-66 108Z", "#fff", `stroke="#d5d8e4" stroke-width="5"`) + P("M104 -6L64 -30L8 66L66 108Z", "#fff", `stroke="#d5d8e4" stroke-width="5"`),
};
const N = D.shots.length;
const FRAMES = D.shots.map((s, k) => s.show === "list" || s.show === "image" ? "panel" : k === 0 ? "panel" : s.show === "word" ? "close" : k % 4 === 3 ? "close" : k % 5 === 2 ? "wide" : "panel");
const CAMS = { close: { x: 540, y: 1200, s: 1.42 }, panel: { x: 330, y: 1190, s: 1.14 }, wide: { x: 540, y: 1230, s: 1.02 } };
const PICK = (k) => { const s = D.shots[k]; return FRAMES[k] === "panel" ? ["show", "rest", "reach"][k % 3] : s.mood === "worried" ? "stop" : s.mood === "curious" ? "think" : s.kind === "cta" ? "show" : ["explain", "count", "shrug"][k % 3]; };
const AIM = (k) => FRAMES[k] === "panel" ? (PICK(k) === "rest" ? [0.05, 0.1, -2, 0, 0.1] : [0.42, -0.15, 3, 0.6, -0.35]) : [[-0.25, 0.22][k % 2], k % 3 ? 0 : 0.3, [-3, 3][k % 2], [0.12, -0.12][k % 2], 0.05];
const DEFS = lin("sky", [[0, "#16296b"], [0.6, "#2a49a8"], [1, "#101b46"]]) + lin("desk", [[0, "#f5f7ff"], [0.12, "#c9d2f2"], [0.13, "#3950ad"], [1, "#101b46"]]) + lin("red", [[0, light(A, 0.12)], [1, dark(A, 0.22)]]) + rad("beam", [[0, "#8fb4ff", 0.75], [1, "#8fb4ff", 0]]) + lin("panel", [[0, "#ffffff"], [1, "#d8e2ff"]]) + rad("vig", [[0.6, "#040920", 0], [1, "#040920", 0.55]]);
// a made-up world of dots, wide enough to scroll
const DOTS = (() => { let s = ""; for (let x = 0; x < 34; x++) for (let y = 0; y < 17; y++) { const v = Math.sin(x * 0.55 + 1.2) * Math.cos(y * 0.5 - 0.6) + 0.55 * Math.sin(x * 0.21 + y * 0.6); if (v > 0.12) s += C(x * 44, y * 44, 13, "#6f93ff", `opacity="${(0.3 + 0.35 * rnd(x * 9 + y)).toFixed(2)}"`); } return s; })();

function wall(t) {
  let s = R(-300, 0, 1700, H, "url(#sky)");
  s += G(at(-120 - t * 9, 180), DOTS) + O(540, 760, 620, 500, "url(#beam)", 'opacity=".5"');
  for (let i = 0; i < 4; i++) s += P(`M${-300 + i * 460} 0L${-140 + i * 460} 0L${-420 + i * 460} 1700L${-620 + i * 460} 1700Z`, "#9db8ff", 'opacity=".07"');
  s += R(-300, 0, 1700, 96, NAVY) + R(-300, 96, 1700, 12, A);
  for (let i = 0; i < 7; i++) s += G(at(-60 + i * 200, 58, 1, 0), P("M-50 0H50L36 70H-36Z", "#2b3563") + O(0, 70, 38, 13, "#fff6c9") + P("M-38 74L-130 700H130L38 74Z", "#fff6c9", 'opacity=".045"'));
  return s;
}
function panel(t, k) {
  const s = D.shots[k], b = D.beats[s.beat], q = k ? spring(t - s.a, 1.8, 8) : 1, w = 570, h = 580, W2 = w / 2;
  const same = k && D.shots[k - 1].beat === s.beat && FRAMES[k - 1] === "panel", turn = same && s.show === "list" ? 1 : q;
  let c = "";
  if (s.show === "list") c = b.items.map((it, i) => { const hot = t >= it.at - 0.05, qq = hot ? outBack((t - it.at + 0.05) / 0.28) : 0, y = 58 - (b.items.length - 1) * 54 + i * 108; return R(-W2 + 30, y - 44, w - 60, 88, "#c3cff3", 14) + (hot ? R(-W2 + 30, y - 44, (w - 60) * clamp(qq), 88, i % 2 ? "#2b49ad" : NAVY, 14) + (it.i ? icon(it.i, -W2 + 82, y, 54, "#fff", 2.3) : C(-W2 + 82, y, 24, A) + T(String(i + 1), -W2 + 82, y + 12, 34, "#fff")) + T(it.t, -W2 + 126, y + 15, 44, "#fff", { anchor: "start", max: w - 180 }) : ""); }).join("");
  else if (s.show === "stat") c = T(s.stat, 0, 116, 270 * (k ? 0.6 + 0.4 * outBack(span(t, s.at - 0.1, s.at + 0.25)) : 1), A, { max: w - 70 }) + L(`M-220 230L-120 190L-40 214L60 150L130 176L${mix(130, 220, span(t, s.a, s.b))} ${mix(176, 110, span(t, s.a, s.b))}`, "#2b49ad", 14);
  else if (s.show === "cta") c = C(0, 20, 130, A) + P("M-44 -48L78 20L-44 88Z", "#fff") + T(brief(s.key, 14), 0, 236, 66, NAVY, { max: w - 60 });
  else if (s.show === "icon") c = R(-W2 + 26, -h / 2 + 118, w - 52, h - 250, "#2b49ad", 18) + [0, 1, 2, 3, 4, 5].map((i) => G(`rotate(${i * 60 + t * 8} 0 8)`, P("M0 8L-60 -400H60Z", "#4566d3", 'opacity=".55"'))).join("").replace(/^/, `<g clip-path="url(#pic)">`) + "</g>" + icon(s.icon, 0, 8, 250 * (k ? outBack(span(t, s.at - 0.12, s.at + 0.2)) : 1), "#fff", 1.9) + T(s.key, 0, h / 2 - 42, 70, NAVY, { max: w - 60 });
  else c = wrap(s.key, 0, 40, 120, NAVY, w - 70, 2);
  return G(at(746, 474, 1, -2) + ` scale(${clamp(turn, 0.02, 1.2).toFixed(3)} 1) skewY(${n1((1 - turn) * 12)})`, `<clipPath id="pic"><rect x="${-W2 + 26}" y="${-h / 2 + 118}" width="${w - 52}" height="${h - 250}" rx="18"/></clipPath>` + R(-W2 + 16, -h / 2 + 20, w, h, "#040920", 26, 'opacity=".45"') + R(-W2, -h / 2, w, h, "url(#panel)", 26) + P(`M${-W2} ${-h / 2 + 92}V${-h / 2 + 26}q0 -26 26 -26H${W2 - 26}q26 0 26 26V${-h / 2 + 92}Z`, "url(#red)") + T(brief(b.kicker || b.head, 22).toUpperCase(), 0, -h / 2 + 64, 44, inkOn(A), { max: w - 60 }) + (s.show === "image" ? "" : c));
}
function desk(t, k) {
  const s = D.shots[k], b = D.beats[s.beat], u = s.beat ? outCubic(span(t, b.a, b.a + 0.45)) : 1, tape = D.shots.filter((x) => x.first).map((x) => D.beats[x.beat].head).join("   •   ") + "   •   ";
  const len = wide(tape, 46), x = -((t * 150) % len);
  return P("M-60 1466C300 1420 780 1420 1140 1466V1960H-60Z", "url(#desk)")
    + G(at(190, 1452, 1, -7), R(-110, -30, 220, 34, "#fff", 4) + R(-96, -46, 220, 34, "#eef1fb", 4) + L("M-76 -34H80M-76 -22H40", "#b9c3e6", 5)) + G(at(890, 1424), P("M-48 -80H48L38 34H-38Z", "#fff") + P("M-44 -40H44L41 -4H-41Z", A) + L("M46 -58C90 -62 86 10 40 8", "#fff", 13) + O(0, -80, 48, 11, "#5a3424"))
    + `<g transform="translate(${n1(-1100 * (1 - u))} 0)">` + P("M0 1612H820L780 1716H0Z", "#ffffff") + P("M0 1612H226L190 1716H0Z", "url(#red)") + T("LIVE", 98, 1682, 56, inkOn(A)) + C(-10, 0, 0, "#fff") + T(brief(b.head, 30), 246, 1681, 50, NAVY, { anchor: "start", max: 510 }) + "</g>"
    + R(0, 1716, W, 82, "#ffd84d") + `<g transform="translate(${n1(x)} 0)">` + [0, 1, 2, 3].map((i) => len * i < W + len ? T(tape, len * i, 1774, 46, NAVY, { anchor: "start" }) : "").join("") + "</g>" + R(0, 1798, W, 130, NAVY) + [0, 1, 2, 3, 4, 5, 6, 7, 8].map((i) => R(i * 130 - (t * 20) % 130, 1840, 90, 12, "#2b3b7d", 6)).join("");
}
frame = (t) => {
  const k = shotAt(t), s = D.shots[k], f = FRAMES[k], cam = CAMS[f], push = 1 + 0.035 * span(t, s.a, s.b) + (k ? 0.06 * (1 - outCubic((t - s.a) / 0.2)) : 0);
  const p = headMove(t, AIM), o = { t, ...p, lag: 0, m: mouth(t), md: mood(t), open: blink(t, 5), gesture: gesture(t, PICK, f === "close" ? 0.76 : 1) }, z = { close: 1.25, panel: 1.06, wide: 1 }[f];
  o.md[2] = Math.min(o.md[2], 0.55); // a professional never quite grins
  const back = G(`translate(540 700) scale(${(z * push).toFixed(3)}) translate(-540 -700)`, wall(t)) + R(0, 0, W, H, "url(#vig)");
  const front = G(at(cam.x, cam.y, cam.s * push), human(o, LOOK)) + desk(t, k);
  const big = f === "close" && s.icon || f === "wide" ? G(at(f === "wide" ? 540 : 880, f === "wide" ? 380 : 330, k ? clamp(spring(t - (f === "wide" ? s.a : s.at - 0.15), 2, 8), 0, 1.3) : 1, -5), f === "wide" ? R(-400, -130, 800, 250, "#040920", 24, 'opacity=".4" transform="translate(14 16)"') + R(-400, -130, 800, 250, "url(#red)", 24) + R(-384, -114, 768, 218, "none", 16, 'stroke="#fff" stroke-width="7"') + (s.icon ? icon(s.icon, -270, -4, 160, inkOn(A), 2.2) : "") + T(s.stat || s.key, s.icon ? 80 : 0, 40, 130, inkOn(A), { max: s.icon ? 510 : 700 }) : C(0, 0, 120, "#fff") + C(0, 0, 102, "url(#red)") + icon(s.icon, 0, 0, 120, inkOn(A), 2.2)) : "";
  paint("w2back", svg(back + (f === "panel" ? panel(t, k) : big) + (s.show === "image" ? "" : front), DEFS));
  paint("w2front", s.show === "image" ? svg(front) : "");
  photo(t, (q) => ({ x: 486, y: 288, w: 522, h: 440, r: 16, turn: -2, s: q }));
  caption(t, 1508, 74, (w, now) => [`color:${now ? NAVY : "#fff"};background:${now ? "#ffd84d" : NAVY};padding:4px 18px;margin:2px -10px;text-transform:uppercase`, w]);
};
