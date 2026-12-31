// The cast filmed for an editing style: whoever is talking, close up, in the chosen place. Nothing else is in shot, so
// the style has room. `D.matte` draws the same take as a white shape on black, which cuts them out of the background.
const PLACE = PLACES[D.place], CREW = D.cast.map(dressed), me = (k) => Math.min(D.shots[k].sp, CREW.length - 1);
// hands stay down most of the time; the chest is as high as they go
const PICK = (i) => (k) => { const n = (k + i) % 5; return me(k) !== i ? "rest" : n === 1 ? "open" : n === 3 ? "both" : "rest"; };
const AIM = (i) => (k) => { const q = rnd(k * 3 + i) - 0.5; return [q * 0.3, (rnd(k + i * 5) - 0.5) * 0.4, q * 5, -q * 0.3, 0.04]; };
frame = (t) => {
  const i = me(shotAt(t)), p = headMove(t, AIM(i)), late = headMove(Math.max(t - 0.12, 0), AIM(i)), md = mood(t);
  paint("w2front", svg(G(at(540 + drift(t * 0.4, 9 + i) * 9, 1094 + drift(t * 0.5, 4 + i) * 6, 1.5), human({ id: "c" + i, t: t + i * 1.3, ...p, lag: late.yaw + (late.yaw - p.yaw) * 2, m: mouth(t), md: [md[0] * 0.8 + 0.2, md[1] * 0.8 + 0.06, clamp(md[2], -0.5, 1) * 0.8, Math.min(md[3], 1), Math.max(md[4], 0.15)], open: blink(t, 3 + i), gesture: gesture(t, PICK(i)) }, CREW[i]))));
  if (!D.matte) document.getElementById("w2back").style.transform = `translateX(${CREW.length > 1 ? (i - (CREW.length - 1) / 2) * -60 : 0}px) scale(1.12)`; // each person has their own side of the room
};
if (D.matte) document.getElementById("w2front").style.filter = "brightness(0) invert(1)";
else { paint("w2back", svg(PLACE.back(), PLACE.defs || LIGHT[PLACE.room])); document.getElementById("w2back").style.filter = "blur(7px)"; }
