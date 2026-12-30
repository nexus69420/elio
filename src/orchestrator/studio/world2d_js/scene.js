// One to three of the cast in one place: who is in shot, who they look at, and the board that shows what is being said.
const PLACE = PLACES[D.place], CREW = D.cast.map(dressed), N = CREW.length, INK = PLACE.board.ink;
const me = (k) => Math.min(D.shots[k].sp, N - 1);
const boardy = (s) => s.show === "image" || s.show === "list" || s.show === "stat";
// wide: everyone. side: one person beside the board. close: one person, nothing else
const FRAMES = [];
D.shots.forEach((s, k) => {
  const turn = k && me(k) !== me(k - 1);
  FRAMES.push(N > 1
    ? (k === 0 || boardy(s) && FRAMES[k - 1] !== "wide" || !turn && k % 4 === 3 ? "wide" : boardy(s) || s.show === "icon" && k % 2 ? "side" : "close")
    : k === 0 ? (s.show === "image" || s.show === "list" ? "wide" : "side") : s.show === "image" || s.show === "list" ? (s.first || k % 2 ? "wide" : "side") : s.show === "word" ? (k % 3 === 1 ? "side" : "close") : s.first && s.beat % 2 ? "wide" : k % 3 === 0 ? "close" : "side");
});
const SPOTS = [null, [540], [296, 784], [196, 540, 884]][N], GROUP = [0, 1, 0.86, 0.76][N], GROUP_Y = [0, 1330, 1262, 1232][N];
const right = (i) => N > 1 && i === N - 1; // the last person sits on the right and faces left
const CAM = (f, i) => f === "wide" ? { x: SPOTS[i], y: GROUP_Y, s: GROUP } : f === "side" ? { x: right(i) ? 688 : 392, y: 1262, s: 1.18 } : { x: right(i) ? 570 : N > 1 ? 510 : 540, y: 1216, s: 1.5 };
const TALK = ["explain", "open", "chest", "both", "count", "think"];
const PICK = (i) => (k) => {
  const s = D.shots[k], f = FRAMES[k];
  if (me(k) !== i) return s.mood === "wow" && k % 2 ? "chest" : k % 5 === 4 ? "think" : "rest";
  if (f === "wide" && N > 1) return s.mood === "worried" ? "both" : TALK[(k + i) % 4];
  if (f !== "close") return s.show === "stat" && k % 2 ? "count" : ["show", "reach"][k % 2];
  return { worried: "stop", curious: "shrug", wow: "wow", excited: "explain", happy: s.kind === "cta" ? "thumb" : "chest" }[s.mood] || TALK[(k + i * 2) % 6];
};
const AIM = (i) => (k) => {
  const f = FRAMES[k], q = right(i) ? -1 : 1;
  if (N > 1 && me(k) !== i) { const d = Math.sign(SPOTS[me(k)] - SPOTS[i]); return [d * 0.62, 0, d * 3, d * 0.8, 0]; } // listening: eyes on the speaker
  if (N > 1 && f === "wide") { const d = i === 0 ? 1 : i === N - 1 ? -1 : k % 2 ? 1 : -1; return [d * (k % 3 ? 0.4 : 0.1), -0.05, d * 3, d * (k % 3 ? 0.6 : 0.05), 0]; }
  if (f === "close") return N > 1 && k % 2 ? [q * 0.42, 0, q * 3, q * 0.5, 0.02] : [[0.12, -0.16, 0.02][k % 3], 0, [3, -3, 1][k % 3], 0, 0.05];
  if (f === "side") return [q * 0.5, -0.35, q * 4, q * 0.75, -0.55];
  return [[0.18, -0.2][k % 2], -0.35, [3, -2][k % 2], [0.3, -0.2][k % 2], -0.6];
};

/** One person at a moment. The listener's mouth stays shut; they blink, watch and nod along. */
function person(i, t, k, f) {
  const speaks = me(k) === i, aim = AIM(i), p = headMove(t, aim), late = headMove(Math.max(t - 0.12, 0), aim), md = mood(t);
  if (!speaks) { p.bob *= 0.25; p.pitch += Math.max(0, Math.sin(t * 2.6 + i * 2)) * 0.28 * (Math.sin(t * 0.9 + i) > 0.2 ? 1 : 0); }
  let hands = gesture(t, PICK(i), f === "close" ? 0.76 : f === "wide" && N > 1 ? 0.86 : 1);
  if (right(i)) hands = [hands[1], hands[0]]; // point with the arm nearest the board
  const c = CAM(f, i), s = D.shots[k], push = f === "wide" && N > 1 ? 1 : 1 + 0.045 * span(t, s.a, s.b) + (k ? 0.05 * (1 - outCubic((t - s.a) / 0.25)) : 0);
  return G(at(c.x, c.y + 40, c.s * push), human({ id: "c" + i, t: t + i * 1.3, ...p, lag: late.yaw + (late.yaw - p.yaw) * 2, m: speaks ? mouth(t) : MOUTHS.M, md: speaks ? md : [md[0] * 0.6 + 0.2, md[1] * 0.4, md[2] < 0 ? md[2] * 0.6 : 0.35, Math.min(md[3], 1.08), 0.12], open: blink(t, 2 + i * 5), gesture: hands }, CREW[i]));
}

