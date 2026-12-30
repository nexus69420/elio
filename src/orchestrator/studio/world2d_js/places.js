// Eight places in the same art style. `back` is drawn once and stays put; `front` is what the people sit or stand behind.
const NIGHT = (() => {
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
const NEWSROOM = (() => {
  let s = R(-300, 0, 1700, H, "url(#sky)"), dots = "";
  for (let x = 0; x < 34; x++) for (let y = 0; y < 17; y++) { const v = Math.sin(x * 0.55 + 1.2) * Math.cos(y * 0.5 - 0.6) + 0.55 * Math.sin(x * 0.21 + y * 0.6); if (v > 0.12) dots += C(x * 44, y * 44, 13, "#6f93ff", `opacity="${(0.3 + 0.35 * rnd(x * 9 + y)).toFixed(2)}"`); }
  s += G(at(-120, 200), dots) + O(540, 760, 620, 500, "url(#beam)", 'opacity=".5"') + many(4, (i) => P(`M${-300 + i * 460} 0L${-140 + i * 460} 0L${-420 + i * 460} 1700L${-620 + i * 460} 1700Z`, "#9db8ff", 'opacity=".07"'));
  return s + R(-300, 0, 1700, 96, "#101b46") + R(-300, 96, 1700, 12, A) + many(7, (i) => G(at(-60 + i * 200, 58), P("M-50 0H50L36 70H-36Z", "#2b3563") + O(0, 70, 38, 13, "#fff6c9") + P("M-38 74L-130 700H130L38 74Z", "#fff6c9", 'opacity=".045"')));
})();
const STREET = () => R(-200, 0, 1480, H, "url(#air)") + C(850, 300, 90, "#fff2c4", 'opacity=".9"') + many(3, (i) => G(at(120 + i * 380, 210 + (i % 2) * 130, 1 - i * 0.16), O(0, 0, 120, 40, "#fff", 'opacity=".75"') + O(-50, -26, 60, 44, "#fff", 'opacity=".75"') + O(30, -36, 70, 52, "#fff", 'opacity=".75"')))
  + many(9, (i) => { const x = -180 + i * 160, h = 560 + rnd(i + 2) * 420, c = ["#b7a7c9", "#c9a9a6", "#a9b9cc", "#d3b89a"][i % 4]; return R(x, 1300 - h, 168, h, c) + many(Math.floor(h / 92), (j) => many(3, (k) => R(x + 22 + k * 46, 1330 - h + j * 92, 30, 48, rnd(i * 7 + j * 3 + k) > 0.6 ? "#ffe6a8" : "#8d8fa8", 3))); })
  + [[-140, "#d9573f", "#f6e4c8"], [250, "#2f8f86", "#f3d9b8"], [650, "#e0a02e", "#efe0cc"], [1010, "#6b5aa8", "#f1dcd0"]].map(([x, c, w], n) => R(x, 860, 370, 560, w) + R(x + 24, 1040, 200, 290, "#6e97ad", 8) + R(x + 36, 1052, 176, 266, "#a9cbd8", 4) + P(`M${x + 50} 1310L${x + 150} 1060H${x + 196}L${x + 96} 1310Z`, "#fff", 'opacity=".25"') + R(x + 250, 1040, 96, 380, dark(c, 0.3), 6) + C(x + 268, 1240, 8, "#ffe3a3")
    + many(6, (i) => P(`M${x - 10 + i * 65} 930h65v70q-32 40 -65 0Z`, i % 2 ? "#fff6e6" : c)) + R(x - 10, 900, 390, 34, dark(c, 0.15), 6) + R(x + 60, 800, 250, 84, c, 12) + [0, 1, 2].map((i) => R(x + 96 + i * 62, 832, 46, 18, "#fff", 9, 'opacity=".85"')).join("")).join("")
  + R(-200, 1410, 1480, 90, "#cfc4bb") + R(-200, 1490, 1480, 500, "#8b8a96") + R(-200, 1488, 1480, 14, "#a9a29c")
  + many(2, (i) => G(at(40 + i * 960, 1430), R(-9, -560, 18, 560, "#3a3f52", 6) + P("M-46 -560H46L28 -650H-28Z", "#ffe6a8") + R(-52, -572, 104, 16, "#3a3f52", 6)));
const PARK = () => R(-200, 0, 1480, H, "url(#air)") + C(230, 290, 100, "#fff2c4") + many(3, (i) => G(at(330 + i * 330, 230 + (i % 2) * 150, 1 - i * 0.12), O(0, 0, 130, 42, "#fff", 'opacity=".8"') + O(-50, -28, 64, 46, "#fff", 'opacity=".8"') + O(36, -38, 74, 54, "#fff", 'opacity=".8"')))
  + O(180, 1130, 620, 330, "#a8c79a") + O(960, 1150, 640, 380, "#93b98a") + many(7, (i) => { const x = -120 + i * 200, y = 930 + (i % 3) * 40; return R(x - 14, y, 28, 230, "#8a6246", 8) + C(x, y - 50, 104, "#5f9a68") + C(x - 66, y + 6, 76, "#6da877") + C(x + 64, y + 2, 80, "#548d5e") + C(x - 20, y - 80, 54, "#86bb85", 'opacity=".7"'); })
  + R(-200, 1140, 1480, 860, "#8fbf7a") + P("M420 1140C520 1240 240 1400 -40 1960H760C760 1500 640 1260 560 1140Z", "#ecd9b2") + O(930, 1330, 240, 66, "#8ec3d6") + O(930, 1322, 224, 54, "#a9d8e6") + L("M820 1316h90M900 1340h120", "#fff", 7, 'opacity=".7"')
  + many(26, (i) => { const x = rnd(i) * 1200 - 60, y = 1230 + rnd(i + 40) * 330; return Math.abs(x - 420) < 230 || x > 680 && y < 1420 ? "" : C(x, y, 9, ["#fff", "#ffd35c", "#f28b82"][i % 3]) + C(x, y, 4, "#e0a02e"); });

const mug = (x, y, c, s = 1, t = 0) => G(at(x, y, s), O(12, 74, 88, 16, "#1c0d08", 'opacity=".35"') + P("M-62 -66H62L52 76H-52Z", c) + O(0, -66, 62, 15, dark(c, 0.35)) + L("M58 -34C112 -40 108 40 52 36", c, 16) + [0, 1, 2].map((i) => { const u = (t * 0.45 + i / 3) % 1; return L(`M${-22 + i * 22} ${-90 - u * 90}q${n1(14 * Math.sin(t * 2 + i))} -20 0 -40`, "#ffffff", 7, `opacity="${(0.4 * Math.sin(u * Math.PI)).toFixed(2)}"`); }).join(""));
const mic = (x, y) => L(`M${x - 72} 1960C${x - 72} ${y + 132} ${x + 28} ${y + 122} ${x + 8} ${y + 32}`, "#20242c", 22) + G(at(x, y, 1, -18), R(-46, -84, 92, 132, "#2b313c", 44) + R(-46, -26, 92, 14, A) + [0, 1, 2].map((i) => L(`M-30 ${-62 + i * 14}H30`, "#59616f", 5)).join(""));
const books = (x, y, a, b) => G(at(x, y, 1, -6), R(-120, -34, 240, 40, a, 6) + R(-108, -66, 220, 34, b, 6) + R(-104, -28, 200, 8, "#fff", 0, 'opacity=".4"'));
const table = (c, edge, y = 1690) => P(`M-60 ${y}Q540 ${y - 50} 1140 ${y}V1960H-60Z`, c) + L(`M-60 ${y + 2}Q540 ${y - 48} 1140 ${y + 2}`, edge, 8);
const CREAM = { paper: ["#fffaf0", "#f3e6cf"], ink: "#17324a", dim: "#a99b80", row: "#e2d5bb" };
const PLACES = {
  studio: { back: () => NIGHT + C(1010, 330, 330, "url(#lamp)"), blur: 0, night: 0.62, hang: true, board: CREAM, cap: "#0a1826",
    defs: lin("wall", [[0, "#1c4460"], [0.65, "#17324a"], [1, "#0e2032"]]) + lin("night", [[0, "#1a2f57"], [0.7, "#55457a"], [1, "#d77a6a"]]) + rad("lamp", [[0, "#ffc06a", 0.6], [1, "#ffc06a", 0]]),
    front: (t) => table("url(#wood)", "#c98a5a") + mug(848, 1716, A, 1, t) + books(170, 1760, "#e9b949", "#d9573f") + mic(632, 1668), wood: ["#8a5334", "#381c12"] },
  news: { back: () => NEWSROOM, blur: 0, night: 0.5, hang: false, header: true, board: { paper: ["#ffffff", "#d8e2ff"], ink: "#101b46", dim: "#7f8fc4", row: "#c3cff3" }, cap: "#101b46",
    defs: lin("sky", [[0, "#16296b"], [0.6, "#2a49a8"], [1, "#101b46"]]) + rad("beam", [[0, "#8fb4ff", 0.75], [1, "#8fb4ff", 0]]), wood: ["#dfe6fb", "#22347e"],
    front: (t, k) => { const s = D.shots[k], b = D.beats[s.beat], u = s.beat ? outCubic(span(t, b.a, b.a + 0.45)) : 1, tape = D.shots.filter((x) => x.first).map((x) => D.beats[x.beat].head).join("   •   ") + "   •   ", len = wide(tape, 46), x = -((t * 150) % len);
      return table("url(#wood)", "#ffffff", 1560) + `<g transform="translate(${n1(-1100 * (1 - u))} 0)">` + P("M0 1622H820L780 1716H0Z", "#ffffff") + P("M0 1622H226L190 1716H0Z", A) + T("LIVE", 98, 1688, 54, inkOn(A)) + T(brief(b.head, 30), 246, 1687, 48, "#101b46", { anchor: "start", max: 510 }) + "</g>"
        + R(0, 1716, W, 82, "#ffd84d") + `<g transform="translate(${n1(x)} 0)">` + [0, 1, 2, 3].map((i) => len * i < W + len ? T(tape, len * i, 1774, 46, "#101b46", { anchor: "start" }) : "").join("") + "</g>" + R(0, 1798, W, 130, "#101b46"); } },
  kitchen: { back: () => ROOM.asha(), room: "asha", blur: 5, night: 0.12, hang: false, board: CREAM, cap: "#3a2118", wood: ["#e9d2a8", "#a9744a"],
    front: (t) => table("url(#wood)", "#fff1d4", 1700) + mug(880, 1716, A, 0.92, t) + G(at(190, 1720), C(-44, -62, 46, "#e2603f") + C(40, -66, 44, "#f0b23c") + C(-2, -92, 44, "#8db04f") + L("M-2 -134q6 -22 22 -26", "#5b4a2a", 7) + P("M-130 -46H130C120 40 70 66 0 66C-70 66 -120 40 -130 -46Z", "#4f86a0") + L("M-126 -30H126", "#a9d0de", 9)) },
  den: { back: () => ROOM.dev(), room: "dev", blur: 5, night: 0.4, hang: false, board: { paper: ["#2b2d5c", "#1c1e40"], ink: "#ffffff", dim: "#8f90bd", row: "#3c3f77" }, cap: "#14152e", wood: ["#4a3f6b", "#1d1b3a"],
    front: (t) => table("url(#wood)", "#8c7fc4", 1710) + mic(250, 1650) + G(at(660, 1790), R(-210, -40, 420, 92, "#14152e", 16) + many(3, (j) => many(10, (i) => R(-194 + i * 39, -28 + j * 25, 32, 19, tint("#6b5fd0", A, 0.5 + 0.5 * Math.sin(t * 1.6 + i * 0.7 + j)), 4)))) + mug(952, 1722, "#e8e4ff", 0.72) },
  living: { back: () => ROOM.mei(), room: "mei", blur: 5, night: 0.08, hang: false, board: CREAM, cap: "#4a2f36", wood: ["#c79a7a", "#7d5440"],
    front: (t) => table("url(#wood)", "#ead0b8", 1720) + books(840, 1786, "#7f9fb8", "#e8a06a") + G(at(210, 1736), P("M-62 -70H62L46 60H-46Z", "#f3ece4") + many(7, (i) => P("M0 -60C-40 -130 -30 -210 0 -270C30 -210 40 -130 0 -60Z", i % 2 ? "#6f9a72" : "#8db587", `transform="rotate(${-57 + i * 19 + Math.sin(t + i) * 1.2} 0 -60)"`))) },
  library: { back: () => ROOM.theo(), room: "theo", blur: 5, night: 0.35, hang: false, board: CREAM, cap: "#2b1812", wood: ["#8a5638", "#3a2218"],
    front: (t) => table("url(#wood)", "#c98f66", 1700) + books(210, 1770, "#38506b", "#c98a3c") + G(at(210, 1700, 0.9, 4), R(-104, -34, 208, 36, "#6d7f56", 6)) + mug(880, 1726, A, 0.92, t) },
  street: { back: STREET, blur: 4, night: 0, hang: false, board: CREAM, cap: "#2c2a40", defs: lin("air", [[0, "#8fc7e6"], [1, "#fbe6c8"]]), wood: ["#5b6076", "#3a3f52"],
    front: () => R(-60, 1716, 1200, 34, "url(#wood)", 12) + R(-60, 1860, 1200, 26, "url(#wood)", 10) + many(12, (i) => R(10 + i * 96, 1740, 18, 220, "#4a4f66", 6)) + many(3, (i) => G(at(130 + i * 410, 1720), R(-120, -46, 240, 70, "#a86a48", 10) + R(-120, -46, 240, 14, "#c98a63", 7) + many(7, (j) => C(-96 + j * 32, -62 - (j % 2) * 18, 26, "#6da877") + C(-90 + j * 32, -78 - (j % 2) * 20, 13, ["#f28b82", "#ffd35c", "#ffffff"][(i + j) % 3])))) },
  park: { back: PARK, blur: 4, night: 0, hang: false, board: CREAM, cap: "#22402c", defs: lin("air", [[0, "#9ed4ee"], [1, "#f2f3da"]]), wood: ["#d8a672", "#8f623f"],
    front: (t) => table("url(#wood)", "#f0cd9e", 1710) + many(3, (i) => L(`M-60 ${1770 + i * 62}Q540 ${1724 + i * 62} 1140 ${1770 + i * 62}`, "#8f623f", 5, 'opacity=".6"')) + G(at(214, 1716), P("M-120 -70H120L98 60H-98Z", "#c98d4f") + many(3, (i) => L(`M${-112 + i * 6} ${-40 + i * 34}H${112 - i * 6}`, "#a86f38", 9)) + L("M-90 -74C-80 -210 80 -210 90 -74", "#a86f38", 14) + P("M-126 -84Q0 -130 126 -84L104 -30Q0 -60 -104 -30Z", "#e8604f") + many(5, (i) => R(-88 + i * 40, -88, 14, 40, "#fff", 0, 'opacity=".6"'))) + mug(880, 1730, A, 0.8) },
};
