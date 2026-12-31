/* Runs one world: the in-world screen, then a draw(t) that depends on t and nothing else. */
const INKS = {
  "night-desk": { bg: ["#24337e", "#3a2f86"], ink: "#f4f1ff", dim: "#93a0d8", card: "#ffffff14", good: "#58e0a4" },
  "desk-pet": { bg: ["#22403f", "#2f5f58"], ink: "#fff8ea", dim: "#a9cbc0", card: "#ffffff1a", good: "#7be0a4" },
  "ink-room": { bg: ["#fffaf0", "#fff0d6"], ink: "#2b1f2e", dim: "#9a7f74", card: "#2b1f2e12", good: "#2f9e6e" },
  "block-town": { bg: ["#29406b", "#1f3157"], ink: "#fff6e4", dim: "#a9c0e8", card: "#ffffff1c", good: "#7be08f" },
  dilemma: { bg: ["#fdf6ea", "#f6e6cf"], ink: "#2a1d2b", dim: "#94807a", card: "#2a1d2b10", good: "#2f9e6e" },
};
const BLANK = { headline: "", highlight: "", items: [], stat: "", kicker: "", icon: "", settle: 0 };
const paths = {};
function iconShapes(markup) { // the icon's lines as canvas paths, so nothing has to load
  if (paths[markup]) return paths[markup];
  const doc = new DOMParser().parseFromString(`<svg xmlns="http://www.w3.org/2000/svg">${markup}</svg>`, "image/svg+xml"), n = (e, a) => +(e.getAttribute(a) || 0);
  return (paths[markup] = [...doc.documentElement.children].map((e) => {
    const p = new Path2D(e.tagName === "path" ? e.getAttribute("d") : undefined);
    if (e.tagName === "circle") p.arc(n(e, "cx"), n(e, "cy"), n(e, "r"), 0, 7);
    if (e.tagName === "ellipse") p.ellipse(n(e, "cx"), n(e, "cy"), n(e, "rx"), n(e, "ry"), 0, 0, 7);
    if (e.tagName === "rect") p.roundRect(n(e, "x"), n(e, "y"), n(e, "width"), n(e, "height"), n(e, "rx"));
    if (e.tagName === "line") { p.moveTo(n(e, "x1"), n(e, "y1")); p.lineTo(n(e, "x2"), n(e, "y2")); }
    if (e.tagName.startsWith("poly")) { (e.getAttribute("points").match(/-?[\d.]+/g) || []).forEach((v, i, all) => i % 2 === 0 && p[i ? "lineTo" : "moveTo"](+v, +all[i + 1])); if (e.tagName === "polygon") p.closePath(); }
    return p;
  }));
}
function icon(g, markup, x, y, size, color, width = 2) {
  g.save(); g.translate(x, y); g.scale(size / 24, size / 24); g.strokeStyle = color; g.lineWidth = width; g.lineCap = g.lineJoin = "round"; iconShapes(markup).forEach((p) => g.stroke(p)); g.restore();
}
function wrap(g, text, width, size, lines, weight = 800, least = 40) { // the biggest type that fits
  for (; ; size -= 4) {
    g.font = `${weight} ${size}px ${FONT}`; const rows = []; let row = "";
    for (const w of text.split(" ")) { const next = row ? row + " " + w : w; if (row && g.measureText(next).width > width) { rows.push(row); row = w; } else row = next; }
    rows.push(row); if ((rows.length <= lines && rows.every((r) => g.measureText(r).width <= width)) || size <= least) return { rows: rows.slice(0, lines), size };
  }
}
function boardAt(c, b, u, D, media) { // u: seconds since the beat began
  const { g, w, h } = c, k = INKS[D.world], pad = w * 0.075, bare = (s) => s.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, "");
  const bg = g.createLinearGradient(0, 0, 0, h); bg.addColorStop(0, k.bg[0]); bg.addColorStop(1, k.bg[1]); g.globalAlpha = 1; g.fillStyle = bg; g.fillRect(0, 0, w, h); g.textBaseline = "alphabetic"; g.textAlign = "left";
  const show = (from, f) => { const q = b.first ? 1 : over((u - from) / 0.34, 1.2); if (q <= 0.01) return; g.save(); g.globalAlpha = clamp(q * 1.6); g.translate(0, (1 - q) * 46); f(q); g.restore(); };
  const head = (x, y, width, size, lines, align = "left") => {
    const r = wrap(g, b.headline, width, size, lines), hot = b.highlight.split(" ").map(bare); g.textAlign = "left";
    r.rows.forEach((row, i) => { let px = align === "center" ? x + (width - g.measureText(row).width) / 2 : x; for (const word of row.split(" ")) { const m = bare(word); g.fillStyle = m && hot.includes(m) ? D.hot : k.ink; g.fillText(word, px, y + r.size * (0.82 + i * 1.12)); px += g.measureText(word + " ").width; } });
    return y + r.rows.length * r.size * 1.12;
  };
  if (media) {
    const mw = media.videoWidth || media.naturalWidth, mh = media.videoHeight || media.naturalHeight, z = Math.max(w / mw, h / mh) * (1.02 + 0.05 * clamp(u / 4)); g.drawImage(media, (w - mw * z) / 2, (h - mh * z) / 2, mw * z, mh * z);
    if (b.titled && h <= w * 1.2) { const s = g.createLinearGradient(0, h * 0.55, 0, h); s.addColorStop(0, "#0000"); s.addColorStop(1, "#000d"); g.fillStyle = s; g.fillRect(0, h * 0.5, w, h * 0.5); const keep = k.ink; k.ink = "#fff"; const r = wrap(g, b.headline, w - pad * 2, w * 0.085, 2); head(pad, h - pad - r.rows.length * r.size * 1.12, w - pad * 2, r.size, 2); k.ink = keep; }
    return;
  }
  let y = pad * 1.05; const tall = h > w * 1.2;
  if (b.kicker) show(0, () => { g.font = `700 ${w * 0.042}px ${FONT}`; const tw = g.measureText(b.kicker).width; g.fillStyle = D.hot; rr(g, pad, y, tw + w * 0.05, w * 0.072, w * 0.036); g.fill(); g.fillStyle = "#1a1420"; g.fillText(b.kicker, pad + w * 0.025, y + w * 0.051); });
  if (b.kicker) y += w * 0.12;
  if (b.stat) {
    const m = b.stat.match(/^(\D*)([\d.,]+)(.*)$/), q = b.first ? 1 : smooth(u / 0.8); let text = b.stat;
    if (m && q < 1) { const v = parseFloat(m[2].replace(/,/g, "")), d = (m[2].split(".")[1] || "").length, s = (v * q).toFixed(d); text = m[1] + (m[2].includes(",") ? Number(s).toLocaleString(/^\d{1,2}(,\d\d)+,\d{3}$/.test(m[2]) ? "en-IN" : "en-US") : s) + m[3]; }
    show(0, () => { const r = wrap(g, b.stat, w - pad * 2, w * (tall ? 0.34 : 0.33), 1, 900); g.fillStyle = D.hot; g.textAlign = "center"; g.fillText(text, w / 2, y + r.size * 0.86); g.textAlign = "left"; y += r.size * 1.05; });
    show(0.18, () => { g.fillStyle = k.card; rr(g, pad, y, w - pad * 2, w * 0.035, w * 0.02); g.fill(); g.fillStyle = D.hot; rr(g, pad, y, (w - pad * 2) * Math.max(0.03, 0.82 * q), w * 0.035, w * 0.02); g.fill(); }); y += w * 0.085;
    if (b.headline) show(0.25, () => head(pad, y, w - pad * 2, w * 0.095, Math.max(1, Math.floor((h - y - pad * 0.6) / (w * 0.1))), "center"));
    return;
  }
  if (b.items.length) {
    if (b.headline) { show(0, () => head(pad, y, w - pad * 2, w * 0.092, 2)); y += wrap(g, b.headline, w - pad * 2, w * 0.092, 2).rows.length * w * 0.1 + w * 0.035; }
    const n = b.items.length, rh = Math.min((h - y - pad * 0.7) / n, w * 0.17);
    b.items.forEach(([label, from, mark], i) => { const yy = y + i * rh; show(from, () => {
      g.fillStyle = k.card; rr(g, pad, yy, w - pad * 2, rh * 0.84, rh * 0.2); g.fill(); const s = rh * 0.5; if (mark) icon(g, mark, pad + rh * 0.2, yy + rh * 0.17, s, D.hot, 2.3); else { g.fillStyle = D.hot; g.beginPath(); g.arc(pad + rh * 0.45, yy + rh * 0.42, s * 0.5, 0, 7); g.fill(); g.fillStyle = "#1a1420"; g.textAlign = "center"; g.font = `900 ${s * 0.7}px ${FONT}`; g.fillText(String(i + 1), pad + rh * 0.45, yy + rh * 0.42 + s * 0.25); g.textAlign = "left"; }
      const r = wrap(g, label, w - pad * 2 - rh * 1.7, rh * 0.42, 1, 700, 24); g.fillStyle = k.ink; g.fillText(r.rows[0], pad + rh * 0.95, yy + rh * 0.42 + r.size * 0.35); const t = clamp((u - from - 0.3) / 0.2); if (t > 0 || b.first) { g.strokeStyle = k.good; g.lineWidth = rh * 0.075; g.lineCap = g.lineJoin = "round"; const x = w - pad - rh * 0.62, o = b.first ? 1 : t; g.beginPath(); g.moveTo(x, yy + rh * 0.43); g.lineTo(x + rh * 0.12, yy + rh * 0.55); if (o > 0.4) g.lineTo(x + rh * (0.12 + 0.24 * o), yy + rh * (0.55 - 0.28 * o)); g.stroke(); }
    }); }); return;
  }
  const room = h - y - pad * 0.7, mark = b.headline.split(" ").length < 7 || tall ? b.icon : "", big = mark ? Math.min(room * 0.42, w * 0.34) : 0;
  if (mark) show(0, (q) => { const cx = w / 2, cy = y + big / 2; g.fillStyle = k.card; g.beginPath(); g.arc(cx, cy, big * 0.56 * q, 0, 7); g.fill(); icon(g, mark, cx - big * 0.31, cy - big * 0.31, big * 0.62, D.hot, 1.9); });
  if (b.headline) show(0.1, () => { const lines = tall ? 4 : mark ? 2 : 4, width = w - pad * 2, top = y + (big ? big + w * 0.05 : 0), r = wrap(g, b.headline, width, Math.min(w * (mark ? 0.125 : 0.16), (h - top - pad * 0.6) / lines / 1.12), lines), used = r.rows.length * r.size * 1.12; head(pad, top + Math.max(0, (h - pad * 0.6 - top - used) / 2), width, r.size, lines, "center"); });
}

