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
    tokens: list[list] = []  # [text, is_hl, glued_to_previous]
    prev_end_space = True
    for chunk, is_hl in pieces:
        if not chunk:
            continue
        for n, word in enumerate(chunk.split()):
            glued = n == 0 and not chunk[0].isspace() and not prev_end_space and bool(tokens)
            tokens.append([word, is_hl, glued])
        prev_end_space = chunk[-1].isspace()
    words: list[str] = []
    for text, is_hl, glued in tokens:
        span = f'<span class="{"hl" if is_hl else "nohl"}">{_esc(text)}</span>' if glued else None
        if glued and words:
            # e.g. "build" + "," stays one unit so punctuation never wraps onto its own line
            words[-1] = words[-1][:-len("</span>")] + span + "</span>"
        else:
            words.append(f'<span class="w{" hl" if is_hl else ""}">{_esc(text)}</span>')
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


def _caption_groups(timings: list[SceneTiming], size: int = CAPTION_GROUP) -> list[list[tuple[str, float, float]]]:
    groups = []
    for timing in timings:
        words = timing.words
        chunk = [words[i:i + size] for i in range(0, len(words), size)]
        if len(chunk) > 1 and len(chunk[-1]) == 1:  # never leave one word alone on screen
            last = chunk.pop()
            chunk[-1] = chunk[-1] + last
        groups.extend(chunk)
    return groups


MIN_CAPTION_SEC = 0.8


def _cube(x: int, y: int, size: int, top: str, side: str, dark: str) -> str:
    half = size // 2
    face = f"position:absolute;inset:0;border:5px solid #1b1b1b;"
    return (f'<div class="float cube-wrap" style="left:{x}px;top:{y}px;width:{size}px;height:{size}px">'
            f'<div class="cube">'
            f'<div style="{face}background:{side};transform:translateZ({half}px)"></div>'
            f'<div style="{face}background:{dark};transform:rotateY(90deg) translateZ({half}px)"></div>'
            f'<div style="{face}background:{top};transform:rotateX(90deg) translateZ({half}px)"></div>'
            f'</div></div>')


