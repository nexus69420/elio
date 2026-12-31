/* The 3D cast for the pickers: one page and one canvas draw every card. A card asks for a picture of a character at a
   time and gets it back as an image, so any number of cards costs a single 3D context. */
const W = 520, H = 600, canvas = document.createElement("canvas"); canvas.width = W; canvas.height = H;
const r = new T.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true }); r.setSize(W, H, false);
r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap; r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 0.8;
const scene = new T.Scene(), camera = new T.PerspectiveCamera(24, W / H, 1, 60);
scene.environment = studioLight(r, { back: "#4a4f66", list: [["#fff0d8", 2.4, -6, 5, 6, 5, 5], ["#cfe0ff", 1.3, 7, 4, 2, 5, 8], ["#ffffff", 0.7, 0, 9, 0, 10, 10]] });
scene.add(new T.HemisphereLight("#ffffff", "#d8b8a0", 0.45)); lamp(scene, "#ffeacb", 52, [-5, 7, 9], [0, 1, 0], { shadow: true, angle: 0.5 });
const known = new Map(), act = { mouth: SAID, mood: [[0, "happy"]], gaze: [[0, "cam"]], gest: [[0, "side"], [0.5, "wave"], [2.2, "side"]], stress: [0.4, 1.3, 2.2], blink: [1.1, 2.9] };
const still = { mouth: [[0, "rest"]], mood: [[0, "happy"]], gaze: [[0, "cam"]], gest: [[0, "halfS"]], stress: [], blink: [] };
GESTURES.side = ["side", "side"]; GESTURES.wave = ["side", "wave"];
function rigFor(w) {
  const key = [w.character, w.outfit, w.color].join();
  if (!known.has(key)) {
    if (known.size > 40) { const [k, old] = known.entries().next().value; scene.remove(old.root); old.root.traverse((x) => x.geometry && x.geometry.dispose()); known.delete(k); } // someone trying every colour
    const o = dressed(w); if (o.creature) o.feet = true; const rig = person(scene, o); rig.seed = 1; rig.hipY = o.creature ? 0.2 : 0; rig.root.rotation.y = -0.22; rig.headPos = V(0, o.creature ? 1.5 : 2.2, 0); known.set(key, rig);
  }
  return known.get(key);
}
addEventListener("message", (e) => {
  const m = e.data || {}; if (!m.wear || !CAST[m.wear.character]) return;
  const rig = rigFor(m.wear), tall = !rig.o.creature, t = m.live ? m.t % 4 : 0;
  known.forEach((x) => { x.root.visible = x === rig; }); scene.background = new T.Color(blend(m.wear.color || "#e8a21f", "#ffffff", 0.7));
  camera.position.set(0, tall ? 2.3 : 1.7, tall ? 10.8 : 9.8); camera.lookAt(0, tall ? 1.8 : 1.42, 0); camera.updateMatrixWorld();
  still.gest[0][1] = tall ? "side" : "halfS"; perform(rig, m.live ? act : still, t, () => camera.position.clone(), 1.2); r.render(scene, camera);
  createImageBitmap(canvas).then((picture) => e.source.postMessage({ portrait: m.id, picture }, "*", [picture]));
});
parent.postMessage({ portrait: "ready" }, "*");