/** Filming for an editing style: one person close up. The matte is the same take as a white shape on black. */
function filmed(S, D) {
  if (S.panel) S.panel.g.visible = false;
  if (S.laptop) S.laptop.visible = false; // from this close it hides the mouth of whoever sits behind it
  if (D.film !== "matte") return;
  const { scene } = S, flat = (c) => new T.MeshBasicMaterial({ color: c, side: T.DoubleSide, fog: false }), white = flat("#fff"), black = flat("#000"), roots = S.actors.map((a) => a.root);
  scene.background = new T.Color("#000"); scene.fog = null;
  const paint = (o, m) => o.traverse((x) => { if (x.isMesh) { if (m === black && x.material.transparent) x.visible = false; else x.material = m; } }); // what stands in front of them still hides them
  scene.children.forEach((c) => paint(c, roots.includes(c) ? white : black));
}
function closeUp(a, p) { // the same place in the frame for everyone, however big their head is
  const o = a.o, k = a.root.scale.y, tall = (o.creature ? 1.5 : o.head.h * 1.42) * k, f = a.headPos, far = tall * 7.4, turn = a.root.rotation.y * 0.5;
  return [V(f.x + Math.sin(turn) * far, f.y + tall * 0.1, f.z + Math.cos(turn) * far), V(f.x, f.y - tall * 0.42, f.z), 30, far, 0.9];
}

