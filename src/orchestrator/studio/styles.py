"""Built-in style packs. A pack is the whole look a composition template draws with: palette, fonts,
background decoration, how text moves in, caption treatment and (optionally) the narrator voice.

All packs are original designs. Fonts are macOS system fonts with generic fallbacks, so renders need no
network font downloads.
"""
from __future__ import annotations

from typing import Any

from orchestrator.studio.skins import CATALOGUE_SKINS

STYLES: dict[str, dict[str, Any]] = {
    "kinetic": {
        "name": "Kinetic type",
        "tagline": "Bold tutorial reels",
        "description": "Dark cinematic background, big bold type, one warm accent colour, numbered steps, "
                       "glowing cards and word-by-word captions.",
        "sample_prompt": "3 Claude Code tricks that save me an hour a day. CTA keyword: TRICKS",
        "colors": {"bg1": "#0b0606", "bg2": "#2a0d08", "ink": "#ffffff", "muted": "#b9a9a4",
                   "accent": "#ff5a36", "accent_ink": "#111111", "card": "rgba(255,255,255,0.06)",
                   "card_edge": "rgba(255,90,54,0.55)", "card_ink": "#ffffff"},
        "font_display": "'Arial Black', 'Helvetica Neue', Arial, sans-serif",
        "font_body": "'Helvetica Neue', Arial, sans-serif",
        "caption": {"bg": "rgba(0,0,0,0.55)", "ink": "#ffffff", "active": "#ff5a36"},
        "decor": "grid",
        "motion": "rise",
    },
    "blueprint": {
        "name": "Blueprint",
        "tagline": "Playful UI explainers",
        "description": "Bright blue grid background, chunky yellow label boxes, white UI cards with checkmarks, "
                       "playful and fast.",
        "sample_prompt": "How I plan a whole week of content in 10 minutes. CTA keyword: PLAN",
        "colors": {"bg1": "#1d6fe0", "bg2": "#3f8cf2", "ink": "#ffffff", "muted": "#dbe8ff",
                   "accent": "#ffd21f", "accent_ink": "#111111", "card": "rgba(255,255,255,0.96)",
                   "card_edge": "#0f172a", "card_ink": "#0f172a"},
        "font_display": "'Arial Black', 'Helvetica Neue', Arial, sans-serif",
        "font_body": "'Helvetica Neue', Arial, sans-serif",
        "caption": {"bg": "#ffd21f", "ink": "#111111", "active": "#1d4ed8"},
        "decor": "grid",
        "motion": "pop",
        "extra_css": """
          .kicker { color: #111111; background: var(--accent); padding: 8px 20px; border-radius: 10px; letter-spacing: 0.1em; }
          .hl { color: #111111; background: var(--accent); padding: 0 14px; border-radius: 12px; }
          .stat { color: #ffffff; text-shadow: 0 10px 0 #0f172a; }
          .body { color: #ffffff; }
        """,
    },
    "blocky": {
        "name": "Blocky world",
        "tagline": "Game-world style stories",
        "description": "Sunny sky, floating voxel blocks and a grass ground, chunky outlined letters that drop "
                       "in and bounce, like a sandbox building game.",
        "sample_prompt": "The 4 rules every first game build should follow. CTA keyword: BUILD",
        "colors": {"bg1": "#7fd3ff", "bg2": "#d9f3ff", "ink": "#ffffff", "muted": "#ffffff",
                   "accent": "#ffd23f", "accent_ink": "#1b1b1b", "card": "#ffffff",
                   "card_edge": "#1b1b1b", "card_ink": "#1b1b1b"},
        "font_display": "'Arial Rounded MT Bold', 'Arial Black', sans-serif",
        "font_body": "'Arial Rounded MT Bold', 'Helvetica Neue', Arial, sans-serif",
        "caption": {"bg": "#1b1b1b", "ink": "#ffffff", "active": "#ffd23f"},
        "decor": "blocks",
        "motion": "bounce",
        "css": """.explainer .headline, .split .headline, .explainer .stat, .split .stat, .q-text, .bars-title {
            color: #ffffff; -webkit-text-stroke: 10px #1b1b1b; paint-order: stroke fill; }
          .hl { color: var(--accent); } .card, .stk-card { box-shadow: 0 12px 0 #1b1b1b; }""",
        "extra_css": """
          .headline, .stat { color: #ffffff; -webkit-text-stroke: 10px #1b1b1b; paint-order: stroke fill;
                             text-shadow: 0 10px 0 #1b1b1b; }
          .hl { color: var(--accent); }
          .kicker { color: #1b1b1b; background: #ffffff; border: 5px solid #1b1b1b; padding: 8px 22px;
                    border-radius: 14px; letter-spacing: 0.08em; }
          .card { border-width: 6px; border-radius: 22px; box-shadow: 0 12px 0 #1b1b1b; }
          .body { color: #1b1b1b; background: rgba(255,255,255,0.92); border-radius: 18px; padding: 10px 20px; }
          .cap-box { border: 5px solid #ffffff; }
        """,
    },
    "desi": {
        "name": "Desi story",
        "tagline": "Hinglish storytelling",
        "description": "Deep maroon and marigold, a slowly turning mandala, festive garland lights and warm "
                       "storyteller pacing. Narrated with an Indian English voice; great for Hinglish scripts.",
        "sample_prompt": "Ek simple habit jo meri content journey badal di. Hinglish mein, CTA keyword: HABIT",
        "colors": {"bg1": "#2a0718", "bg2": "#6e1238", "ink": "#fff4e0", "muted": "#f6cfa8",
                   "accent": "#ffb000", "accent_ink": "#3a0a1e", "card": "rgba(255,176,0,0.10)",
                   "card_edge": "#ffb000", "card_ink": "#fff4e0"},
        "font_display": "'Kohinoor Devanagari', 'Devanagari Sangam MN', 'Georgia', serif",
        "font_body": "'Kohinoor Devanagari', 'Helvetica Neue', Arial, sans-serif",
        "caption": {"bg": "#3a0a1e", "ink": "#fff4e0", "active": "#ffb000"},
        "decor": "mandala",
        "motion": "drift",
        "voice": {"say": "Rishi"},
        "language_hint": "Hinglish (Hindi words written in Latin script mixed with English) unless the brief "
                         "says otherwise; warm storyteller tone.",
        "extra_css": """
          .headline { font-weight: 800; }
          .kicker { letter-spacing: 0.3em; }
          .card { border-radius: 40px 8px 40px 8px; }
        """,
    },
    "terminal": {
        "name": "Terminal",
        "tagline": "Code and dev tips",
        "description": "Black hacker terminal, phosphor-green monospace text that types itself out, scanlines "
                       "and a window frame. Made for code, AI and automation tips.",
        "sample_prompt": "One prompt that turns Claude Code into a video editor. CTA keyword: PROMPT",
        "colors": {"bg1": "#020604", "bg2": "#06170d", "ink": "#d7ffe4", "muted": "#7fcf9d",
                   "accent": "#39ff88", "accent_ink": "#02130a", "card": "rgba(57,255,136,0.06)",
                   "card_edge": "#39ff88", "card_ink": "#d7ffe4"},
        "font_display": "'SF Mono', Menlo, Monaco, 'Courier New', monospace",
        "font_body": "'SF Mono', Menlo, Monaco, 'Courier New', monospace",
        "caption": {"bg": "rgba(2,19,10,0.85)", "ink": "#d7ffe4", "active": "#39ff88"},
        "decor": "terminal",
        "motion": "type",
        "extra_css": """
          .headline { font-weight: 800; font-size: 74px; letter-spacing: -0.03em; text-align: left; }
          .kind-hook .headline { font-size: 80px; }
          .stack { align-items: flex-start; text-align: left; padding-left: 12px; }
          .kicker::before { content: "$ "; color: var(--muted); }
          .card { border-radius: 10px; border-width: 2px; }
          .num { border-radius: 6px; }
          .cap-box { border: 2px solid var(--accent); border-radius: 8px; }
          .pill { border-radius: 10px; }
        """,
    },
    "documentary": {
        "name": "Documentary",
        "tagline": "Cinematic true stories",
        "description": "Film-grain letterbox, warm vignette, elegant serif titles that fade and drift slowly, "
                       "gold accents. For history, business and true-story reels.",
        "sample_prompt": "How one tiny decision built a billion-view channel. CTA keyword: STORY",
        "colors": {"bg1": "#0c0a08", "bg2": "#2b2118", "ink": "#f5ead7", "muted": "#cdbb9c",
                   "accent": "#d9a441", "accent_ink": "#17110a", "card": "rgba(245,234,215,0.06)",
                   "card_edge": "rgba(217,164,65,0.7)", "card_ink": "#f5ead7"},
        "font_display": "'New York', 'Iowan Old Style', Georgia, 'Times New Roman', serif",
        "font_body": "'Iowan Old Style', Georgia, serif",
        "caption": {"bg": "rgba(0,0,0,0)", "ink": "#f5ead7", "active": "#d9a441"},
        "decor": "film",
        "motion": "drift",
        "extra_css": """
          .headline { font-weight: 700; letter-spacing: 0; font-style: normal; }
          .kicker { letter-spacing: 0.35em; font-weight: 600; }
          .cap-box { text-transform: none; font-weight: 700; text-shadow: 0 4px 18px rgba(0,0,0,0.9); }
          .card { border-radius: 4px; border-width: 1px; }
          .pill { border-radius: 4px; }
        """,
    },
    "notebook": {
        "name": "Notebook",
        "tagline": "Hand-drawn study notes",
        "description": "Lined notebook paper with a red margin, marker handwriting, highlighter swipes and "
                       "tilted sticky notes. Friendly for study tips and simple explainers.",
        "sample_prompt": "The 3-step method to learn anything twice as fast. CTA keyword: LEARN",
        "colors": {"bg1": "#fbf8ef", "bg2": "#fffdf6", "ink": "#1e2a5a", "muted": "#3b4a7a",
                   "accent": "#ffe14d", "accent_ink": "#1e2a5a", "card": "#fff3a6",
                   "card_edge": "#e3c92f", "card_ink": "#1e2a5a"},
        "font_display": "'Marker Felt', 'Chalkboard SE', 'Comic Sans MS', cursive",
        "font_body": "'Chalkboard SE', 'Marker Felt', 'Comic Sans MS', cursive",
        "caption": {"bg": "#1e2a5a", "ink": "#fffdf6", "active": "#ffe14d"},
        "decor": "paper",
        "motion": "pop",
        "css": """.explainer .hl, .split .hl { color: var(--ink);
            background: linear-gradient(transparent 45%, var(--accent) 45%, var(--accent) 90%, transparent 90%); }
          .kicker, .stat { color: #c23a32; }""",
        "extra_css": """
          .headline { font-weight: 700; letter-spacing: 0; }
          .hl { color: var(--ink); background: linear-gradient(transparent 45%, var(--accent) 45%, var(--accent) 90%, transparent 90%); }
          .kicker { color: #c23a32; letter-spacing: 0.12em; }
          .card { border-radius: 4px; border-width: 0; box-shadow: 0 16px 30px rgba(30,42,90,0.18); transform: rotate(-2deg); }
          .num { background: #c23a32; color: #ffffff; }
          .stat { color: #c23a32; text-shadow: none; }
          .body { color: var(--muted); }
        """,
    },
}