const boxOf = (f, i) => f === "wide" ? { w: N > 1 ? 780 : 800, h: N > 1 ? 470 : 500, x: 540, y: N > 1 ? 420 : 440 } : { w: 560, h: 400, x: right(i) ? 376 : 704, y: 398 };
function board(t, k) {
  const s = D.shots[k], b = D.beats[s.beat], f = FRAMES[k], { w, h, x, y } = boxOf(f, me(k)), big = f === "wide", q0 = PLACE.board, dim = q0.dim, hi = inkOn(A), top = PLACE.header ? 34 : 0;
  const kept = k && FRAMES[k - 1] === f && me(k - 1) === me(k) && D.shots[k - 1].beat === s.beat && s.show === D.shots[k - 1].show, on = k && !kept ? spring(t - s.a - 0.04, 1.7, 7) : 1;
  let c = "";
  if (s.show === "list") {
    const rows = b.items.length, step = Math.min(116, (h - 60 - top * 2) / rows);
    c = b.items.map((it, i) => { const yy = top - (rows - 1) * step / 2 + i * step, hot = t >= it.at - 0.05, q = hot ? outBack((t - it.at + 0.05) / 0.3) : 1, now = hot && (i === rows - 1 || t < b.items[i + 1].at), ink = now ? hi : hot ? (lum(INK) > 0.5 ? "#17130f" : "#fff") : dim;
      return G(at(0, yy, hot ? 0.9 + 0.1 * q : 1), R(-w / 2 + 34, -step / 2 + 7, w - 68, step - 14, now ? A : hot ? INK : q0.row, 22) + (it.i ? icon(it.i, -w / 2 + 88, 0, 58, ink, 2.2) : T(String(i + 1), -w / 2 + 88, 18, 50, ink)) + T(it.t, -w / 2 + 138, 17, 50, ink, { anchor: "start", max: w - 215 })); }).join("");
  } else if (s.show === "stat") {
    const num = parseFloat(s.stat.replace(/,/g, "").replace(/^[^\d]*/, "")), q = k ? outCubic(span(t, s.a, Math.max(s.at + 0.15, s.a + 0.5))) : 1, shown = isNaN(num) ? s.stat : s.stat.replace(/[\d,.]*\d/, (num * q).toFixed(/\.\d/.test(s.stat) ? 1 : 0).replace(/\B(?=(\d{3})+$)/g, num > 9999 || s.stat.includes(",") ? "," : ""));
    const year = /^(1[5-9]|20)\d\d$/.test(s.stat);
    c = year ? "" : many(7, (i) => { const bh = (24 + i * i * (big ? 2.6 : 2)) * (k ? outBack(span(t, s.a + i * 0.05, s.a + 0.4 + i * 0.05)) : 1); return R(-w / 2 + 40 + i * ((w - 80) / 7), h / 2 - 34 - bh, (w - 80) / 7 - 12, bh, i === 6 ? A : q0.row, 8); }) + T(year ? s.stat : shown, 0, (big ? 40 : 34) + top - (year ? 0 : big ? 26 : 30), big ? 240 : 190, INK, { max: w - 80, weight: 900 });
  } else if (s.show === "cta") c = R(-w / 2 + 40, top - 72, w - 80, 128, "#fff", 64, `stroke="${lum(INK) > 0.5 ? "#17130f" : INK}" stroke-width="7"`) + C(-w / 2 + 104, top - 8, 42, A) + T(brief(s.key, 16), 20, top + 14, 66, lum(INK) > 0.5 ? "#17130f" : INK, { max: w - 230 });
  else if (s.show === "icon" && s.icon) { const z = (big ? 250 : 210) - top; c = C(0, top - 44, z * 0.66 * (k && !kept ? outBack(span(t, s.a, s.a + 0.35)) : 1), A) + icon(s.icon, 0, top - 44, z * 0.86, hi, 2, k && !kept ? outCubic(span(t, s.a + 0.1, s.a + 0.6)) : 1) + T(s.key, 0, h / 2 - 38, big ? 74 : 64, INK, { max: w - 70 }); }
  else c = wrap(s.key, 0, top, big ? 150 : 120, INK, w - 80, 2);
  const drop = PLACE.hang ? y - 1000 * (1 - clamp(on, 0, 1.2)) * 0.6 : y, sc = PLACE.hang ? 1 : Math.max(on, 0.02);
  return G(at(x, drop, sc, (1 - on) * (PLACE.hang ? 14 : -10) + Math.sin(t * 1.3) * 0.7), (PLACE.hang ? L(`M${-w * 0.32} ${-h / 2}V-900M${w * 0.32} ${-h / 2}V-900`, "#0a1826", 8) : "") + R(-w / 2 + 14, -h / 2 + 20, w, h, "#120c08", 34, 'opacity=".28"') + R(-w / 2, -h / 2, w, h, "url(#board)", 34)
    + (PLACE.header ? P(`M${-w / 2} ${-h / 2 + 78}v-44q0 -34 34 -34H${w / 2 - 34}q34 0 34 34v44Z`, A) + T(brief(b.kicker || b.head, 24).toUpperCase(), 0, -h / 2 + 56, 40, hi, { max: w - 70 }) : R(-w / 2 + 10, -h / 2 + 10, w - 20, h - 20, "none", 26, `stroke="${A}" stroke-width="5" opacity=".6"`)) + c);
}

