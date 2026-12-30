// The cast: eight people in one art style. A head and an outfit are separate, so anyone can wear anything in any colour.
const many = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join("");
const strands = (list, c, w = 7) => L(list, c, w, 'opacity=".8"');
const HEADS = {
  // sixty-something, silver bun, reading glasses, maroon cardigan over a mustard blouse
  asha: { skin: "#a8693f", shade: "#84492a", blush: "#c2503c", line: "#2a1814", iris: "#5a3420", lip: "#a03f42", lipLine: "#7c2c31", browColor: "#6f6a70", brow: 4, nose: 1.1, lash: false, earring: "#f0c04a",
    hairBack: ({ yaw }) => C(-yaw * 40 + 20, -214, 88, "#a9a6ae") + strands(`M${-yaw * 40 - 34} -244q54 -46 108 0M${-yaw * 40 - 40} -214q60 -50 122 0`, "#d6d4da") + P("M-176 40C-206 -190 206 -190 176 40C186 60 170 80 158 84H-158C-170 80 -186 60 -176 40Z", "#8f8c95"),
    hairFront: ({ yaw }) => { const x = yaw * 26; return P(`M${-172 - yaw * 6} 40C-208 -130 -140 -226 0 -226C140 -226 208 -130 ${172 - yaw * 6} 40C170 -30 ${140 + x} -96 ${10 + x} -146C${-130 + x} -100 -168 -40 ${-172 - yaw * 6} 40Z`, "#b9b6be") + strands(`M${6 + x} -214C${-80 + x} -190 -150 -120 -166 -20M${6 + x} -190C${-60 + x} -160 -130 -110 -156 -50M${16 + x} -214C${90 + x} -190 150 -120 166 -20M${20 + x} -186C${70 + x} -160 130 -110 154 -50`, "#dcdae0"); },
    over: ({ py, at3 }) => { const [a, s1] = at3(-72, 1.08), [b, s2] = at3(72, 1.08), y = 2 + py; return R(a - 56 * s1, y - 48, 112 * s1, 98, "#ffffff", 44, 'fill-opacity=".1" stroke="#3a2430" stroke-width="9"') + R(b - 56 * s2, y - 48, 112 * s2, 98, "#ffffff", 44, 'fill-opacity=".1" stroke="#3a2430" stroke-width="9"') + L(`M${n1(a + 56 * s1)} ${n1(y - 8)}Q${n1((a + b) / 2)} ${n1(y - 24)} ${n1(b - 56 * s2)} ${n1(y - 8)}`, "#3a2430", 9); },
    beard: ({ py, at3 }) => [-1, 1].map((q) => { const [x] = at3(q * 78), [e] = at3(q * 132); return L(`M${n1(x)} ${n1(66 + py)}Q${n1(x + q * 26)} ${n1(96 + py)} ${n1(x + q * 8)} ${n1(128 + py)}`, "#84492a", 6, 'opacity=".7"') + L(`M${n1(e)} ${n1(-4 + py)}l${q * 12} -9M${n1(e)} ${n1(8 + py)}l${q * 13} 2`, "#84492a", 5, 'opacity=".7"'); }).join(""), },
  // early twenties, dark curls, short beard, lilac hoodie
  dev: { skin: "#c98a5e", shade: "#a0643f", blush: "#cf5f48", line: "#1f1518", iris: "#4a2c1c", lip: "#b05a4c", lipLine: "#83382f", browColor: "#1d1618", brow: 10, nose: 1.25, lash: false,
    hairBack: () => P("M-172 30C-200 -170 200 -170 172 30Z", "#1d1618"),
    hairFront: ({ yaw, lag }) => { const x = yaw * 26 - lag * 6; return many(13, (i) => { const a = Math.PI * (1.03 + i * 0.078); return C(Math.cos(a) * 158 + x * 0.6, -46 + Math.sin(a) * 158, 54, "#1d1618"); }) + many(7, (i) => C(-112 + i * 38 + x, -138 - Math.sin(i / 6 * Math.PI) * 26, 46, "#241b1e")) + many(9, (i) => L(`M${n1(-120 + i * 32 + x)} ${n1(-150 - Math.sin(i / 8 * Math.PI) * 60 + (i % 2) * 26)}q16 -26 34 -4q4 20 -14 20`, "#4a3a3c", 7)); },
    beard: ({ yaw, py, jaw, at3 }) => { const [m] = at3(0, 1.02); return `<g clip-path="url(#${UID}skull)">` + P(`M-190 20C-168 60 -150 70 ${n1(m - 84)} ${n1(84 + py)}Q${n1(m)} ${n1(66 + py)} ${n1(m + 84)} ${n1(84 + py)}C150 70 168 60 190 20V230H-190Z`, "#2c2021", 'opacity=".9"') + O(m, 122 + py, 62, 26, "#c98a5e") + "</g>"; }, },
  // thirties, long straight black hair with a fringe, striped tee
  mei: { skin: "#f6cfb2", shade: "#dba283", blush: "#f0837a", line: "#241a22", iris: "#3b2a26", lip: "#cf4f5c", lipLine: "#a83a48", browColor: "#2a2028", brow: 4, nose: 0.6, lash: true, earring: "#e8c25a",
    hairBack: ({ lag, t }) => { const s = -lag * 22, w = Math.sin(t * 1.4) * 3; return P(`M-186 -40C-206 -250 206 -250 186 -40C${206 + s} 140 ${200 + s + w} 330 ${190 + s + w} 520H${-190 + s + w}C${-200 + s + w} 330 ${-206 + s} 140 -186 -40Z`, "#211a24"); },
    hairFront: ({ yaw, lag, t }) => { const x = yaw * 26, s = -lag * 16, w = Math.sin(t * 1.4) * 3; return P(`M${-172 - yaw * 6} 20C-206 -140 -140 -232 0 -232C140 -232 206 -140 ${172 - yaw * 6} 20L${150 + x * 0.4} -20L${132 + x} -62Q${x} -40 ${-132 + x} -62L${-150 + x * 0.4} -20Z`, "#2a212e") + strands(`M${-90 + x} -200Q${-110 + x} -130 ${-100 + x} -66M${-34 + x} -214Q${-46 + x} -130 ${-38 + x} -58M${26 + x} -214Q${34 + x} -130 ${28 + x} -58M${84 + x} -200Q${104 + x} -130 ${92 + x} -66`, "#55465c") + [-1, 1].map((q) => P(`M${q * 172 - yaw * 6} -20C${q * 200 + s} 120 ${q * 190 + s + w} 320 ${q * 178 + s + w} 480H${q * 112 + s + w}C${q * 140 + s} 320 ${q * 160 + s} 140 ${q * 150} 0Z`, "#2a212e") + strands(`M${q * 178 - yaw * 4} 60C${q * 180 + s} 180 ${q * 166 + s} 320 ${q * 150 + s + w} 460`, "#55465c")).join(""); }, },
  // forties, shaved head, full beard, denim shirt over a white tee
  theo: { skin: "#6f4630", shade: "#51301f", blush: "#96452f", line: "#140d0c", iris: "#2e1a12", lip: "#8a443c", lipLine: "#5a2622", browColor: "#17100f", brow: 9, nose: 1.5, lash: false,
    hairBack: () => "", hairFront: ({ yaw }) => O(-44 + yaw * 40, -128, 46, 17, "#a8765a", `opacity=".4" transform="rotate(-14 -44 -128)"`),
    beard: ({ yaw, py, jaw, at3 }) => { const [m] = at3(0, 1.02); return P(`M-168 0C-160 60 -130 74 ${n1(m - 84)} ${n1(82 + py)}Q${n1(m)} ${n1(62 + py)} ${n1(m + 84)} ${n1(82 + py)}C130 74 160 60 168 0C182 100 ${150 + jaw} 176 ${96 + jaw} 214C${50 + jaw} 244 ${-50 + jaw} 244 ${-96 + jaw} 214C${-150 + jaw} 176 -182 100 -168 0Z`, "#1c1413") + strands(`M${-90 + jaw} 170q14 30 34 40M${-30 + jaw} 190q10 24 20 34M${90 + jaw} 170q-14 30 -34 40M${36 + jaw} 190q-10 24 -16 34`, "#4a3a36", 6) + O(m, 121 + py, 60, 24, "#6f4630"); }, },
  // the late-night host: dark plum bob, green eyes
  nora: {
  skin: "#f0b48d", shade: "#cf8462", blush: "#ea6a5e", line: "#2c1720", iris: "#4f7f5a", lip: "#c4485a", lipLine: "#9c3345", browColor: "#3a1d2b", brow: 5, nose: 0.8, lash: true, earring: "#ffcf4a",
  hairBack: ({ yaw, lag, t }) => { const s = -lag * 26, w = Math.sin(t * 1.7) * 5; return P(`M-188 -60C-214 -262 214 -262 188 -60C${236 + s} 40 ${214 + s + w} 150 ${238 + s + w} 236C${176 + s} 262 ${120 + s} 250 ${100 + s} 220H${-100 + s}C${-120 + s} 250 ${-176 + s} 262 ${-238 + s + w} 236C${-214 + s + w} 150 ${-236 + s} 40 -188 -60Z`, "#3a1d2b")
    + L(`M${-196 + s} 40Q${-190 + s} 140 ${-208 + s + w} 214M${196 + s} 40Q${190 + s} 140 ${208 + s + w} 214M${-168 + s} 80Q${-160 + s} 160 ${-170 + s + w} 226M${168 + s} 80Q${160 + s} 160 ${170 + s + w} 226`, "#6b3347", 8, 'opacity=".8"'); },
  hairFront: ({ yaw, lag, t }) => { const x = yaw * 26, l = -lag * 14; return P(`M${-176 - yaw * 6} 34C${-206} -120 -150 -236 6 -232C150 -230 206 -130 ${178 - yaw * 6} 40C${172} -10 ${160 + x * 0.4} -50 ${132 + x} -88C${70 + x} -84 ${-10 + x} -112 ${-50 + x} -152C${-76 + x} -92 ${-150 + x * 0.6} -60 ${-176 - yaw * 6} 34Z`, "#3a1d2b")
    + L(`M${-40 + x} -176C${-80 + x} -110 -140 -90 -166 -20M${-20 + x} -186C${30 + x} -130 ${90 + x} -120 ${140 + x * 0.6} -84M${20 + x} -204C${80 + x} -180 140 -150 162 -80`, "#6b3347", 8, 'opacity=".85"')
    + P(`M${-196 + l} 20C${-206 + l} 90 ${-190 + l} 120 ${-182 + l} 170C${-160 + l} 120 ${-158 + l} 70 ${-166} 0Z`, "#3a1d2b") + P(`M${196 + l} 20C${206 + l} 90 ${190 + l} 120 ${182 + l} 170C${160 + l} 120 ${158 + l} 70 ${166} 0Z`, "#3a1d2b"); },
  },
  // the anchor: silver sweep and a moustache that never moves off duty
  victor: {
  skin: "#d99a6c", shade: "#b06f47", blush: "#d4593f", line: "#2a2030", iris: "#5b7fb8", lip: "#a8503f", lipLine: "#7d3429", browColor: "#7b7f90", brow: 11, nose: 1.5, lash: false,
  hairBack: () => P("M-178 40C-206 -190 206 -190 178 40C184 70 170 90 158 96H-158C-170 90 -184 70 -178 40Z", "#83879a"),
  hairFront: (o) => { const { yaw } = o, x = yaw * 24, [open] = (o.m || [0]), y = open * 6, mx = yaw * 104; return P(`M${-174 - yaw * 8} 14C-206 -130 ${-150 + x} -236 ${-30 + x} -250C${60 + x} -276 ${180 + x} -230 ${168 + x * 0.4} -120C${190} -70 184 -20 ${172 - yaw * 8} 14C168 -40 ${156} -80 ${120 + x} -110C${50 + x} -96 ${-60 + x} -104 ${-108 + x} -134C${-130 + x} -90 -160 -50 ${-174 - yaw * 8} 14Z`, "#b9bcc6")
    + L(`M${-120 + x} -160C${-70 + x} -220 ${50 + x} -240 ${130 + x} -190M${-90 + x} -140C${-30 + x} -180 ${70 + x} -190 ${140 + x} -140`, "#e4e6ec", 9)
    // the moustache rides the upper lip
    + P(`M${mx} ${84 + y * 0.3}C${mx + 34} ${64} ${mx + 88} ${78 - y} ${mx + 112} ${110 - y * 1.6}C${mx + 84} ${108 - y} ${mx + 40} ${122 - y * 0.2} ${mx} ${108 + y * 0.2}C${mx - 40} ${122 - y * 0.2} ${mx - 84} ${108 - y} ${mx - 112} ${110 - y * 1.6}C${mx - 88} ${78 - y} ${mx - 34} ${64} ${mx} ${84 + y * 0.3}Z`, "#b9bcc6", `stroke="#83879a" stroke-width="5"`); },
  },
  // mid-twenties, warm headscarf, big lashes
  zoya: { skin: "#dba47c", shade: "#b87d57", blush: "#dc6b5c", line: "#2a191a", iris: "#6b4326", lip: "#b9434f", lipLine: "#8f2f3b", browColor: "#33211c", brow: 6, nose: 0.9, lash: true, covered: true,
    hairBack: () => P("M-190 -30C-214 -262 214 -262 190 -30C200 90 170 190 120 250H-120C-170 190 -200 90 -190 -30Z", dark(ZOYA(), 0.22)),
    hairFront: ({ yaw }) => { const x = yaw * 24; return `<path fill-rule="evenodd" fill="${ZOYA()}" d="M-184 -10C-204 -250 204 -250 184 -10C190 110 150 214 70 246H-70C-150 214 -190 110 -184 -10ZM${-136 + x} -20C${-138 + x} 80 ${-104 + x} 158 ${-52 + x} 188Q${x} 206 ${52 + x} 188C${104 + x} 158 ${138 + x} 80 ${136 + x} -20C${128 + x} -110 ${64 + x} -140 ${x} -140C${-64 + x} -140 ${-128 + x} -110 ${-136 + x} -20Z"/>`
      + P(`M${-134 + x} -34C${-126 + x} -112 ${-64 + x} -142 ${x} -142C${64 + x} -142 ${126 + x} -112 ${134 + x} -34C${116 + x} -92 ${62 + x} -118 ${x} -118C${-62 + x} -118 ${-116 + x} -92 ${-134 + x} -34Z`, dark(ZOYA(), 0.3))
      + L(`M${-40 + x} -206C-130 -180 -172 -90 -168 40M${50 + x} -204C130 -170 168 -80 166 50M-160 90C-140 170 -90 214 -40 232M158 96C140 170 100 208 60 226`, light(ZOYA(), 0.22), 8, 'opacity=".7"'); },
    scarf: () => P("M-128 -74C-150 0 -178 50 -150 104C-90 176 60 190 140 112C172 60 150 0 128 -74C70 -10 -70 -10 -128 -74Z", ZOYA()) + P("M-20 70C60 90 120 180 116 330C92 380 40 372 16 330C20 220 -8 130 -70 96Z", dark(ZOYA(), 0.12)) + L("M-132 20C-70 96 60 104 136 26M-140 66C-70 134 50 142 130 78M34 130C66 190 74 260 70 330", dark(ZOYA(), 0.3), 7, 'opacity=".6"') },
  // eighteen, copper hair that does what it wants, freckles
  leo: { skin: "#f7cdb0", shade: "#dd9f7e", blush: "#ef7a63", line: "#3a1f16", iris: "#3f7f9a", lip: "#c9605a", lipLine: "#a04440", browColor: "#9c4a22", brow: 8, nose: 0.8, lash: false,
    hairBack: () => P("M-176 20C-196 -186 196 -186 176 20L150 70H-150Z", "#a44c20"),
    hairFront: ({ yaw, lag }) => { const x = yaw * 26 - lag * 8; return P(`M${-174 - yaw * 6} 26C-212 -90 -190 -170 -132 -204L${-150 + x} -246L${-84 + x} -226L${-60 + x} -278L${-8 + x} -238L${52 + x} -284L${72 + x} -232L${144 + x} -244L${134 + x * 0.6} -196C190 -160 208 -90 ${174 - yaw * 6} 26C170 -20 162 -56 ${142 + x * 0.5} -84L${112 + x} -52L${82 + x} -104L${34 + x} -58L${6 + x} -112L${-48 + x} -60L${-70 + x} -108L${-118 + x} -54C${-150 + x * 0.5} -60 -168 -20 ${-174 - yaw * 6} 26Z`, "#cf6a2e")
      + strands(`M${-90 + x} -196Q${-120 + x} -150 ${-122 + x} -96M${-20 + x} -212Q${-44 + x} -160 ${-40 + x} -104M${50 + x} -216Q${54 + x} -160 ${40 + x} -106M${110 + x} -190Q${134 + x} -150 ${124 + x} -96`, "#f0a060"); },
    over: ({ py, at3 }) => [[-110, 52], [-88, 66], [-66, 52], [-96, 40], [110, 52], [88, 66], [66, 52], [96, 40]].map(([fx, fy]) => { const [q, z] = at3(fx); return O(q, fy + py, 5 * z, 5, "#c9764e", 'opacity=".75"'); }).join("") },
};
let SCARF = "#d9694a";
const ZOYA = () => SCARF;