function play(D, tl) {
  const W = WORLDS[D.world], canvas = document.getElementById("w3"); Object.assign(LOOK, W.look); inkLine.uniforms.w.value = LOOK.line || 0;
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(30, canvas.width / canvas.height, 1, 180), eye = lens(canvas, scene, camera, D.film === "matte" ? { ...W.lens, glow: 0, dark: 0 } : W.lens), S = { scene, camera, r: eye.r };
  if (!D.acts.length) return; W.build(S, D);
  if (D.film) filmed(S, D);
  S.actors.forEach((a, i) => { a.seed = i * 1.7 + 0.6; const o = a.o; a.headPos = a.root.position.clone(); a.headPos.y += a.root.scale.y * ((a.hipY || 0) + (o.creature ? o.creature.lift : o.chest.h + 0.04) + (o.block ? 0.85 : o.creature ? 0.3 : o.head.h * 0.86)); });
  const toward = (rig, point, most) => { // cheat towards the lens, as stage actors do, so faces stay readable
    const h = rig.headPos, d = point.clone().sub(h), c = camera.position.clone().sub(h), a = Math.atan2(c.x, c.z), y = a + clamp(Math.atan2(d.x, d.z) - a, -most, most), r = Math.max(Math.hypot(d.x, d.z), 1.5); return h.clone().add(V(Math.sin(y) * r, d.y, Math.cos(y) * r));
  };
  const aim = (n, rig) => {
    if (n === "cam") return camera.position.clone(); if (n === "ahead") return rig.headPos.clone().add(V(Math.sin(rig.root.rotation.y) * 9, 0, Math.cos(rig.root.rotation.y) * 9));
    if (n[0] === "a" && S.actors[n[1]]) return toward(rig, S.actors[n[1]].headPos, 0.78); if (n[0] === "p" && S.props && S.props[n.slice(1)]) { const p = S.props[n.slice(1)]; return toward(rig, V(p.x, p.y + 0.9, p.z), 0.8); }
    const p = W.aim[n]; return p ? toward(rig, V(...p), 0.95) : camera.position.clone();
  };
  const find = (list, t) => { let i = 0; while (i + 1 < list.length && list[i + 1].s <= t + 1e-4) i++; return list[i]; };
  const media = D.beats.map((b) => {
    if (!b.image) return null; const video = b.imageKind === "video", el = video ? document.createElement("video") : new Image(), m = { el, ok: false, video }; el.crossOrigin = "anonymous"; if (video) { el.muted = true; el.preload = "auto"; el.playsInline = true; }
    m.ready = new Promise((done) => { const good = () => { const c = document.createElement("canvas"); c.width = c.height = 2; try { const g = c.getContext("2d"); g.drawImage(el, 0, 0, 2, 2); g.getImageData(0, 0, 1, 1); m.ok = true; } catch (e) { /* not allowed on a canvas: keep the drawn card */ } done(); }; el.addEventListener(video ? "loadeddata" : "load", good, { once: true }); el.addEventListener("error", () => done(), { once: true }); setTimeout(done, 8000); });
    el.src = b.image; return m;
  });
  const toFrame = (m, u) => new Promise((done) => { const at = Math.min(Math.max(u, 0), Math.max(0, (m.el.duration || 0) - 0.05)); if (Math.abs(m.el.currentTime - at) < 0.001) return done(); m.el.addEventListener("seeked", () => done(), { once: true }); setTimeout(done, 1500); m.el.currentTime = at; });
  let last = -1, board = "", dirty = true;
  function draw(t) {
    t = clamp(t, 0, D.total); if (Math.abs(t - last) < 1e-5 && !dirty) return; last = t;
    const shot = find(D.shots, t), beat = find(D.beats, t), n = D.beats.indexOf(beat), p = clamp((t - shot.s) / Math.max(shot.e - shot.s, 0.1)), face = (i) => S.actors[Math.min(i || 0, S.actors.length - 1)].headPos;
    const [pos, to, fov, focus, soft] = D.film ? closeUp(S.actors[shot.who || 0], p) : W.shot(S, shot, smooth(p) * 0.4 + p * 0.6, face, t, D); const hand = pos.distanceTo(to) * 0.0016;
    camera.position.set(pos.x + sway(t * 0.7, 3) * hand, pos.y + sway(t * 0.8, 9) * hand, pos.z); camera.up.set(0, 1, 0); camera.fov = fov; camera.updateProjectionMatrix(); camera.lookAt(to.x + sway(t * 0.6, 5) * hand, to.y + sway(t * 0.9, 2) * hand, to.z); camera.updateMatrixWorld();
    W.tick && W.tick(S, t, D, shot, beat, aim);
    if (D.film) S.actors.forEach((a, i) => { a.root.visible = i === (shot.who || 0); });
    S.actors.forEach((a, i) => { perform(a, D.acts[i], t, aim, W.snap || 1); a.legs && stepLegs(a, null); });
    const u = t - beat.s, hush = D.film || W.reads && !W.reads.includes(shot.cam), m = media[n], ok = !hush && m && m.ok, // a close shot would only show half the words
      key = n + ":" + (ok ? (m.video ? u.toFixed(3) : Math.min(u, 4).toFixed(2)) : Math.min(u, beat.board.settle).toFixed(3)) + ok + hush;
    if (key !== board || dirty) { boardAt(S.panel.c, hush ? BLANK : beat.board, u, D, ok ? m.el : null); S.panel.c.map.needsUpdate = true; board = key; }
    dirty = false; eye.draw(focus, soft);
  }
  const ready = Promise.all([document.fonts ? document.fonts.load(`800 60px ${FONT}`, "Aa अक ₹").catch(() => 0) : 0, ...media.map((m) => m && m.ready)]).then(() => { dirty = true; draw(Math.max(last, 0)); });
  window.addEventListener("hf-seek", (e) => { // the renderer waits for this before it takes the frame
    const t = e.detail.time, b = find(D.beats, t), m = media[D.beats.indexOf(b)];
    draw(t); if (e.detail.waitUntil) e.detail.waitUntil(ready.then(() => (m && m.ok && m.video ? toFrame(m, clipTime(b, m, t)).then(() => { dirty = true; }) : 0)).then(() => draw(t)));
  });
  function clipTime(b, m, t) { const from = b.from || 0, left = (m.el.duration || 1e9) - from - 0.05; return from + (left > 0.2 ? (t - b.s) % left : 0); }  // starts where the creator said, and again when it runs out
  tl.to({ k: 0 }, { k: 1, duration: D.total, ease: "none", onUpdate: () => { const t = tl.time(), b = find(D.beats, t), m = media[D.beats.indexOf(b)]; if (m && m.ok && m.video && !window.__hfThreeTime) toFrame(m, clipTime(b, m, t)).then(() => { dirty = true; if (tl.paused()) draw(tl.time()); }); draw(t); } }, 0);
  draw(0);
}