const LIGHTS = PLACE.defs || LIGHT[PLACE.room];
paint("w2back", svg(PLACE.back(), LIGHTS));
const FRONT = lin("wood", [[0, PLACE.wood[0]], [1, PLACE.wood[1]]]) + lin("board", [[0, PLACE.board.paper[0]], [1, PLACE.board.paper[1]]]) + rad("vig", [[0.55, "#050b14", 0], [1, "#050b14", PLACE.night]]);
const backEl = document.getElementById("w2back");
frame = (t) => {
  const k = shotAt(t), s = D.shots[k], f = FRAMES[k], i = me(k), zoom = (f === "close" ? 1.32 : f === "side" ? 1.14 : 1.03) * (1 + 0.018 * span(t, s.a, s.b)), bx = f === "wide" ? 0 : right(i) ? -56 : 56;
  backEl.style.cssText = `transform-origin:540px 900px;transform:translateX(${bx * (f === "close" ? 1.4 : 0.7)}px) scale(${zoom.toFixed(4)});${PLACE.blur ? `filter:blur(${f === "wide" ? PLACE.blur * 0.5 : PLACE.blur}px)` : ""}`;
  const who = f === "wide" ? CREW.map((_, j) => person(j, t, k, f)).join("") : person(i, t, k, f);
  const sticker = f === "close" && s.icon ? (() => { const q = k ? spring(t - s.at + 0.1, 2.2, 8) : 1, x = right(i) ? 196 : 884; return q > 0 ? G(at(x, 360, q, 10 + Math.sin(t * 2) * 3), C(6, 10, 118, "#120c08", 'opacity=".3"') + C(0, 0, 118, PLACE.board.paper[0]) + C(0, 0, 100, A) + icon(s.icon, 0, 0, 122, inkOn(A), 2.1)) : ""; })() : "";
  const tag = N > 1 ? (() => { const called = D.cast[i].name, w = wide(called, 40, 800) + 56, x = CAM(f, i).x, c = CREW[i].accent; return R(x - w / 2, 1306, w, 60, c, 30, 'stroke="#fff" stroke-width="5"') + T(called, x, 1350, 40, inkOn(c)); })() : "";
  paint("w2front", svg((PLACE.night ? R(0, 0, W, H, "url(#vig)") : "") + (f === "close" || s.show === "image" ? "" : board(t, k)) + who + PLACE.front(t, k) + sticker + tag, FRONT));
  photo(t, (q) => { const b = f === "close" ? { w: 400, h: 400, x: right(i) ? 236 : 844, y: 340 } : boxOf(f, i); return { x: b.x - b.w / 2, y: b.y - b.h / 2, w: b.w, h: b.h, r: 30, s: q, css: `border:14px solid ${PLACE.board.paper[0]};box-shadow:0 18px 40px #0006;` }; });
  const o = PLACE.cap;
  caption(t, 1500, 92, (w, now) => [now ? `color:${inkOn(A)};background:${A};border-radius:20px;padding:2px 20px;margin:4px -8px;transform:rotate(-2deg)` : `color:#fff;text-shadow:0 5px 0 ${o},0 0 24px ${o},3px 3px 0 ${o},-3px 3px 0 ${o},-3px -3px 0 ${o},3px -3px 0 ${o}`, w]);
};
