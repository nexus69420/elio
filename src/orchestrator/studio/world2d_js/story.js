// What the characters do and where they do it, read from the words of each shot.
const ACTS = [
  ["sleep", /\b(sleep|slept|asleep|bed|dream|dreamt|night's|tired|yawn|nap|so gaya|neend|sapna)\b|सो(?!च)|नींद|सपना|थक/i],
  ["run", /\b(run|ran|runs|running|race|raced|rush|rushed|hurry|chase|chased|late|escape|fast|faster|quick|quickly|bhaag|bhaga|daud)\b|भाग|दौड़|जल्दी/i],
  ["fall", /\b(fell|fall|falls|fail|failed|lost|lose|broke|broken|cry|cried|sad|gave up|give up|wrong|worst|died|gir|toot|haar|dukh)\b|गिर|टूट|हार|दुख|रोया|रोने|रोता|रोती/i],
  ["cheer", /\b(win|won|wins|celebrate|happy|finally|success|worked|best|amazing|yes|laughed|smiled|love|great|jeet|khush|mast)\b|जीत|खुश|सफल/i],
  ["argue", /\b(no|stop|never|angry|shout|shouted|fight|argue|refused|don't|dont|laughed at|nahi|mat|gussa)\b|नहीं|(?<![\u0900-\u097F])मत(?![\u0900-\u097F])|गुस्सा/i],
  ["push", /\b(push|pushed|pull|pulled|heavy|hard|build|built|dig|move|moved|stone|rock|carry|carried|lift|mehnat)\b|मेहनत|धक्का|पत्थर/i],
  ["phone", /\b(phone|scroll|scrolling|call|called|app|video|post|reel|message|text|mobile)\b|फोन|फ़ोन|मोबाइल/i],
  ["work", /\b(work|works|working|computer|laptop|office|write|wrote|code|type|study|studied|learn|read|book|desk|plan|kaam|padh|kitab)\b|काम|पढ़|किताब|लिख/i],
  ["think", /\b(think|thought|why|how|what if|idea|wonder|maybe|remember|know|question|decide|soch|kyun|kaise)\b|सोच|क्यों|कैसे|पता/i],
  ["show", /\b(look|see|here|this|find|found|show|point|every|dekho|dekh)\b|देख|यह|ये/i],
  ["walk", /\b(walk|walked|go|goes|went|going|came|come|way|road|street|village|every day|day|morning|step|steps|travel|chal|gaya|roz)\b|चल|गया|रोज|रास्त|गाँव/i],
];
const PLACES = [
  ["night", /\b(night|midnight|moon|star|stars|dark|sleep|slept|dream|bed|raat|neend)\b|रात|चाँद|नींद/i],
  ["sea", /\b(sea|ocean|beach|boat|ship|water|river|fish|swim|island|samundar|nadi|paani)\b|समुद्र|नदी|पानी|नाव/i],
  ["forest", /\b(forest|jungle|tree|trees|lion|tiger|bird|animal|wood|seed|plant|leaf|garden|jungle|ped)\b|जंगल|पेड़|शेर|बीज/i],
  ["office", /\b(office|boss|work|job|meeting|computer|laptop|client|company|business|startup|naukri|kaam)\b|ऑफिस|नौकरी|काम/i],
  ["village", /\b(village|farmer|farm|field|hill|mountain|king|donkey|well|gaon|kisan|raja)\b|गाँव|गांव|किसान|राजा|पहाड़/i],
  ["city", /\b(city|street|road|shop|market|car|bus|money|sell|buy|people|town|train|sheher|bazaar)\b|शहर|बाज़ार|सड़क|लोग/i],
  ["room", /\b(home|house|room|kitchen|bed|sofa|table|phone|door|family|mother|father|school|ghar|maa)\b|घर|कमरा|माँ|फोन|स्कूल/i],
];
const HERE = (() => {
  const all = D.shots.map((s) => s.text).join(" "), base = (PLACES.find(([, re]) => re.test(all)) || ["city"])[0], other = { night: "city", sea: "village", forest: "village", office: "city", village: "room", city: "room", room: "city" };
  let now = base, stay = 0;
  return D.shots.map((s, k) => { const hit = PLACES.find(([, re]) => re.test(s.text)); if (s.first) { stay++; if (hit) { if (hit[0] !== now) stay = 0; now = hit[0]; } else if (stay > 1) { now = now === base ? other[base] : base; stay = 0; } } return now; });
})();
const DOES = D.shots.map((s, k) => { const hit = ACTS.find(([, re]) => re.test(s.text)); let a = hit ? hit[0] : s.kind === "cta" ? "wave" : ["walk", "show", "think", "walk", "hold"][k % 5]; if (s.kind === "cta") a = "wave"; if (a === "hold" && !s.icon) a = "show"; return a; });
for (let k = 1; k < DOES.length; k++) if (DOES[k] === DOES[k - 1] && ["walk", "think", "show", "argue"].includes(DOES[k])) DOES[k] = D.shots[k].icon ? "hold" : DOES[k] === "show" ? "think" : "show";
const PAIR = D.shots.map((s, k) => s.sp > 0 || DOES[k] === "argue" || /\b(friend|friends|boss|people|they|them|we|together|mother|father|wife|brother|everyone|neighbour|neighbours|log|dost|sab)\b|लोग|दोस्त|सब|माँ/i.test(s.text));

/** Joint angles in degrees: 0 hangs down, positive swings forward. Limbs are [upper, lower]. */
function pose(act, t, seed = 0) {
  const s = Math.sin, sway = s(t * 2.2 + seed) * 2.5, q = punch(t) * 14, walk = (w, big, lean) => { const p = t * w + seed, leg = (f) => [big * s(f), big * s(f) - 10 - big * 1.5 * Math.max(0, Math.cos(f))]; return { lean, head: s(p * 2) * 2, lL: leg(p), lR: leg(p + Math.PI), aL: [-big * 0.95 * s(p), -big * 0.95 * s(p) + 24 + lean], aR: [big * 0.95 * s(p), big * 0.95 * s(p) + 24 + lean] }; };
  const stand = { lean: sway, head: sway * -1.4, lL: [-7, -7], lR: [7, 7], aL: [-14 + sway, -4 + sway], aR: [14 - sway, 26 - sway] };
  switch (act) {
    case "walk": return walk(8.2, 27, 4);
    case "run": return { ...walk(14, 44, 15), hop: Math.abs(s(t * 14 + seed)) * 26 };
    case "push": { const w = walk(6, 22, 24); return { ...w, aL: [66, 84 + q], aR: [74, 88 + q] }; }
    case "sleep": return { lean: 7 + s(t * 1.6) * 3, head: 26 + s(t * 1.6) * 5, lL: [-5, -5], lR: [6, 6], aL: [2, 2], aR: [8, 10] };
    case "fall": return { lean: 17 + s(t * 2) * 2, head: 22 + s(t * 3) * 3, lL: [16, -18], lR: [28, -14], aL: [8 + sway * 2, 4], aR: [24 + sway * 2, 16] };
    case "sad": return { lean: -5 + s(t * 2), head: 15 + s(t * 3) * 3, lL: [-6, -6], lR: [7, 7], aL: [-6 + sway, 2], aR: [6 + sway, 12] };
    case "cheer": { const h = Math.abs(s(t * 7)); return { lean: s(t * 7) * 5, head: -8, lL: [-16 - h * 10, -16 + h * 26], lR: [16 + h * 10, 16 - h * 40], aL: [-150 - h * 12, -166 - h * 10], aR: [150 + h * 12, 168 + h * 8], hop: h * 90 }; }
    case "argue": return { lean: 9 + q * 0.4, head: 5 - q * 0.6, lL: [-15, -10], lR: [17, 6], aL: [-34, 46], aR: [72 + q, 96 + s(t * 11) * 14 + q] };
    case "phone": return { ...stand, lean: 4, head: 15 + sway, aL: [16, 96], aR: [34, 128 + q * 0.5] };
    case "work": return { ...stand, lean: 9, head: 8 + sway, aL: [34, 84 + s(t * 17) * 7], aR: [44, 90 + s(t * 19 + 1) * 7] };
    case "think": return { ...stand, head: -9 + sway * 1.5, aL: [22, 86], aR: [36, 156 + s(t * 5) * 3] };
    case "hold": return { ...stand, head: -4, aL: [-18, 14], aR: [84 + sway, 142 + q] };
    case "wave": return { ...stand, head: -5, aL: [-16, 8], aR: [128, 158 + s(t * 10) * 24] };
    default: return { ...stand, head: -6, lean: -2 + sway, aL: [-20, 12], aR: [98 + sway + q * 0.6, 110 + sway + q] };
  }
}
/** Blend from the last shot's action so nobody teleports into a pose. */
function posed(k, t, seed = 0, actOf = (j) => DOES[j]) {
  const s = D.shots[k], to = pose(actOf(k), t, seed), f = k && t < s.a + 0.3 ? outBack((t - s.a) / 0.3, 1.2) : 1;
  if (f === 1 || !k) return to;
  const from = pose(actOf(k - 1), t, seed), m = (a, b) => Array.isArray(b) ? b.map((v, i) => mix(a[i], v, f)) : mix(a || 0, b || 0, f);
  return Object.fromEntries([...new Set([...Object.keys(to), ...Object.keys(from)])].map((key) => [key, m(from[key] ?? 0, to[key] ?? (Array.isArray(from[key]) ? [0, 0] : 0))]));
}
const swing = (x, y, deg, len) => { const r = deg * Math.PI / 180; return [x + Math.sin(r) * len, y + Math.cos(r) * len]; };