STYLES.update(CATALOGUE_SKINS)

DEFAULT_STYLE = "kinetic"
# The order looks are shown in: the safest first, then as different from each other as possible.
SHELF = ("clean-cut", "behind-you", "top-stage", "paper-cut", "say-it-loud", "live-checklist", "glass-cards", "marker-notes",
         "one-colour", "podcast-film")


def _face_of(recipe) -> dict[str, Any]:
    """Name, words and colours of a look or a world."""
    base = STYLES[recipe.skin]["colors"]
    if recipe.look:
        from orchestrator.studio.looks import LOOKS

        colors = LOOKS[recipe.look].colors
        return {"name": recipe.name, "tagline": "Good for " + ", ".join(recipe.fits), "description": recipe.rule, "sample_prompt": "",
                "colors": {**base, "bg1": colors["bg"], "bg2": colors["bg"], "ink": colors["ink"], "accent": colors["accent"]}}
    from orchestrator.studio.worlds import WORLDS

    world = WORLDS[recipe.world]
    return {"name": world["name"], "tagline": world["tagline"], "description": world["description"],
            "sample_prompt": world["sample_prompt"], "speakers": world.get("speakers", 1),
            "colors": {**base, "bg1": world["bg"], "bg2": world["bg"], "accent": world["accent"]}}