def _decor(style: dict, total: float) -> tuple[str, str, list[str]]:
    """Background layer for a style: (html, css, gsap tweens). Text never goes here, so it can use the
    whole frame; everything is deterministic."""
    kind = style.get("decor", "grid")
    loops = max(int((total - 1.2) / 2.4), 1)  # leave room for staggers so nothing runs past the end
    if kind == "blocks":
        cubes = [(60, 330, 120), (920, 430, 110), (0, 1010, 90), (950, 1120, 100), (170, 1360, 120),
                 (790, 1340, 130), (480, 1430, 100)]
        html_ = (
            '<div class="sun"></div>'
            '<div class="float cloud" style="left:110px;top:175px;width:240px"></div>'
            '<div class="float cloud" style="left:560px;top:250px;width:190px"></div>'
            + "".join(_cube(x, y, s, "#5fbf3a", "#9a6b3f", "#7a522e") for x, y, s in cubes)
            + '<div class="ground"></div>'
        )
        css = """
          #root { background: linear-gradient(180deg, var(--bg1) 0%, var(--bg2) 75%); }
          .sun { position: absolute; left: 820px; top: 140px; width: 150px; height: 150px; background: #ffe066;
                 border: 6px solid #1b1b1b; box-shadow: 0 0 0 18px rgba(255,224,102,0.35); }
          .cloud { position: absolute; height: 70px; background: #ffffff; border-radius: 12px;
                   box-shadow: 40px -30px 0 -6px #ffffff, -30px -20px 0 -10px #ffffff; opacity: 0.95; }
          .cube-wrap { position: absolute; perspective: 900px; }
          .cube { position: absolute; inset: 0; transform-style: preserve-3d; transform: rotateX(-28deg) rotateY(40deg); }
          .ground { position: absolute; left: 0; right: 0; top: 1580px; bottom: 0;
                    background: linear-gradient(180deg, #5fbf3a 0 70px, #1b1b1b 70px 76px, #9a6b3f 76px);
                    border-top: 6px solid #1b1b1b; }
        """
        tweens = [f'tl.to(".float", {{y: -26, duration: 1.2, yoyo: true, repeat: {loops * 2 - 1}, '
                  f'ease: "sine.inOut", stagger: 0.17}}, 0);',
                  f'tl.to(".cloud", {{x: 60, duration: {total:.3f}, ease: "none"}}, 0);']
        return html_, css, tweens
    if kind == "mandala":
        dots = []
        for i in range(15):
            x = 60 + i * 68
            y = 70 + 110 * (1 - ((x - 540) / 480) ** 2)
            dots.append(f'<div class="lamp" style="left:{x - 14}px;top:{y:.0f}px"></div>')
        html_ = ('<div class="string"></div>' + "".join(dots) +
                 '<div id="mandala"></div><div class="mandala-ring"></div>')
        css = """
          #root { background: radial-gradient(90% 60% at 50% 40%, var(--bg2), var(--bg1)); }
          #mandala { position: absolute; left: 160px; top: 380px; width: 760px; height: 760px; border-radius: 50%;
                     opacity: 0.22;
                     background:
                       radial-gradient(circle, transparent 0 18%, var(--accent) 18.5% 19.5%, transparent 20% 34%,
                                       var(--accent) 34.5% 35.5%, transparent 36% 52%, var(--accent) 52.5% 53.5%, transparent 54%),
                       repeating-conic-gradient(var(--accent) 0 3deg, transparent 3deg 15deg); }
          .mandala-ring { position: absolute; left: 240px; top: 460px; width: 600px; height: 600px; border-radius: 50%;
                          border: 3px dashed rgba(255,176,0,0.35); }
          .string { position: absolute; left: 40px; right: 40px; top: 60px; height: 140px;
                    border-bottom: 3px solid rgba(255,176,0,0.55); border-radius: 0 0 50% 50%; }
          .lamp { position: absolute; width: 28px; height: 28px; border-radius: 50%; background: #ffd27a;
                  box-shadow: 0 0 24px 8px rgba(255,176,0,0.7); }
        """
        tweens = [f'tl.to("#mandala", {{rotation: {int(total * 6)}, duration: {total:.3f}, ease: "none"}}, 0);',
                  f'tl.to(".mandala-ring", {{rotation: -{int(total * 10)}, duration: {total:.3f}, ease: "none"}}, 0);',
                  f'tl.to(".lamp", {{opacity: 0.35, duration: 0.6, yoyo: true, repeat: {loops * 4 - 1}, '
                  f'ease: "sine.inOut", stagger: {{each: 0.12, from: "center"}}}}, 0);']
        return html_, css, tweens
    if kind == "terminal":
        html_ = ('<div class="term"><div class="term-bar"><i></i><i></i><i></i></div></div>'
                 '<div class="scan"></div>')
        css = """
          #root { background: radial-gradient(100% 70% at 50% 35%, var(--bg2), var(--bg1)); }
          .term { position: absolute; left: 60px; right: 60px; top: 190px; height: 1120px; border-radius: 22px;
                  border: 2px solid rgba(57,255,136,0.35); background: rgba(0,0,0,0.35);
                  box-shadow: 0 0 120px rgba(57,255,136,0.12) inset; }
          .term-bar { height: 64px; display: flex; align-items: center; gap: 14px; padding: 0 26px;
                      border-bottom: 2px solid rgba(57,255,136,0.25); color: var(--muted);
                      font: 600 24px var(--font-body); }
          .term-bar i { width: 18px; height: 18px; border-radius: 50%; background: #2d6b45; }
          .scan { position: absolute; inset: 0; pointer-events: none; opacity: 0.35;
                  background: repeating-linear-gradient(0deg, rgba(0,0,0,0.5) 0 2px, transparent 2px 6px); }
          .headline::after { content: "\\2588"; color: var(--accent); margin-left: 10px; font-size: 0.8em; }
        """
        tweens = [f'tl.fromTo(".scan", {{backgroundPositionY: 0}}, {{backgroundPositionY: 600, '
                  f'duration: {total:.3f}, ease: "none"}}, 0);']
        return html_, css, tweens
    if kind == "film":
        grain = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'>"
                 "<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' seed='7'/>"
                 "</filter><rect width='300' height='300' filter='url(%23n)'/></svg>")
        html_ = ('<div id="leak"></div><div id="grain"></div><div class="vignette"></div>'
                 '<div class="bar top"></div><div class="bar bottom"></div>')
        css = f"""
          #root {{ background: radial-gradient(80% 60% at 50% 45%, var(--bg2), var(--bg1)); }}
          #leak {{ position: absolute; left: -200px; top: 300px; width: 900px; height: 900px; border-radius: 50%;
                   background: radial-gradient(circle, rgba(217,164,65,0.35), transparent 65%); }}
          #grain {{ position: absolute; inset: -40px; opacity: 0.13; background-image: url("{grain}"); }}
          .vignette {{ position: absolute; inset: 0; background: radial-gradient(75% 60% at 50% 50%, transparent 55%, rgba(0,0,0,0.75)); }}
          .bar {{ position: absolute; left: 0; right: 0; height: 170px; background: #000; }}
          .bar.top {{ top: 0; }} .bar.bottom {{ bottom: 0; }}
        """
        tweens = [f'tl.to("#leak", {{x: 520, y: 200, duration: {total:.3f}, ease: "sine.inOut"}}, 0);',
                  f'tl.to("#grain", {{x: 30, y: -20, duration: 0.12, yoyo: true, repeat: {max(int(total / 0.12) - 2, 0)}, '
                  f'ease: "steps(1)"}}, 0);']
        return html_, css, tweens
    if kind == "paper":
        html_ = ('<div class="lines"></div><div class="margin"></div>'
                 '<svg class="doodle" style="left:60px;top:1330px" width="260" height="200" viewBox="0 0 260 200">'
                 '<path class="draw" d="M20 150 C 70 40, 150 40, 200 110 M200 110 l-34 -6 M200 110 l4 -34" /></svg>'
                 '<svg class="doodle" style="left:820px;top:170px" width="200" height="200" viewBox="0 0 200 200">'
                 '<path class="draw" d="M100 20 L122 78 L184 80 L134 116 L152 176 L100 140 L48 176 L66 116 L16 80 L78 78 Z" /></svg>')
        css = """
          #root { background: var(--bg2); }
          .lines { position: absolute; inset: 0;
                   background: repeating-linear-gradient(180deg, transparent 0 62px, rgba(70,120,200,0.28) 62px 64px); }
          .margin { position: absolute; top: 0; bottom: 0; left: 96px; width: 3px; background: rgba(214,69,61,0.6); }
          .doodle { position: absolute; overflow: visible; }
          .draw { fill: none; stroke: #c23a32; stroke-width: 7; stroke-linecap: round; stroke-linejoin: round;
                  stroke-dasharray: 900; stroke-dashoffset: 900; }
        """
        tweens = ['tl.to(".draw", {strokeDashoffset: 0, duration: 1.4, ease: "power2.inOut", stagger: 0.5}, 0.2);']
        return html_, css, tweens
    if kind == "panel":  # the skin's own drawn background, with a slow light so it is never frozen
        return ('<div id="glow"></div>', f"""
      #root {{ background: {style["panel"]}; }}
      #glow {{ position: absolute; left: 290px; top: 360px; width: 500px; height: 500px; border-radius: 50%;
              background: var(--accent); filter: blur(160px); opacity: 0.16; }}
    """, [f'tl.fromTo("#glow", {{x: -120, y: 0}}, {{x: 120, y: 260, duration: {total:.3f}, ease: "sine.inOut"}}, 0);'])
    # default: grid + moving glow
    html_ = '<div class="grid"></div><div id="glow"></div>'
    css = """
      .grid { position: absolute; inset: 0; opacity: 0.18;
              background-image: linear-gradient(var(--muted) 1px, transparent 1px), linear-gradient(90deg, var(--muted) 1px, transparent 1px);
              background-size: 72px 72px; }
      #glow { position: absolute; left: 290px; top: 360px; width: 500px; height: 500px; border-radius: 50%;
              background: var(--accent); filter: blur(160px); opacity: 0.35; }
    """
    return html_, css, [f'tl.fromTo("#glow", {{x: -120, y: 0}}, {{x: 120, y: 260, duration: {total:.3f}, ease: "sine.inOut"}}, 0);']


