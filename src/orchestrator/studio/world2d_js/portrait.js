// One member of the cast on their own, for the character picker: still, or chatting away in a loop.
let LOOK, tone;
const dress = (w) => { LOOK = dressed(w); tone = tint(w.color, "#ffffff", 0.62); };
dress(D.wear);
const draw = (t) => { const p = headMove(t, () => [0.12, -0.05, 2, 0, 0.04]); document.body.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="150 0 780 900" preserveAspectRatio="xMidYMin slice"><defs></defs>` + R(0, 0, W, H, tone) + C(540, 470, 400, "#ffffff", 'opacity=".35"') + G(at(540, 700, 1.02), human({ t, ...p, lag: p.yaw, m: D.live ? mouth(t) : MOUTHS.M, md: MOODS.happy, open: D.live ? blink(t, 3) : 1, gesture: gesture(t, () => "rest") }, LOOK)) + "</svg>"; };
draw(0);
let from = 0, on = false;
const loop = (now) => { if (!D.live) { on = false; draw(0); return; } from = from || now; draw((now - from) / 1000 % D.total); requestAnimationFrame(loop); };
const go = () => { if (D.live && !on) { on = true; from = 0; requestAnimationFrame(loop); } else if (!on) draw(0); };
go();
// the picker keeps one page per card and tells it what to wear
addEventListener("message", (e) => { const m = e.data || {}; if (m.wear && HEADS[m.wear.character] && OUTFITS[m.wear.outfit]) dress(m.wear); if ("live" in m) D.live = !!m.live; go(); });
