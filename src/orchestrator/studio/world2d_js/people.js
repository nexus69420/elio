// People talking to their own camera: one person, one room, nothing else. Stand-in footage for the talking-head looks.
const WHO = D.who, LOOK = dressed(D.wear), SEED = Object.keys(HEADS).indexOf(WHO);
// hands stay down most of the time; the chest is as high as they go
const PICK = (k) => { const n = (k + SEED) % 5; return n === 1 ? "open" : n === 3 ? "both" : "rest"; };
const AIM = (k) => { const q = rnd(k * 3 + SEED) - 0.5; return [q * 0.3, (rnd(k + SEED * 5) - 0.5) * 0.4, q * 5, -q * 0.3, 0.04]; };
frame = (t) => {
  const p = headMove(t, AIM), late = headMove(Math.max(t - 0.12, 0), AIM), md = mood(t);
  paint("w2front", svg(G(at(540 + drift(t * 0.4, 9 + SEED) * 9, 1094 + drift(t * 0.5, 4 + SEED) * 6, 1.5), human({ t, ...p, lag: late.yaw + (late.yaw - p.yaw) * 2, m: mouth(t), md: [md[0] * 0.6 + 0.42, md[1] * 0.6 + 0.12, clamp(md[2], -0.2, 1) * 0.6, Math.min(md[3], 0.96), Math.max(md[4], 0.15)], open: blink(t, 3 + SEED), gesture: gesture(t, PICK) }, LOOK))));
};
if (!D.screen) { paint("w2back", svg(ROOM[WHO]() + R(-60, -60, 1200, 2040, "#fff4e0", 0, 'opacity=".06"'), LIGHT[WHO])); document.getElementById("w2back").style.cssText = "filter:blur(7px);transform:scale(1.03)"; }