def _word_tween(motion: str, sid: str, t: float) -> str:
    if motion == "bounce":
        return (f'tl.fromTo("#{sid} .w", {{y: -260, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.7, stagger: 0.08, '
                f'ease: "bounce.out"}}, {t + 0.05:.3f});')
    if motion == "type":
        return (f'tl.fromTo("#{sid} .w", {{opacity: 0}}, {{opacity: 1, duration: 0.01, stagger: 0.09, '
                f'ease: "none"}}, {t + 0.1:.3f});')
    if motion == "drift":
        return (f'tl.fromTo("#{sid} .w", {{opacity: 0, y: 20, scale: 1.06}}, {{opacity: 1, y: 0, scale: 1, '
                f'duration: 0.9, stagger: 0.1, ease: "power2.out"}}, {t + 0.05:.3f});')
    if motion == "pop":
        return (f'tl.fromTo("#{sid} .w", {{scale: 0, rotation: -8, opacity: 0}}, {{scale: 1, rotation: 0, opacity: 1, '
                f'duration: 0.45, stagger: 0.06, ease: "back.out(2.6)"}}, {t + 0.05:.3f});')
    return (f'tl.fromTo("#{sid} .w", {{y: 80, opacity: 0, filter: "blur(10px)"}}, {{y: 0, opacity: 1, '
            f'filter: "blur(0px)", duration: 0.45, stagger: 0.06, ease: "power4.out"}}, {t + 0.05:.3f});')


