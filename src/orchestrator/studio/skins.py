"""Skins for the catalogue styles added in C4: palette, fonts, a drawn background and small CSS touches.

Same shape as the packs in `styles.py`, plus two keys that also reach the editor's compositions:
`panel` (the CSS background of every full-screen card) and `css` (touches shared by both templates).
Original designs, drawn with CSS only. Fonts are named by their exact macOS face, with generic fallbacks.
"""
from __future__ import annotations

from typing import Any

SANS = "'Helvetica Neue', Arial, sans-serif"
AVENIR = "'Avenir Next Heavy', 'Helvetica Neue', Arial, sans-serif"
AVENIR_BODY = "'Avenir Next Demi Bold', 'Helvetica Neue', Arial, sans-serif"


def _skin(name: str, tagline: str, description: str, idea: str, *, bg: tuple[str, str], ink: str, muted: str,
          accent: str, accent_ink: str, card: str, edge: str, card_ink: str, display: str, body: str, panel: str,
          motion: str = "rise", cap: tuple[str, str, str] = ("rgba(0,0,0,0.72)", "#ffffff", ""), css: str = "",
          say: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {
        "name": name, "tagline": tagline, "description": description, "sample_prompt": idea,
        "colors": {"bg1": bg[0], "bg2": bg[1], "ink": ink, "muted": muted, "accent": accent,
                   "accent_ink": accent_ink, "card": card, "card_edge": edge, "card_ink": card_ink},
        "font_display": display, "font_body": body,
        "caption": {"bg": cap[0], "ink": cap[1], "active": cap[2] or accent},
        "decor": "panel", "motion": motion, "panel": panel, "css": css,
    }
    if say:
        out["voice"] = {"say": say}
    return out


CATALOGUE_SKINS: dict[str, dict[str, Any]] = {
    # ------------------------------------------------------------ talking head
    "calm-coach": _skin(
        "Calm coach", "Quiet advice, long holds",
        "Warm cream and sage, a soft serif and boxed captions. The camera drifts; nothing pops.",
        "One small habit that makes mornings easier. CTA keyword: CALM",
        bg=("#efe7d8", "#f8f3e9"), ink="#2f3a30", muted="#6b7566", accent="#5d7f5f", accent_ink="#ffffff",
        card="#fffdf8", edge="#d5ccb8", card_ink="#2f3a30", display="'Baskerville Bold', Georgia, serif",
        body="'Avenir Next Medium', 'Helvetica Neue', sans-serif", motion="drift",
        cap=("rgba(255,253,248,0.94)", "#2f3a30", "#4b7a50"),
        panel="radial-gradient(60% 34% at 82% 12%, #dfe5d2 0 60%, transparent 61%), "
              "radial-gradient(70% 30% at 10% 92%, #e6d6bd 0 60%, transparent 61%), #f6f0e4",
        css=".headline, .q-text { letter-spacing: 0; } .card { border-width: 2px; }"),
    "jump-cut": _skin(
        "Jump cut", "Restless, funny, fast",
        "Hazard yellow and black with condensed type. A new framing on almost every sentence.",
        "Three things I would never do again as a creator. CTA keyword: AGAIN",
        bg=("#f2c400", "#ffd91a"), ink="#111111", muted="#3d3510", accent="#ffd91a", accent_ink="#111111",
        card="#111111", edge="#111111", card_ink="#ffffff", display="'Futura Condensed ExtraBold', Impact, sans-serif",
        body="'Avenir Next Bold', 'Helvetica Neue', sans-serif", motion="pop",
        panel="repeating-linear-gradient(135deg, #111 0 46px, transparent 46px 92px) 0 0/100% 90px no-repeat, #ffd91a",
        css=".headline, .q-text { text-transform: uppercase; letter-spacing: 0; } "
            ".explainer .hl, .split .hl, .kind-hook .hl { color: #ffd91a; background: #111; padding: 0 14px; } "
            ".explainer .stat, .split .stat, .scene .stat { color: #111; } "
            ".explainer .kicker, .split .kicker, .scene .kicker { color: #111; } .q-mark { color: #111; } "
            ".card { border-radius: 0; } .glass { border-radius: 0; background: #111; }"),
    "split-desk": _skin(
        "Split desk", "The idea on top, you below",
        "Deep teal with coral. The top half always shows the thing you are talking about.",
        "Good feedback versus polite feedback. CTA keyword: HONEST",
        bg=("#06363b", "#0c5a60"), ink="#f4fffd", muted="#a9d5d2", accent="#ff8a6b", accent_ink="#2b0f08",
        card="rgba(255,255,255,0.09)", edge="rgba(255,255,255,0.28)", card_ink="#f4fffd", display=AVENIR,
        body=AVENIR_BODY, panel="linear-gradient(115deg, transparent 0 62%, rgba(255,138,107,0.16) 62% 100%), "
                                "linear-gradient(180deg, #0c5a60, #06363b)"),
    "podcast-clip": _skin(
        "Podcast clip", "One thought, word by word",
        "Low studio light, violet on ink blue. Karaoke captions carry it and cards stay away.",
        "What nobody tells you about confidence. CTA keyword: LISTEN",
        bg=("#0d0b1e", "#251d4d"), ink="#f3f0ff", muted="#aca4d8", accent="#b69cff", accent_ink="#150e33",
        card="rgba(182,156,255,0.10)", edge="rgba(182,156,255,0.45)", card_ink="#f3f0ff", display=AVENIR,
        body=AVENIR_BODY, motion="drift",
        panel="repeating-linear-gradient(90deg, rgba(182,156,255,0.10) 0 6px, transparent 6px 30px) "
              "0 86%/100% 220px no-repeat, radial-gradient(90% 60% at 50% 30%, #2f2560, #0d0b1e)"),
    "say-it-big": _skin(
        "Say it big", "One huge word per point",
        "White, black and signal red in heavy poster type. The word that matters fills the frame.",
        "Motivation is not the problem. CTA keyword: DESIGN",
        bg=("#f4f1ec", "#ffffff"), ink="#0d0d0d", muted="#5b5753", accent="#e5261f", accent_ink="#ffffff",
        card="#ffffff", edge="#0d0d0d", card_ink="#0d0d0d", display="Impact, 'Arial Black', sans-serif",
        body="'Helvetica Neue Bold', 'Helvetica Neue', Arial, sans-serif",
        cap=("rgba(0,0,0,0.78)", "#ffffff", "#ff8f8a"), panel="linear-gradient(90deg, #e5261f 0 34px, transparent 34px), #f7f4ef",
        css=".headline, .q-text { text-transform: uppercase; letter-spacing: 0; } .bigword span { letter-spacing: 0; } "
            ".card { border-radius: 0; border-width: 6px; }"),
    # ------------------------------------------------------------ faceless & explainer
    "chalkboard": _skin(
        "Chalkboard", "A lesson in one minute",
        "Green slate, chalk lettering and a wooden ledge. One question, answered a step at a time.",
        "Why is the sky blue? CTA keyword: CLASS",
        bg=("#1f3b33", "#2b5146"), ink="#f3f5ec", muted="#b9cdbf", accent="#ffe28a", accent_ink="#1f3b33",
        card="rgba(243,245,236,0.06)", edge="rgba(243,245,236,0.6)", card_ink="#f3f5ec",
        display="'Chalkduster', 'Chalkboard SE Bold', cursive", body="'Chalkboard SE Bold', 'Chalkboard SE', cursive",
        motion="type", panel="linear-gradient(0deg, #7a4e2b 0 60px, #5c3a1f 60px 70px, transparent 70px), "
                             "radial-gradient(50% 20% at 30% 70%, rgba(255,255,255,0.07), transparent), "
                             "radial-gradient(110% 80% at 50% 35%, #2f5a4d, #1f3b33)",
        css=".headline { letter-spacing: 0; line-height: 1.18; } .card { border-style: dashed; }"),
    "data-desk": _skin(
        "Data desk", "Numbers you can see",
        "Newspaper-chart look: pale blue paper, ink navy, one orange series. Figures count or grow.",
        "Where your 24 hours really go. CTA keyword: HOURS",
        bg=("#dfe9f1", "#eef4f8"), ink="#12263a", muted="#58708a", accent="#f26b21", accent_ink="#ffffff",
        card="#ffffff", edge="#12263a", card_ink="#12263a", display="'DIN Condensed Bold', 'Arial Narrow', sans-serif",
        body="'DIN Alternate Bold', 'Helvetica Neue', sans-serif",
        cap=("rgba(0,0,0,0.78)", "#ffffff", "#ffa36e"), panel="linear-gradient(rgba(18,38,58,0.09) 2px, transparent 2px) 0 0/100% 96px, "
              "linear-gradient(90deg, #f26b21 0 200px, transparent 200px) 120px 230px/660px 10px no-repeat, #e8f0f6",
        css=".headline { letter-spacing: 0; font-size: 92px; line-height: 0.98; } .card { border-radius: 6px; }"),
    "myth-check": _skin(
        "Myth check", "Claim, stamp, truth",
        "Case-file paper with a red and green verdict feel. Quote the claim, then take it apart.",
        "Do goldfish really forget everything? CTA keyword: FACT",
        bg=("#e9dcc3", "#f3e9d6"), ink="#241c15", muted="#75654f", accent="#c8321f", accent_ink="#ffffff",
        card="#fffaf0", edge="#241c15", card_ink="#241c15",
        display="'American Typewriter Bold', 'Courier New', serif",
        body="'American Typewriter Semibold', 'Courier New', serif", motion="type",
        cap=("rgba(0,0,0,0.78)", "#ffffff", "#ffa08c"), panel="linear-gradient(90deg, transparent 0 88px, rgba(200,50,31,0.35) 88px 92px, transparent 92px), "
              "repeating-linear-gradient(180deg, transparent 0 78px, rgba(36,28,21,0.09) 78px 80px), #f1e6d1",
        css=".headline, .q-text { letter-spacing: -0.01em; } .card { border-radius: 4px; }"),
    "scrapbook": _skin(
        "Scrapbook", "Cut, tape, rearrange",
        "Kraft paper, torn-edge cards and tape. Pictures land like pieces on a table.",
        "How I find ideas when I have none. CTA keyword: SCRAPS",
        bg=("#b98f62", "#cda777"), ink="#2a1a0e", muted="#5b3f28", accent="#1f7a6d", accent_ink="#ffffff",
        card="#fffaf1", edge="#fffaf1", card_ink="#2a1a0e", display="'Rockwell Bold', Georgia, serif",
        body="'Noteworthy Bold', 'Chalkboard SE', cursive", motion="pop",
        cap=("rgba(0,0,0,0.78)", "#ffffff", "#7fe6d3"), panel="radial-gradient(rgba(42,26,14,0.16) 2px, transparent 3px) 0 0/34px 34px, "
              "linear-gradient(160deg, #d3ad7d, #b98f62)",
        css=".hl { color: #2a1a0e; background: #ffe08a; padding: 0 12px; } .tile { border-radius: 4px; border-width: 14px; "
            "border-color: #fffaf1; } .card, .stk-card { border-radius: 4px; box-shadow: 0 14px 26px rgba(42,26,14,0.28); }"),
    # ------------------------------------------------------------ stories
    "midnight": _skin(
        "Midnight tale", "Raat ki kahaani",
        "Near-black blue with one sodium lamp of orange. Slow pushes and long silences for night stories.",
        "Raat ke do baje, khaali highway. CTA keyword: RAAT",
        bg=("#05080f", "#101a2c"), ink="#e8edf7", muted="#8494b0", accent="#ff9d42", accent_ink="#1c0d00",
        card="rgba(232,237,247,0.05)", edge="rgba(255,157,66,0.45)", card_ink="#e8edf7",
        display="'Hoefler Text Black', Georgia, serif", body="'Avenir Next Medium', 'Helvetica Neue', sans-serif",
        motion="drift", say="Rishi",
        panel="radial-gradient(26% 14% at 76% 17%, rgba(255,157,66,0.45), transparent), "
              "linear-gradient(180deg, #0b1424 0 60%, #04060b 100%)",
        css=".headline, .q-text { letter-spacing: 0; }"),
    "chat-drama": _skin(
        "Chat drama", "The story is in the messages",
        "A story told as a conversation on a dusk-pink wall. Every line is a message landing.",
        "The text she never sent. CTA keyword: SEEN",
        bg=("#f3a6a0", "#ffd3c4"), ink="#3a1430", muted="#7d4a66", accent="#7a3cff", accent_ink="#ffffff",
        card="#ffffff", edge="#f0d9e6", card_ink="#3a1430", display=AVENIR, body=AVENIR_BODY, motion="pop",
        panel="radial-gradient(40% 22% at 85% 85%, #ff8fa0, transparent), linear-gradient(170deg, #ffd9c9, #f49aa4)"),
    "postcard": _skin(
        "Postcard", "Places, days, small moments",
        "Sun-faded sky, sand and stamp red with airmail edges. Photos lead and words stay small.",
        "Three days by the sea with no signal. CTA keyword: PACK",
        bg=("#bfe0e2", "#fdf3df"), ink="#1d3f4a", muted="#55757c", accent="#e4572e", accent_ink="#ffffff",
        card="#fffdf6", edge="#e4d9c0", card_ink="#1d3f4a", display="'Superclarendon Bold', Rockwell, serif",
        body="'Gill Sans SemiBold', 'Gill Sans', sans-serif", motion="drift",
        panel="repeating-linear-gradient(135deg, #e4572e 0 40px, #fdf3df 40px 80px, #2f7f95 80px 120px, "
              "#fdf3df 120px 160px) 0 0/100% 56px no-repeat, linear-gradient(180deg, #cfe8e8, #fdf3df 55%)",
        css=".headline { letter-spacing: 0; } .tile { border-radius: 6px; border-width: 12px; border-color: #fffdf6; }"),
    # ------------------------------------------------------------ tutorials & screen
    "screen-coach": _skin(
        "Screen coach", "Your screen, your voice",
        "The screen fills the frame and you sit in the corner. Cool slate with a cursor-blue accent.",
        "Clean up your calendar in five minutes. CTA keyword: FRIDAY",
        bg=("#111827", "#1f2d46"), ink="#f5f8ff", muted="#a3b2cc", accent="#4da3ff", accent_ink="#04172d",
        card="rgba(255,255,255,0.07)", edge="rgba(255,255,255,0.22)", card_ink="#f5f8ff", display=AVENIR,
        body=AVENIR_BODY, panel="linear-gradient(rgba(255,255,255,0.05) 2px, transparent 2px) 0 0/72px 72px, "
                                "linear-gradient(200deg, #263a5c, #111827 70%)"),
    "step-cards": _skin(
        "Step cards", "Do this, then this",
        "Turmeric, tomato and cream like a kitchen card. Each step pushes the last one up the page.",
        "Masala chai the way my family makes it. CTA keyword: CHAI",
        bg=("#f7b32b", "#ffd477"), ink="#4a1c10", muted="#8a4b2a", accent="#d1361f", accent_ink="#fff6e6",
        card="#fff6e6", edge="#4a1c10", card_ink="#4a1c10", display="'Superclarendon Black', Rockwell, serif",
        body="'Avenir Next Bold', 'Helvetica Neue', sans-serif", motion="bounce",
        cap=("rgba(0,0,0,0.78)", "#ffffff", "#ffc56b"), panel="conic-gradient(#ffd98a 25%, #ffcf6b 0 50%, #ffd98a 0 75%, #ffcf6b 0) 0 0/180px 180px",
        css=".headline { letter-spacing: 0; font-size: 70px; }"),
    "cheat-sheet": _skin(
        "Cheat sheet", "Save this for later",
        "Mint graph paper with tidy key-cap cards. Built to be paused and saved.",
        "Three shortcuts I use every day. CTA keyword: KEYS",
        bg=("#d8f3e6", "#effaf4"), ink="#0f2f26", muted="#4c7565", accent="#0b8f63", accent_ink="#ffffff",
        card="#ffffff", edge="#0f2f26", card_ink="#0f2f26", display="'Futura Bold', 'Avenir Next', sans-serif",
        body="'Futura Medium', 'Avenir Next', sans-serif",
        cap=("rgba(0,0,0,0.78)", "#ffffff", "#6ff0bd"), panel="linear-gradient(rgba(11,143,99,0.14) 2px, transparent 2px) 0 0/60px 60px, "
              "linear-gradient(90deg, rgba(11,143,99,0.14) 2px, transparent 2px) 0 0/60px 60px, #ecf9f2",
        css=".card, .stk-card { border-radius: 18px; box-shadow: 0 10px 0 #0f2f26; }"),
    "desk-demo": _skin(
        "Desk demo", "Hands, thing, result",
        "Warm grey studio with a tungsten accent. Cut from the face to the thing and back.",
        "The cheapest way to light your face well. CTA keyword: LIGHT",
        bg=("#2a2622", "#4a423a"), ink="#fff8ee", muted="#c8b9a6", accent="#ffbf5e", accent_ink="#2a1a05",
        card="rgba(255,248,238,0.08)", edge="rgba(255,191,94,0.5)", card_ink="#fff8ee",
        display="'Gill Sans Bold', 'Gill Sans', sans-serif", body="'Gill Sans SemiBold', 'Gill Sans', sans-serif",
        panel="radial-gradient(60% 45% at 80% 8%, rgba(255,191,94,0.42), transparent), "
              "linear-gradient(180deg, #4a423a, #2a2622)"),
    "whiteboard": _skin(
        "Whiteboard", "Think out loud",
        "A clean board, blue marker and a red underline. You explain while it gets written up.",
        "How a good video earns its ending. CTA keyword: BOARD",
        bg=("#eef1f4", "#ffffff"), ink="#1b3fa8", muted="#5a6a8c", accent="#e23b3b", accent_ink="#ffffff",
        card="#ffffff", edge="#1b3fa8", card_ink="#1b3fa8", display="'Marker Felt Wide', 'Chalkboard SE Bold', cursive",
        body="'Chalkboard SE Bold', 'Chalkboard SE', cursive", motion="type",
        cap=("rgba(0,0,0,0.78)", "#ffffff", "#ffa3a3"), panel="linear-gradient(120deg, transparent 0 40%, rgba(120,140,170,0.10) 40% 52%, transparent 52%), "
              "linear-gradient(180deg, #ffffff, #e9edf2)",
        css=".headline { letter-spacing: 0; } .card { border-radius: 14px 30px 18px 34px; }"),
    # ------------------------------------------------------------ promo & launch
    "drop-day": _skin(
        "Drop day", "It is here",
        "Black with acid lime and stretched bold type. Flash, word, cut: built for a launch.",
        "Our new app is live today. CTA keyword: DROP",
        bg=("#050505", "#161a08"), ink="#f6ffe0", muted="#a5b07c", accent="#c8ff1a", accent_ink="#0a0d00",
        card="rgba(200,255,26,0.07)", edge="#c8ff1a", card_ink="#f6ffe0",
        display="'Futura Condensed ExtraBold', Impact, sans-serif", body="'Avenir Next Bold', 'Helvetica Neue', sans-serif",
        panel="repeating-linear-gradient(0deg, rgba(200,255,26,0.07) 0 4px, transparent 4px 28px), "
              "radial-gradient(70% 40% at 50% 100%, rgba(200,255,26,0.26), transparent), #060606",
        css=".headline, .q-text { text-transform: uppercase; letter-spacing: 0; font-size: 100px; line-height: 0.95; } "
            ".glass .headline { font-size: 76px; } .card { border-radius: 0; }"),
    "soft-light": _skin(
        "Soft light", "Slow and tactile",
        "Bone, clay and thin high-contrast serif. One object, plenty of air, no rush.",
        "A mug that does one thing well. CTA keyword: MUG",
        bg=("#e7ddd2", "#f6f0e9"), ink="#3a2d25", muted="#8b7768", accent="#b5583a", accent_ink="#ffffff",
        card="rgba(255,255,255,0.7)", edge="#d8c9ba", card_ink="#3a2d25", display="'Didot Bold', Didot, serif",
        body="'Avenir Next Medium', 'Helvetica Neue', sans-serif", motion="drift",
        cap=("rgba(58,45,37,0.82)", "#fbf5ee", "#ffc4a3"),
        panel="linear-gradient(105deg, transparent 0 48%, rgba(255,255,255,0.65) 48% 60%, transparent 60% 64%, "
              "rgba(255,255,255,0.45) 64% 70%, transparent 70%), #ebe1d6",
        css=".headline, .q-text { letter-spacing: 0; } .card { border-width: 1px; border-radius: 4px; }"),
    "app-tour": _skin(
        "App tour", "Three screens and you get it",
        "Violet-to-coral glow with crisp white cards. Screens arrive in order, one idea on each.",
        "Our app in three screens. CTA keyword: TOUR",
        bg=("#3a1c8f", "#e0567a"), ink="#ffffff", muted="#ead9ff", accent="#ffe45c", accent_ink="#2a1266",
        card="rgba(255,255,255,0.95)", edge="rgba(255,255,255,0.95)", card_ink="#2a1266", display=AVENIR,
        body=AVENIR_BODY, motion="pop",
        panel="radial-gradient(70% 45% at 90% 95%, #ff7d5c, transparent), "
              "radial-gradient(70% 45% at 5% 10%, #6a45ff, transparent), linear-gradient(160deg, #4a22b0, #c84784)"),
    "offer-burst": _skin(
        "Offer burst", "Loud, clear, ends Sunday",
        "Retro sunburst in red and cream with fat inline type. The number is the star.",
        "Weekend sale on everything. CTA keyword: SUNDAY",
        bg=("#c81d25", "#ef3e36"), ink="#fff3d6", muted="#ffd2b0", accent="#ffd23f", accent_ink="#5a0a0e",
        card="#fff3d6", edge="#5a0a0e", card_ink="#5a0a0e", display="'Phosphate Solid', Impact, sans-serif",
        body="'Futura Bold', 'Avenir Next', sans-serif", motion="bounce",
        panel="repeating-conic-gradient(from 0deg at 42% 34%, #c81d25 0 9deg, #dd2f2f 9deg 18deg)",
        css=".headline, .q-text { letter-spacing: 0; } "
            ".stat { text-shadow: 0 10px 0 #5a0a0e; } .card { border-width: 6px; }"),
    "kind-words": _skin(
        "Kind words", "Let the customer say it",
        "Blush and forest green with an italic serif. One real quote, given room to land.",
        "What our first customer wrote to us. CTA keyword: THANKS",
        bg=("#f7dcd5", "#fdf0ec"), ink="#1f3d33", muted="#6d8278", accent="#f0a58f", accent_ink="#1f3d33",
        card="#ffffff", edge="#efc9bf", card_ink="#1f3d33", display="'Charter Bold', Georgia, serif",
        body="'Avenir Next Medium', 'Helvetica Neue', sans-serif", motion="drift",
        cap=("rgba(31,61,51,0.9)", "#ffffff", "#ffc3b1"),
        panel="radial-gradient(46% 26% at 100% 0%, #f0b9aa 0 98%, transparent), "
              "radial-gradient(40% 22% at 0% 100%, #1f3d33 0 98%, transparent), #fdeee9",
        css=".headline, .q-text { letter-spacing: 0; } .explainer .hl, .scene .hl { color: #b4533a; }"),
    "founder-note": _skin(
        "Founder note", "Plain words, one take",
        "A typed letter on off-white with a single blue ink accent. Honest, unhurried, no effects.",
        "Why we started over from scratch. CTA keyword: NOTE",
        bg=("#f1eee6", "#faf8f3"), ink="#1c1c1c", muted="#6e6a61", accent="#2447c7", accent_ink="#ffffff",
        card="#ffffff", edge="#cfc9bb", card_ink="#1c1c1c", display="'PT Mono Bold', Menlo, monospace",
        body="'PT Mono', Menlo, monospace", motion="type",
        cap=("rgba(250,248,243,0.95)", "#1c1c1c", "#2447c7"),
        panel="linear-gradient(90deg, #2447c7 0 14px, transparent 14px), #f8f5ee",
        css=".headline { font-size: 62px; } .q-text { font-size: 58px; } .card { border-radius: 2px; border-width: 2px; }"),
}
for _s in CATALOGUE_SKINS.values():
    _s["css"] += " * { font-synthesis: none; }"  # exact faces are named; never fake a bold on top of them
    _s["extra_css"] = _s["css"]