const BODY = "M-262 760L-272 170C-268 86 -210 50 -112 26Q0 112 112 26C210 50 268 86 272 170L262 760Z";
const tee = (c, skin) => P("M-124 10H124L70 116H-70Z", skin) + P(BODY, c);
const flap = (c, inner = 84, low = 70) => P(`M-120 22C-214 46 -276 90 -276 172L-268 780H${-low}C${-low - 28} 520 -112 240 ${-inner} 34Z`, c) + P(`M120 22C214 46 276 90 276 172L268 780H${low}C${low + 28} 520 112 240 ${inner} 34Z`, c);
/** Clothes in the creator's colour. `under` is what shows beneath it, `skin` the shaded neck. */
const OUTFITS = {
  cardigan: (c, skin) => { const u = lum(c) > 0.5 ? dark(c, 0.55) : light(c, 0.62); return { torso: () => tee(u, skin) + flap(c) + L("M-86 40C-108 240 -88 520 -62 780M86 40C108 240 88 520 62 780", dark(c, 0.3), 12) + [300, 420, 540].map((y) => C(84, y, 11, light(c, 0.7))).join(""), collar: () => L("M-84 26Q0 132 84 26", light(c, 0.7), 9) }; },
  hoodie: (c, skin) => ({ torso: () => tee(c, skin) + P("M-150 440Q0 410 150 440L190 700H-190Z", dark(c, 0.12)) + L("M-150 440Q0 410 150 440", dark(c, 0.28), 8),
    collar: () => P("M-150 30C-140 -40 -90 -50 -66 -34C-60 40 -30 70 0 78C30 70 60 40 66 -34C90 -50 140 -40 150 30C120 110 50 140 0 142C-50 140 -120 110 -150 30Z", dark(c, 0.13)) + L("M-40 118C-46 190 -34 240 -40 300M40 118C46 180 34 220 42 270", light(c, 0.8), 11) }),
  stripes: (c, skin) => ({ base: "#f6f1e8", cuff: c, torso: () => tee("#f6f1e8", skin) + `<clipPath id="tee"><path d="${BODY}"/></clipPath><g clip-path="url(#tee)">` + many(9, (i) => R(-300, 150 + i * 70, 600, 26, c)) + "</g>", collar: () => L("M-108 24Q0 116 108 24", c, 16) }),
  shirt: (c, skin) => ({ torso: () => tee("#f4f1ea", skin) + flap(c, 90, 40) + L("M-88 40C-110 240 -78 520 -40 780M88 40C110 240 78 520 40 780", dark(c, 0.25), 10) + R(120, 280, 110, 120, dark(c, 0.1), 10) + L("M120 306h110", light(c, 0.45), 5, 'stroke-dasharray="12 8"') + [300, 410, 520].map((y) => C(-78 + (y - 300) * 0.09, y, 9, light(c, 0.8))).join(""),
    collar: () => P("M-124 18L-96 -14C-84 60 -60 100 -52 120L-128 142C-150 100 -150 60 -124 18Z", light(c, 0.14)) + P("M124 18L96 -14C84 60 60 100 52 120L128 142C150 100 150 60 124 18Z", light(c, 0.14)) }),
  blazer: (c, skin) => { const u = lum(c) > 0.45 ? "#1d4f58" : "#f3ead9"; return { torso: () => tee(u, skin) + flap(c, 96, 88) + L("M-96 40C-114 240 -104 520 -88 780M96 40C114 240 104 520 88 780", dark(c, 0.28), 9) + [250, 370, 490].map((y) => C(-122, y, 9, light(c, 0.75))).join("") + R(140, 250, 96, 90, dark(c, 0.25), 14, 'opacity=".45"'),
    collar: () => P("M-128 20L-96 -8C-78 60 -40 92 -26 104L-98 132C-124 100 -134 60 -128 20Z", light(c, 0.16)) + P("M128 20L96 -8C78 60 40 92 26 104L98 132C124 100 134 60 128 20Z", light(c, 0.16)) + L("M-60 58Q0 128 60 58", "#ffe3a3", 6) + C(0, 96, 13, "#ffe3a3") }; },
  suit: (c, skin) => ({ cuff: "#ffffff", torso: ({ t }) => { const sway = Math.sin(t * 2.1) * 1.5; return P(BODY, c) + P("M-96 14L0 60L96 14L64 400L0 520L-64 400Z", "#ffffff") + G(`rotate(${n1(sway)} 0 60)`, P("M-34 66L34 66L24 116L-24 116Z", dark(A, 0.15)) + P("M-24 114H24L54 420L0 490L-54 420Z", A) + L("M-34 210L30 180M-40 300L38 262M-48 390L46 346", light(A, 0.4), 12))
      + P("M-100 14C-150 44 -180 60 -196 74L-150 190L-196 214L-30 560L-60 300Z", light(c, 0.1), `stroke="${dark(c, 0.3)}" stroke-width="7"`) + P("M100 14C150 44 180 60 196 74L150 190L196 214L30 560L60 300Z", light(c, 0.1), `stroke="${dark(c, 0.3)}" stroke-width="7"`) + P("M-216 272l70 -12l10 40h-86Z", "#fff"); },
    collar: () => P("M-104 -6L-64 -30L-8 66L-66 108Z", "#fff", `stroke="#d5d8e4" stroke-width="5"`) + P("M104 -6L64 -30L8 66L66 108Z", "#fff", `stroke="#d5d8e4" stroke-width="5"`) }),
  kurta: (c, skin) => { const g = lum(c) > 0.55 ? dark(c, 0.5) : "#f0c766"; return { torso: () => tee(c, skin) + R(-34, 84, 68, 380, dark(c, 0.1), 10) + L("M-34 100V462H34V100", g, 6) + [160, 240, 320, 400].map((y) => C(0, y, 10, g)).join("") + many(9, (i) => G(at(-176 + (i % 3) * 4, 250 + i * 60), P("M0 -14L10 0L0 14L-10 0Z", g, 'opacity=".55"')) + G(at(176 - (i % 3) * 4, 250 + i * 60), P("M0 -14L10 0L0 14L-10 0Z", g, 'opacity=".55"'))),
    collar: () => P("M-112 20L-92 -20Q-52 74 -14 92L-20 122Q-92 96 -112 20Z", dark(c, 0.14)) + P("M112 20L92 -20Q52 74 14 92L20 122Q92 96 112 20Z", dark(c, 0.14)) + L("M-92 -14Q-52 78 -12 96M92 -14Q52 78 12 96", g, 5) }; },
  sweater: (c, skin) => ({ torso: () => tee(c, skin) + [-130, 0, 130].map((x) => L(`M${x - 16} 150V780M${x + 16} 150V780`, dark(c, 0.14), 6) + many(9, (i) => L(`M${x - 14} ${190 + i * 66}q14 24 28 0`, dark(c, 0.16), 7))).join(""),
    collar: () => P("M-96 -34C-60 -2 60 -2 96 -34C116 10 120 50 112 74C60 118 -60 118 -112 74C-120 50 -116 10 -96 -34Z", light(c, 0.07)) + many(9, (i) => L(`M${-88 + i * 22} ${-20 + Math.sin(i / 8 * Math.PI) * 18}L${-96 + i * 24} ${66 + Math.sin(i / 8 * Math.PI) * 30}`, dark(c, 0.16), 5)) }),
};
/** Everything human.js needs to draw one member of the cast. */
function dressed(m) {
  const head = HEADS[m.character], c = m.color, o = OUTFITS[m.outfit](c, head.shade), top = o.base || c, scarf = lum(c) > 0.5 ? dark(c, 0.45) : light(c, 0.35);
  const own = (f) => f && ((x) => { SCARF = scarf; return f(x); });
  return { ...head, top, topDark: dark(top, 0.28), cuff: o.cuff || light(c, 0.22), long: true, torso: o.torso, collar: o.collar, hairBack: own(head.hairBack), hairFront: own(head.hairFront), scarf: own(head.scarf), accent: c };
}