def is_style(style_id: str) -> bool:
    """A built-in style, or one learned in Style Lab (drafts included, so they can be tried)."""
    from orchestrator.studio.recipes import load_all, user_recipe

    if style_id in STYLES or style_id in load_all():
        return True
    return user_recipe(style_id) is not None


def get_style(style_id: str) -> dict[str, Any]:
    """The skin a style draws with. A Style Lab style borrows the built-in skin its recipe names."""
    if style_id in STYLES:
        return {"id": style_id, **STYLES[style_id]}
    from orchestrator.studio.recipes import load_all, user_recipe

    recipe = load_all().get(style_id)
    if recipe is not None:  # a look or a world: it draws itself, this is its card in the catalogue
        return {"id": style_id, **STYLES[recipe.skin], **_face_of(recipe)}
    recipe = user_recipe(style_id)
    if recipe is not None:
        return {"id": style_id, **STYLES[recipe.skin], "name": recipe.name}
    return {"id": DEFAULT_STYLE, **STYLES[DEFAULT_STYLE]}


def list_styles() -> list[dict[str, Any]]:
    """The catalogue, best first: looks for your own video, animated hosts, animated stories. The styles they
    replaced come last, marked "retired": videos made with one keep working, but they are not offered any more."""
    from orchestrator.studio import examples
    from orchestrator.studio.recipes import load_all

    recipes = load_all()
    out = []
    order = {"edit": 0, "motion": 1, "host": 2, "cast3d": 3, "world": 4}
    new = sorted((r for r in recipes.values() if r.look or r.world), key=lambda r: (order[r.section], SHELF.index(r.id) if r.id in SHELF else 99))
    for recipe in new:
        card = _face_of(recipe)
        item = {"id": recipe.id, "name": recipe.name, "tagline": card["tagline"], "description": card["description"],
                "sample_prompt": card["sample_prompt"], "accent": card["colors"]["accent"], "bg": card["colors"]["bg1"],
                "voice": "", "recipe": recipe.public()}
        if example := examples.info(recipe.id):
            item["example"] = example
        out.append(item)
    for key, v in STYLES.items():
        item = {"id": key, "name": v["name"], "tagline": v.get("tagline", ""), "description": v["description"],
                "sample_prompt": v.get("sample_prompt", ""), "accent": v["colors"]["accent"],
                "bg": v["colors"]["bg1"], "voice": (v.get("voice") or {}).get("say", ""), "retired": True}
        if key in recipes:
            item["recipe"] = recipes[key].public()
        example = examples.info(key)
        if example:
            item["example"] = example
        out.append(item)
    return my_styles() + out


def my_styles() -> list[dict[str, Any]]:
    """Styles saved from Style Lab, newest first, shaped like the built-in ones (plus "mine")."""
    from orchestrator.studio.lab import lab_store
    from orchestrator.studio.recipes import RecipeError, parse

    out = []
    for lab in lab_store.saved():
        try:
            recipe = parse(lab.recipe, lab.style_id)
        except RecipeError:
            continue
        skin = STYLES[recipe.skin]
        out.append({"id": lab.style_id, "name": recipe.name, "tagline": "My style",
                    "description": recipe.rule, "sample_prompt": skin.get("sample_prompt", ""),
                    "accent": skin["colors"]["accent"], "bg": skin["colors"]["bg1"],
                    "voice": (skin.get("voice") or {}).get("say", ""), "recipe": recipe.public(), "mine": True,
                    "skin": recipe.skin, "lab_id": lab.id})
    return out
