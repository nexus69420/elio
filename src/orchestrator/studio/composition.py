"""Template scene builder: storyboard + timings + style pack -> HyperFrames index.html.

The output follows the HyperFrames contract: one root composition, timed elements with data-start /
data-duration, a single paused GSAP root timeline registered on window.__timelines, deterministic logic only.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from orchestrator.studio.schemas import Scene, SceneTiming, Storyboard
from orchestrator.studio.styles import get_style

WIDTH, HEIGHT, FPS = 1080, 1920, 30
GSAP_SRC = "https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"
CAPTION_GROUP = 3
# Shared safe area for TikTok, Reels and Shorts on 1080x1920 (from HyperFrames' vertical-video guidance):
# y 288-1248, x 120-888, narrowing to 120-780 below y 840. Text uses the narrower column throughout.
SAFE_LEFT, SAFE_TOP, SAFE_WIDTH = 120, 300, 660
CAP_TOP, CAP_HEIGHT = 1080, 160  # caption band ends at y 1240
SCENE_HEIGHT = CAP_TOP - 20 - SAFE_TOP


def _esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def _headline_html(scene: Scene) -> str:
    text, hl = scene.headline, scene.highlight
    pieces: list[tuple[str, bool]] = [(text, False)]
    if hl:
        at = text.lower().find(hl.lower())
        if at >= 0:
            pieces = [(text[:at], False), (text[at:at + len(hl)], True), (text[at + len(hl):], False)]
    words = []
    for chunk, is_hl in pieces:
        for word in chunk.split():
            words.append(f'<span class="w{" hl" if is_hl else ""}">{_esc(word)}</span>')
    return " ".join(words)


def _scene_inner(scene: Scene, cta_keyword: str) -> str:
    kicker = f'<div class="kicker">{_esc(scene.kicker)}</div>' if scene.kicker else ""
    head = f'<h1 class="headline">{_headline_html(scene)}</h1>'
    body = f'<p class="body">{_esc(scene.body)}</p>' if scene.body else ""
    extra = ""
    if scene.kind == "list" and scene.items:
        rows = "".join(
            f'<li class="item"><span class="num">{n}</span><span>{_esc(item)}</span></li>'
            for n, item in enumerate(scene.items, 1)
        )
        extra = f'<ul class="card list">{rows}</ul>'
    elif scene.kind == "stat" and scene.stat:
        extra = f'<div class="stat">{_esc(scene.stat)}</div>'
    elif scene.kind == "cta":
        keyword = cta_keyword or (scene.highlight or "").upper()
        extra = (f'<div class="card cta"><div class="cta-label">Comment</div>'
                 f'<div class="pill">{_esc(keyword)}</div></div>') if keyword else ""
    if scene.kind == "stat":
        return f'<div class="stack">{kicker}{extra}{head}{body}</div>'
    if scene.kind == "cta" and extra and (cta_keyword or scene.highlight).upper() in scene.headline.upper():
        return f'<div class="stack">{kicker}{extra}{body}</div>'  # the pill already says it
    return f'<div class="stack">{kicker}{head}{body}{extra}</div>'


def _caption_groups(timings: list[SceneTiming]) -> list[list[tuple[str, float, float]]]:
    groups = []
    for timing in timings:
        words = timing.words
        for i in range(0, len(words), CAPTION_GROUP):
            groups.append(words[i:i + CAPTION_GROUP])
    return groups


def build_index_html(board: Storyboard, timings: list[SceneTiming], total: float, style_id: str,
                     *, has_audio: bool) -> str:
    style = get_style(style_id)
    c = style["colors"]
    cap = style["caption"]
    sections, captions = [], []
    tweens: list[str] = []

    for i, (scene, timing) in enumerate(zip(board.scenes, timings)):
        sid = f"s{i}"
        start, dur = timing.start, timing.duration
        sections.append(
            f'<section id="{sid}" class="clip scene kind-{scene.kind}" data-start="{start}" '
            f'data-duration="{dur}" data-track-index="1">{_scene_inner(scene, board.cta_keyword)}</section>'
        )
        t = start
        inner = sections[-1]
        candidates = [
            ("kicker", f'tl.fromTo("#{sid} .kicker", {{y: 40, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.35, ease: "power3.out"}}, {t:.3f});'),
            ("w", f'tl.fromTo("#{sid} .w", {{y: 80, opacity: 0, filter: "blur(10px)"}}, {{y: 0, opacity: 1, filter: "blur(0px)", duration: 0.45, stagger: 0.06, ease: "power4.out"}}, {t + 0.05:.3f});'),
            ("hl", f'tl.fromTo("#{sid} .hl", {{scale: 1}}, {{scale: 1.08, duration: 0.25, yoyo: true, repeat: 1, ease: "power2.inOut"}}, {t + 0.6:.3f});'),
            ("body", f'tl.fromTo("#{sid} .body", {{opacity: 0, y: 24}}, {{opacity: 1, y: 0, duration: 0.4}}, {t + 0.35:.3f});'),
            ("card", f'tl.fromTo("#{sid} .card", {{opacity: 0, y: 60, scale: 0.96}}, {{opacity: 1, y: 0, scale: 1, duration: 0.45, ease: "back.out(1.6)"}}, {t + 0.3:.3f});'),
            ("item", f'tl.fromTo("#{sid} .item", {{opacity: 0, x: -40}}, {{opacity: 1, x: 0, duration: 0.3, stagger: 0.18}}, {t + 0.5:.3f});'),
            ("stat", f'tl.fromTo("#{sid} .stat", {{opacity: 0, scale: 0.4}}, {{opacity: 1, scale: 1, duration: 0.55, ease: "back.out(2)"}}, {t + 0.1:.3f});'),
            ("pill", f'tl.fromTo("#{sid} .pill", {{scale: 0.6, opacity: 0}}, {{scale: 1, opacity: 1, duration: 0.5, ease: "elastic.out(1, 0.5)"}}, {t + 0.45:.3f});'),
            ("stack", f'tl.to("#{sid} .stack", {{opacity: 0, y: -30, duration: 0.22, ease: "power2.in"}}, {max(start + dur - 0.24, start):.3f});'),
        ]
        # Only animate what this scene has, so GSAP never warns about missing targets.
        tweens += [code for cls, code in candidates if re.search(rf'class="[^"]*\b{cls}\b', inner)]

    for g, group in enumerate(_caption_groups(timings)):
        if not group:
            continue
        g_start, g_end = group[0][1], group[-1][2]
        spans = []
        for w, (word, w_start, w_end) in enumerate(group):
            wid = f"c{g}_{w}"
            spans.append(f'<span id="{wid}" class="cw">{_esc(word)}</span>')
            tweens.append(f'tl.set("#{wid}", {{color: "{cap["active"]}"}}, {w_start:.3f});')
            tweens.append(f'tl.set("#{wid}", {{color: "{cap["ink"]}"}}, {w_end:.3f});')
        captions.append(
            f'<div id="cap{g}" class="clip cap" data-start="{g_start:.3f}" '
            f'data-duration="{max(g_end - g_start, 0.2):.3f}" data-track-index="2">'
            f'<div class="cap-box">{" ".join(spans)}</div></div>'
        )

    tweens.insert(0, f'tl.fromTo("#progress", {{scaleX: 0}}, {{scaleX: 1, duration: {total:.3f}, ease: "none"}}, 0);')
    tweens.insert(1, f'tl.fromTo("#glow", {{x: -120, y: 0}}, {{x: 120, y: 260, duration: {total:.3f}, ease: "sine.inOut"}}, 0);')

    audio = (f'<audio id="voice" src="audio/voice.wav" data-start="0" data-duration="{total}" '
             f'data-volume="1" data-track-index="3"></audio>') if has_audio else ""
    title = _esc(board.title)

    return f"""<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={WIDTH}, height={HEIGHT}" />
    <title>{title}</title>
    <script src="{GSAP_SRC}"></script>
    <style>
      :root {{
        --bg1: {c["bg1"]}; --bg2: {c["bg2"]}; --ink: {c["ink"]}; --muted: {c["muted"]};
        --accent: {c["accent"]}; --card: {c["card"]}; --card-edge: {c["card_edge"]}; --card-ink: {c["card_ink"]};
        --font-display: {style["font_display"]}; --font-body: {style["font_body"]};
        --cap-bg: {cap["bg"]}; --cap-ink: {cap["ink"]};
      }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden; background: var(--bg1); }}
      #root {{ position: relative; width: 100%; height: 100%; overflow: hidden;
               background: radial-gradient(120% 80% at 50% 20%, var(--bg2), var(--bg1)); font-family: var(--font-body); }}
      .grid {{ position: absolute; inset: 0; opacity: 0.18;
               background-image: linear-gradient(var(--muted) 1px, transparent 1px), linear-gradient(90deg, var(--muted) 1px, transparent 1px);
               background-size: 72px 72px; }}
      #glow {{ position: absolute; left: 290px; top: 360px; width: 500px; height: 500px; border-radius: 50%;
               background: var(--accent); filter: blur(160px); opacity: 0.35; }}
      .progress-track {{ position: absolute; left: 80px; right: 80px; top: 110px; height: 8px; border-radius: 8px; background: rgba(255,255,255,0.15); }}
      #progress {{ width: 100%; height: 100%; border-radius: 8px; background: var(--accent); transform-origin: left center; }}
      .clip {{ position: absolute; inset: 0; }}
      /* Text stays in the area TikTok, Reels and Shorts all leave clear: y 288-1248, x 120-780 (below y 840). */
      .scene {{ inset: auto; left: {SAFE_LEFT}px; top: {SAFE_TOP}px; width: {SAFE_WIDTH}px; height: {SCENE_HEIGHT}px;
                display: flex; align-items: center; justify-content: center; }}
      .stack {{ display: flex; flex-direction: column; align-items: center; gap: 30px; text-align: center; width: 100%; }}
      .kicker {{ font: 800 30px var(--font-body); letter-spacing: 0.2em; color: var(--accent); text-transform: uppercase; }}
      .headline {{ font-family: var(--font-display); font-weight: 900; font-size: 84px; line-height: 1.05;
                   letter-spacing: -0.02em; color: var(--ink); text-wrap: balance; }}
      .kind-hook .headline {{ font-size: 92px; }}
      .w {{ display: inline-block; }}
      .hl {{ color: var(--accent); }}
      .body {{ font-size: 36px; line-height: 1.3; color: var(--muted); }}
      .card {{ background: var(--card); border: 3px solid var(--card-edge); border-radius: 32px; padding: 34px 36px;
               box-shadow: 0 30px 80px rgba(0,0,0,0.35); }}
      .list {{ list-style: none; display: flex; flex-direction: column; gap: 22px; width: 100%; text-align: left; }}
      .item {{ display: flex; align-items: center; gap: 22px; font: 700 38px var(--font-body); color: var(--card-ink); }}
      .num {{ flex: none; width: 60px; height: 60px; border-radius: 50%; background: var(--accent); color: #111;
              display: flex; align-items: center; justify-content: center; font: 900 32px var(--font-display); }}
      .stat {{ font-family: var(--font-display); font-weight: 900; font-size: 240px; line-height: 0.95; color: var(--accent);
               text-shadow: 0 0 80px rgba(255,255,255,0.15); }}
      .cta {{ display: flex; flex-direction: column; align-items: center; gap: 22px; }}
      .cta-label {{ font: 800 38px var(--font-body); color: var(--card-ink); text-transform: uppercase; letter-spacing: 0.12em; }}
      .pill {{ font-family: var(--font-display); font-weight: 900; font-size: 88px; color: #111; background: var(--accent);
               padding: 14px 44px; border-radius: 999px; }}
      .cap {{ inset: auto; left: {SAFE_LEFT}px; width: {SAFE_WIDTH}px; top: {CAP_TOP}px; height: {CAP_HEIGHT}px;
              display: flex; align-items: flex-end; justify-content: center; }}
      .cap-box {{ display: flex; flex-wrap: wrap; justify-content: center; gap: 4px 16px; padding: 10px 22px; border-radius: 20px;
                  background: var(--cap-bg); font-family: var(--font-display); font-weight: 900; font-size: 52px;
                  line-height: 1.1; color: var(--cap-ink); text-transform: uppercase; }}
      .cw {{ display: inline-block; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total}"
         data-width="{WIDTH}" data-height="{HEIGHT}" data-fps="{FPS}">
      <div class="grid"></div>
      <div id="glow"></div>
      <div class="progress-track"><div id="progress"></div></div>
      {"".join(sections)}
      {"".join(captions)}
      {audio}
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {chr(10).join("      " + t for t in tweens).lstrip()}
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
"""


AGENT_GUIDE = """# Elio Studio reel project (HyperFrames)

This folder is one vertical short video rendered by the HyperFrames CLI (HTML + GSAP -> MP4).

Files:
- `storyboard.json` — the approved script: scenes, on-screen text, voiceover. Do not change the words.
- `timings.json` — start/duration of each scene and word timings (seconds). Keep scene timings.
- `audio/voice.wav` — voiceover (if present). Keep the <audio id="voice"> element unchanged.
- `index.html` — the composition. This is what you improve.

HyperFrames contract (renders break without these):
1. One root element with data-composition-id="main", data-start, data-duration, data-width=1080, data-height=1920.
2. Every timed element has data-start and data-duration (seconds) and class="clip".
3. One paused GSAP root timeline registered as window.__timelines["main"]; child timelines added to it are not paused.
4. Deterministic only: no Date.now(), no Math.random(), no fetch/XHR, no timers driving animation.
5. Keep all text inside the platforms' shared safe area: y 288-1248 px and x 120-888 px, narrowing to
   x 120-780 below y 840. Outside it, only background texture or decoration.

Check your work with `{hf} check` (fix every error) and look at frames with `{hf} snapshot --at 1,4,8`.
"""


def write_project(project: Path, board: Storyboard, timings: list[SceneTiming], total: float, style_id: str,
                  *, has_audio: bool, hyperframes_cmd: str) -> Path:
    project.mkdir(parents=True, exist_ok=True)
    (project / "storyboard.json").write_text(json.dumps(board.model_dump(), indent=2, ensure_ascii=False))
    (project / "timings.json").write_text(json.dumps([t.model_dump() for t in timings], indent=2))
    (project / "style.json").write_text(json.dumps(get_style(style_id), indent=2))
    (project / "meta.json").write_text(json.dumps({"id": project.name, "name": board.title[:80]}))
    (project / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": "compositions",
                                                                    "components": "compositions/components",
                                                                    "assets": "assets"}}, indent=2))
    guide = AGENT_GUIDE.replace("{hf}", hyperframes_cmd)
    (project / "CLAUDE.md").write_text(guide)
    (project / "AGENTS.md").write_text(guide)
    index = project / "index.html"
    index.write_text(build_index_html(board, timings, total, style_id, has_audio=has_audio))
    return index