PREVIEW_SHIM = """
    <script>
      /* Browser preview only (not used for renders): HyperFrames normally shows/hides clips. */
      (function () {
        const tl = window.__timelines["main"];
        const clips = Array.from(document.querySelectorAll(".clip"));
        function sync() {
          const t = tl.time();
          clips.forEach(function (el) {
            const s = parseFloat(el.dataset.start), d = parseFloat(el.dataset.duration);
            el.style.visibility = t >= s && t < s + d ? "visible" : "hidden";
          });
        }
        tl.eventCallback("onUpdate", sync);
        tl.eventCallback("onComplete", function () { tl.restart(); });
        sync();
        tl.play(0);
      })();
    </script>"""


def _font_faces(style: dict) -> str:
    """Declare the named (system) fonts explicitly so the renderer resolves them instead of guessing."""
    names: list[str] = []
    for stack in (style["font_display"], style["font_body"]):
        for name in re.findall(r"'([^']+)'", stack):
            if name not in names:
                names.append(name)
    return "\n      ".join(f"@font-face {{ font-family: '{n}'; src: local('{n}'); }}" for n in names)


def build_index_html(board: Storyboard, timings: list[SceneTiming], total: float, style_id: str,
                     *, has_audio: bool, caption_words: int = CAPTION_GROUP, caption_upper: bool = True,
                     preview: bool = False) -> str:
    style = get_style(style_id)
    c = style["colors"]
    cap = style["caption"]
    motion = style.get("motion", "rise")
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
            ("w", _word_tween(motion, sid, t)),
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

    groups = _caption_groups(timings, caption_words) if caption_words > 0 else []
    scene_ends = [t.start + t.duration for t in timings]
    for g, group in enumerate(groups):
        if not group:
            continue
        g_start, g_end = group[0][1], group[-1][2]
        # Hold short groups long enough to read, without overlapping the next group or leaving the scene.
        limit = groups[g + 1][0][1] if g + 1 < len(groups) and groups[g + 1] else total
        limit = min([limit] + [e for e in scene_ends if e > g_start])
        g_end = max(g_end, min(g_start + MIN_CAPTION_SEC, limit))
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

    decor_html, decor_css, decor_tweens = _decor(style, total)
    tweens = [f'tl.fromTo("#progress", {{scaleX: 0}}, {{scaleX: 1, duration: {total:.3f}, ease: "none"}}, 0);',
              *decor_tweens, *tweens]

    audio = (f'<audio id="voice" src="audio/voice.wav" data-start="0" data-duration="{total}" '
             f'data-volume="1" data-track-index="3"></audio>') if has_audio else ""
    title = _esc(board.title)
    cap_case = "uppercase" if caption_upper else "none"

    return f"""<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={WIDTH}, height={HEIGHT}" />
    <title>{title}</title>
    <script src="{GSAP_SRC}"></script>
    <style>
      {_font_faces(style)}
      :root {{
        --bg1: {c["bg1"]}; --bg2: {c["bg2"]}; --ink: {c["ink"]}; --muted: {c["muted"]};
        --accent: {c["accent"]}; --accent-ink: {c.get("accent_ink", "#111111")};
        --card: {c["card"]}; --card-edge: {c["card_edge"]}; --card-ink: {c["card_ink"]};
        --font-display: {style["font_display"]}; --font-body: {style["font_body"]};
        --cap-bg: {cap["bg"]}; --cap-ink: {cap["ink"]};
      }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden; background: var(--bg1); }}
      #root {{ position: relative; width: 100%; height: 100%; overflow: hidden;
               background: radial-gradient(120% 80% at 50% 20%, var(--bg2), var(--bg1)); font-family: var(--font-body); }}
      {decor_css}
      .progress-track {{ position: absolute; left: 80px; right: 80px; top: 110px; height: 8px; border-radius: 8px; background: rgba(255,255,255,0.15); z-index: 5; }}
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
      .headline .nohl {{ color: var(--ink); background: none; padding: 0; }}
      .body {{ font-size: 36px; line-height: 1.3; color: var(--muted); }}
      .card {{ background: var(--card); border: 3px solid var(--card-edge); border-radius: 32px; padding: 34px 36px;
               box-shadow: 0 30px 80px rgba(0,0,0,0.35); }}
      .list {{ list-style: none; display: flex; flex-direction: column; gap: 22px; width: 100%; text-align: left; }}
      .item {{ display: flex; align-items: center; gap: 22px; font: 700 38px var(--font-body); color: var(--card-ink); }}
      .num {{ flex: none; width: 60px; height: 60px; border-radius: 50%; background: var(--accent); color: var(--accent-ink);
              display: flex; align-items: center; justify-content: center; font: 900 32px var(--font-display); }}
      .stat {{ font-family: var(--font-display); font-weight: 900; font-size: 240px; line-height: 0.95; color: var(--accent);
               text-shadow: 0 0 80px rgba(255,255,255,0.15); }}
      .cta {{ display: flex; flex-direction: column; align-items: center; gap: 22px; }}
      .cta-label {{ font: 800 38px var(--font-body); color: var(--card-ink); text-transform: uppercase; letter-spacing: 0.12em; }}
      .pill {{ font-family: var(--font-display); font-weight: 900; font-size: 88px; color: var(--accent-ink); background: var(--accent);
               padding: 14px 44px; border-radius: 999px; }}
      .cap {{ inset: auto; left: {SAFE_LEFT}px; width: {SAFE_WIDTH}px; top: {CAP_TOP}px; height: {CAP_HEIGHT}px;
              display: flex; align-items: flex-end; justify-content: center; }}
      .cap-box {{ display: flex; flex-wrap: wrap; justify-content: center; gap: 4px 16px; padding: 10px 22px; border-radius: 20px;
                  background: var(--cap-bg); font-family: var(--font-display); font-weight: 900; font-size: 52px;
                  line-height: 1.1; color: var(--cap-ink); text-transform: {cap_case}; }}
      .cw {{ display: inline-block; }}
      {style.get("extra_css", "")}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total}"
         data-width="{WIDTH}" data-height="{HEIGHT}" data-fps="{FPS}">
      {decor_html}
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
    </script>{PREVIEW_SHIM if preview else ""}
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
                  *, has_audio: bool, hyperframes_cmd: str, caption_words: int = CAPTION_GROUP,
                  caption_upper: bool = True) -> Path:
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
    index.write_text(build_index_html(board, timings, total, style_id, has_audio=has_audio,
                                      caption_words=caption_words, caption_upper=caption_upper))
    return index


# Short sample storyboards so each style can be previewed live in the browser before a reel is made.
_SAMPLES: dict[str, tuple[str, str, list[str], str, str]] = {
    # style: (hook headline, highlight, list items, stat, cta keyword)
    "kinetic": ("Nobody edits reels like this", "edits", ["Write the hook", "Code the scenes", "Render in one click"], "0", "TRICKS"),
    "blueprint": ("Plan a week in 10 minutes", "10 minutes", ["Pick 3 ideas", "Batch the scripts", "Schedule it"], "7", "PLAN"),
    "blocky": ("Your first build, done right", "build", ["Start small", "Add one rule", "Test with friends"], "4", "BUILD"),
    "desi": ("Ek habit ne sab badal diya", "habit", ["Roz 20 minute", "Ek hi topic", "Consistency first"], "30", "HABIT"),
    "terminal": ("Claude can edit your video", "edit", ["claude init", "write the scenes", "render --draft"], "1", "PROMPT"),
    "documentary": ("One decision built an empire", "decision", ["A garage", "A bet", "A billion views"], "1B", "STORY"),
    "notebook": ("Learn anything twice as fast", "twice", ["Read once", "Explain it", "Test yourself"], "2x", "LEARN"),
}


def _example_storyboard(style_id: str) -> Storyboard | None:
    """A catalogue style previews with the first lines of its own example script."""
    from orchestrator.studio.edit import make_card
    from orchestrator.studio.recipes import load_all
    from orchestrator.studio.schemas import Scene

    recipe = load_all().get(style_id)
    if recipe is None or recipe.example is None:
        return None
    lines = [s for s in re.split(r"(?<=[.!?])\s+", recipe.example.script) if len(s.split()) >= 3][:4]
    cta = get_style(style_id)["sample_prompt"].rpartition("keyword: ")[2].strip()
    scenes = [make_card(line, k, hook=k == 0) for k, line in enumerate(lines)]
    scenes.append(Scene(kind="cta", kicker="WANT IT?", headline=f"Comment {cta}", highlight=cta,
                        voiceover=f"Comment {cta.lower()} below"))
    return Storyboard(title=scenes[0].headline, cta_keyword=cta, caption=scenes[0].headline, hashtags=["shorts"],
                      scenes=scenes)


def sample_storyboard(style_id: str) -> Storyboard:
    from orchestrator.studio.schemas import Scene

    if style_id not in _SAMPLES:
        board = _example_storyboard(style_id)
        if board is not None:
            return board
    hook, hl, items, stat, cta = _SAMPLES.get(style_id, _SAMPLES["kinetic"])
    return Storyboard(
        title=hook, cta_keyword=cta, caption=hook, hashtags=["shorts"],
        scenes=[
            Scene(kind="hook", kicker="WAIT", headline=hook, highlight=hl, voiceover=hook),
            Scene(kind="list", kicker="THE PLAN", headline="Three simple steps", highlight="Three",
                  items=items, voiceover=", ".join(items)),
            Scene(kind="stat", kicker="RESULT", headline="Every single time", highlight="time", stat=stat,
                  voiceover=f"{stat}, every single time"),
            Scene(kind="cta", kicker="WANT IT?", headline=f"Comment {cta}", highlight=cta,
                  voiceover=f"Comment {cta.lower()} below"),
        ],
    )


def preview_html(style_id: str) -> str:
    """A silent, looping live preview of a style (browser only; never rendered)."""
    from orchestrator.studio.voice import silent_timings

    board = sample_storyboard(style_id)
    timings, total = silent_timings(board, min_scene=2.6)
    return build_index_html(board, timings, total, style_id, has_audio=False, preview=True)
