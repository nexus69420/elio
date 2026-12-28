"""Editor composition: an `Edit` (cuts + lines + design) -> HyperFrames index.html over the creator's media.

Layers, bottom to top: style background, picture-in-picture panels, the speaker (#cam > #zoom > one <video>
per kept piece), cards / split panels / B-roll / explainers, captions. Re-framing moves #cam with transforms,
camera moves scale #zoom, so the two never fight. Everything is deterministic for the renderer.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Optional

from orchestrator.studio.composition import (FPS, GSAP_SRC, HEIGHT, MIN_CAPTION_SEC, WIDTH, _font_faces,
                                             _scene_inner, _word_tween)
from orchestrator.studio.edit import Timeline, build_timeline, is_kept
from orchestrator.studio.media import SFX
from orchestrator.studio.schemas import Asset, Edit, Reel
from orchestrator.studio.recipes import get_recipe
from orchestrator.studio.styles import get_style

GRADE_FILTERS = {
    "original": "none",
    "clean": "contrast(1.04) saturate(1.06) brightness(1.02)",
    "punch": "contrast(1.16) saturate(1.28)",
    "warm": "sepia(0.18) saturate(1.15) contrast(1.05) hue-rotate(-6deg)",
    "cool": "saturate(1.05) contrast(1.06) hue-rotate(8deg) brightness(1.02)",
    "film": "contrast(1.1) saturate(0.82) sepia(0.14)",
    "mono": "grayscale(1) contrast(1.15)",
    "night": "saturate(1.2) contrast(1.14) brightness(0.92) hue-rotate(-12deg)",
}
GRADE_LABELS = {"original": "Original", "clean": "Clean", "punch": "Creator punch", "warm": "Warm",
                "cool": "Cool tech", "film": "Film", "mono": "Mono", "night": "Night"}

CAM_FULL = {"x": 0, "y": 0, "scale": 1, "clipPath": "inset(0px 0px 0px 0px round 0px)"}
CAM_SPLIT = {"x": 0, "y": 480, "scale": 1, "clipPath": "inset(480px 0px 480px 0px round 0px)"}
CAM_PIP = {"x": 716, "y": 300, "scale": 0.3, "clipPath": "inset(0px 0px 0px 0px round 120px)"}


def _esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def _js(obj: dict) -> str:
    return json.dumps(obj)


def _late(code: str) -> str:
    """A fromTo that starts after 0 must not paint its "from" state at load (it would hide other lines)."""
    return code.replace("}, {", "}, {immediateRender: false, ", 1)


def _asset(reel: Reel, asset_id: str) -> Optional[Asset]:
    return next((a for a in reel.assets if a.id == asset_id), None)


def _media_el(asset: Asset, start: float, dur: float, cls: str, el_id: str) -> str:
    common = f'id="{el_id}" class="clip {cls}" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="3"'
    if asset.kind == "video":
        dur = min(dur, asset.duration or dur)
        common = (f'id="{el_id}" class="clip {cls}" data-start="{start:.3f}" data-duration="{dur:.3f}" '
                  f'data-track-index="3" data-media-start="0"')
        return f'<video {common} src="{_esc(asset.path)}" muted playsinline></video>'
    return f'<img {common} src="{_esc(asset.path)}" alt="" />'


def _caption_groups(edit: Edit, tl: Timeline) -> list[tuple[list[tuple[str, float, float]], float]]:
    """Per line, kept words in output time grouped for captions; each group with the time it must end by."""
    out = []
    for line, span in zip(edit.lines, tl.line_spans):
        if span is None:
            continue
        words = [(edit.words[i].text, *tl.word_times[i]) for i in range(line.first, line.last + 1)
                 if i in tl.word_times]
        size = edit.caption_words
        chunks: list[list[tuple[str, float, float]]] = []
        for word in words:  # a group closes at `size` words, but only once it has been on screen long enough
            if chunks and (len(chunks[-1]) < size or chunks[-1][-1][2] - chunks[-1][0][1] < 0.6) \
                    and len(chunks[-1]) < size + 1:
                chunks[-1].append(word)
            else:
                chunks.append([word])
        if len(chunks) > 1 and (len(chunks[-1]) == 1 or chunks[-1][-1][2] - chunks[-1][0][1] < 0.6):
            last = chunks.pop()
            chunks[-1] = chunks[-1] + last
        out += [(c, span[1]) for c in chunks if c]
    return out


def build_footage_html(reel: Reel, *, source_duration: float, preview: bool = False) -> tuple[str, Timeline]:
    edit = reel.edit
    if edit is None:
        raise ValueError("This video has no edit yet")
    style = get_style(reel.style)
    c = dict(style["colors"])
    if edit.accent:
        c["accent"] = edit.accent
    cap = style["caption"]
    motion = style.get("motion", "rise")
    tl = build_timeline(edit, source_duration)
    total = tl.total
    if total <= 0:
        raise ValueError("Everything is cut. Restore some words in Trim.")
    source = _asset(reel, edit.source)
    has_face = reel.mode == "talking_head" and source is not None and source.kind == "video"
    grade = GRADE_FILTERS.get(edit.grade, "none")

    tweens: list[str] = []
    under: list[str] = []
    over: list[str] = []
    media: list[str] = []
    sfx: list[tuple[str, float]] = []

    # --- the speaker / the voice
    if source is not None:
        for n, seg in enumerate(tl.segments):
            attrs = (f'id="seg{n}" class="clip" data-start="{seg.start:.3f}" data-duration="{seg.duration:.3f}" '
                     f'data-media-start="{seg.media_start:.3f}" data-track-index="0"')
            if has_face:
                media.append(f'<video {attrs} src="{_esc(source.path)}" data-has-audio="true" playsinline></video>')
            else:
                media.append(f'<audio {attrs} src="{_esc(source.path)}" data-volume="1"></audio>')
    if has_face:
        tweens.append(f'tl.set("#cam", {_js({**CAM_FULL, "transformOrigin": "0px 0px"})}, 0);')

    prev_layout = ""
    for n, (line, span) in enumerate(zip(edit.lines, tl.line_spans)):
        if span is None:
            continue
        ls, le = span
        dur = le - ls
        oid = f"o{n}"
        layout = line.layout
        broll = _asset(reel, line.broll) if line.broll else None
        if layout == "broll" and broll is None:
            layout = "explainer" if not has_face else "face"
        if not has_face and layout not in ("broll", "explainer"):
            layout = "explainer"
        card = line.card
        inner = _scene_inner(card, "") if card is not None else ""

        # re-frame the speaker for this line
        if has_face:
            state = CAM_SPLIT if layout == "split" else CAM_PIP if layout == "pip" else CAM_FULL
            ease = 0.0 if ls == 0 else 0.35
            tweens.append(f'tl.to("#cam", {_js({**state, "duration": ease, "ease": "power3.inOut"})}, {ls:.3f});')
            if layout in ("face", "popin"):
                if line.camera == "push":
                    tweens.append(f'tl.fromTo("#zoom", {{scale: 1}}, {{scale: 1.08, duration: {dur:.3f}, '
                                  f'ease: "none", immediateRender: false}}, {ls:.3f});')
                elif line.camera == "pull":
                    tweens.append(f'tl.fromTo("#zoom", {{scale: 1.1}}, {{scale: 1, duration: {dur:.3f}, '
                                  f'ease: "none", immediateRender: false}}, {ls:.3f});')
                else:
                    tweens.append(f'tl.set("#zoom", {{scale: 1}}, {ls:.3f});')
                    if line.camera == "punch" and line.zoom_word in tl.word_times:
                        tw = tl.word_times[line.zoom_word][0]
                        back = min(tw + 0.7, le - 0.3)
                        if back > tw + 0.15:
                            tweens.append(f'tl.to("#zoom", {{scale: 1.16, duration: 0.12, ease: "power3.out"}}, {tw:.3f});')
                            tweens.append(f'tl.to("#zoom", {{scale: 1, duration: 0.3, ease: "power2.inOut"}}, {back:.3f});')
                            sfx.append(("tick", tw))
            else:
                tweens.append(f'tl.set("#zoom", {{scale: 1}}, {ls:.3f});')

        out_at = max(le - 0.3, ls + 0.2)
        if layout == "popin" and card is not None:
            over.append(f'<div id="{oid}" class="clip ov popin" data-start="{ls:.3f}" data-duration="{dur:.3f}" '
                        f'data-track-index="4"><div class="scrim-top"></div><div class="glass">{inner}</div></div>')
            tweens.append(f'tl.fromTo("#{oid} .glass", {{y: -50, opacity: 0, scale: 0.94}}, {{y: 0, opacity: 1, scale: 1, '
                          f'duration: 0.45, ease: "back.out(1.7)", immediateRender: false}}, {ls + 0.05:.3f});')
            tweens.append(f'tl.to("#{oid} .glass", {{opacity: 0, y: -24, duration: 0.25, ease: "power2.in"}}, {out_at:.3f});')
            sfx.append(("pop", ls + 0.05))
        elif layout == "split" and card is not None:
            over.append(f'<div id="{oid}" class="clip ov split" data-start="{ls:.3f}" data-duration="{dur:.3f}" '
                        f'data-track-index="4"><div class="panel-top"><div class="grid-lite"></div>'
                        f'<div class="split-inner">{inner}</div></div></div>')
            if ls > 0:  # the opening frame starts fully framed (it is also the thumbnail)
                tweens.append(f'tl.fromTo("#{oid} .panel-top", {{yPercent: -100}}, {{yPercent: 0, duration: 0.4, '
                              f'ease: "power3.out", immediateRender: false}}, {ls:.3f});')
        elif layout == "pip":
            if broll:  # the visual goes underneath the card text
                under.append(_media_el(broll, ls, dur, "pip-media", f"{oid}m"))
            scrim = '<div class="pip-scrim"></div>' if broll else ""
            under.append(f'<div id="{oid}" class="clip ov pip{" has-media" if broll else ""}" data-start="{ls:.3f}" '
                         f'data-duration="{dur:.3f}" data-track-index="2"><div class="grid-lite"></div>{scrim}'
                         f'<div class="pip-inner">{inner}</div></div>')
        elif layout == "broll" and broll is not None:
            over.append(_media_el(broll, ls, dur, "broll-media", f"{oid}m"))
            if broll.kind == "image":
                tweens.append(f'tl.fromTo("#{oid}m", {{scale: 1.02}}, {{scale: 1.14, duration: {dur:.3f}, '
                              f'ease: "none", immediateRender: false}}, {ls:.3f});')
        elif layout == "explainer" and card is not None:
            over.append(f'<div id="{oid}" class="clip ov explainer" data-start="{ls:.3f}" data-duration="{dur:.3f}" '
                        f'data-track-index="4"><div class="grid-lite"></div><div class="glow"></div>'
                        f'<div class="ex-inner">{inner}</div></div>')
            tweens.append(f'tl.fromTo("#{oid} .glow", {{x: -120}}, {{x: 120, duration: {dur:.3f}, ease: "sine.inOut", '
                          f'immediateRender: false}}, {ls:.3f});')

        if card is not None and layout in ("popin", "split", "pip", "explainer"):
            for cls, code in (
                ("kicker", f'tl.fromTo("#{oid} .kicker", {{y: 30, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.3}}, {ls + 0.1:.3f});'),
                ("w", _word_tween(motion, oid, ls + 0.05)),
                ("stat", f'tl.fromTo("#{oid} .stat", {{opacity: 0, scale: 0.4}}, {{opacity: 1, scale: 1, duration: 0.5, ease: "back.out(2)"}}, {ls + 0.15:.3f});'),
                ("item", f'tl.fromTo("#{oid} .item", {{opacity: 0, x: -40}}, {{opacity: 1, x: 0, duration: 0.3, stagger: 0.15}}, {ls + 0.4:.3f});'),
            ):
                if re.search(rf'class="[^"]*\b{cls}\b', inner):
                    tweens.append(_late(code))

        if layout != prev_layout and ls > 0.2:
            sfx.append(("whoosh", max(ls - 0.15, 0.0)))
        prev_layout = layout

    # --- captions
    captions: list[str] = []
    if edit.caption != "none":
        groups = _caption_groups(edit, tl)
        for g, (group, line_end) in enumerate(groups):
            g_start, g_end = group[0][1], group[-1][2]
            limit = groups[g + 1][0][0][1] if g + 1 < len(groups) else total
            g_end = max(g_end, min(g_start + MIN_CAPTION_SEC, limit, line_end))
            spans = []
            for w, (word, w_start, w_end) in enumerate(group):
                wid = f"c{g}_{w}"
                spans.append(f'<span id="{wid}" class="cw">{_esc(word)}</span>')
                if edit.caption == "karaoke":
                    tweens.append(f'tl.fromTo("#{wid}", {{opacity: 0, y: 14}}, {{opacity: 1, y: 0, duration: 0.12, '
                                  f'immediateRender: false}}, {w_start:.3f});')
                if edit.caption in ("bold", "boxed", "karaoke"):
                    tweens.append(f'tl.set("#{wid}", {{color: "{c["accent"] if edit.caption != "boxed" else cap["active"]}"}}, {w_start:.3f});')
                    tweens.append(f'tl.set("#{wid}", {{color: "{"#ffffff" if edit.caption != "boxed" else cap["ink"]}"}}, {w_end:.3f});')
            captions.append(f'<div id="cap{g}" class="clip cap cap-{edit.caption}" data-start="{g_start:.3f}" '
                            f'data-duration="{max(g_end - g_start, 0.2):.3f}" data-track-index="5">'
                            f'<div class="cap-box">{" ".join(spans)}</div></div>')
            if edit.caption == "karaoke":
                tweens.append(f'tl.set("#cap{g} .cw", {{opacity: 0}}, 0);')

    # --- sound
    audio: list[str] = []
    sound = get_recipe(reel.style).sound  # which effect the style plays on which event
    swap = {"whoosh": sound.layout_change, "pop": sound.card, "tick": sound.punch}
    sfx = [(swap.get(name, name), at) for name, at in sfx]
    sfx = [(name, at) for name, at in sfx if name != "none"]
    if edit.sfx:
        seen: list[float] = []
        for n, (name, at) in enumerate(sorted(sfx, key=lambda x: x[1])):
            if any(abs(at - s) < 0.25 for s in seen) or at >= total - 0.1:
                continue
            seen.append(at)
            length = min(SFX[name][1], total - at)
            vol = {"whoosh": 0.35, "pop": 0.5, "tick": 0.35, "riser": 0.4}[name]
            audio.append(f'<audio id="sfx{n}" src="sfx/{name}.wav" data-start="{at:.3f}" data-duration="{length:.3f}" '
                         f'data-volume="{vol}" data-track-index="6"></audio>')
    music = _asset(reel, edit.music) if edit.music else None
    if music is not None and edit.music_volume > 0:
        length = min(total, music.duration or total)
        audio.append(f'<audio id="music" src="{_esc(music.path)}" data-start="0" data-duration="{length:.3f}" '
                     f'data-volume="{edit.music_volume:.2f}" data-fade-out="{min(1.0, length / 4):.2f}" '
                     f'data-track-index="7"></audio>')

    cam = (f'<div id="cam"><div id="zoom">{"".join(media)}</div></div>' if has_face else "".join(media))
    cap_case = "uppercase" if edit.caption in ("bold", "karaoke") else "none"
    shim = PREVIEW_SHIM if preview else ""
    page = f"""<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={WIDTH}, height={HEIGHT}" />
    <title>{_esc(reel.prompt[:80])}</title>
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
      html, body {{ width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden; background: #000; }}
      #root {{ position: relative; width: 100%; height: 100%; overflow: hidden; font-family: var(--font-body);
               background: {"#000" if has_face else "radial-gradient(120% 80% at 50% 20%, var(--bg2), var(--bg1))"}; }}
      .clip {{ position: absolute; inset: 0; }}
      #cam {{ position: absolute; left: 0; top: 0; width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden; z-index: 2;
              will-change: transform; }}
      #zoom {{ position: absolute; inset: 0; transform-origin: 50% 40%; }}
      #zoom video {{ width: 100%; height: 100%; object-fit: cover; filter: {grade}; }}
      .broll-media, .pip-media {{ width: 100%; height: 100%; object-fit: cover; filter: {grade}; }}
      .broll-media {{ z-index: 3; }}
      .pip-media {{ z-index: 0; }}
      .ov {{ z-index: 3; }}
      .ov.pip {{ z-index: 1; background: radial-gradient(120% 80% at 30% 20%, var(--bg2), var(--bg1)); }}
      .ov.pip.has-media {{ background: transparent; }}
      .pip-scrim {{ position: absolute; inset: 0; background: linear-gradient(90deg, rgba(0,0,0,0.78), rgba(0,0,0,0.25)); }}
      .grid-lite {{ position: absolute; inset: 0; opacity: 0.14;
                    background-image: linear-gradient(var(--muted) 1px, transparent 1px), linear-gradient(90deg, var(--muted) 1px, transparent 1px);
                    background-size: 72px 72px; }}
      .glow {{ position: absolute; left: 290px; top: 420px; width: 500px; height: 500px; border-radius: 50%;
               background: var(--accent); filter: blur(160px); opacity: 0.35; }}
      .scrim-top {{ position: absolute; left: 0; right: 0; top: 0; height: 980px;
                    background: linear-gradient(180deg, rgba(0,0,0,0.6), rgba(0,0,0,0)); }}
      .glass {{ position: absolute; left: 120px; top: 300px; width: 660px; padding: 34px 36px; border-radius: 34px;
                background: rgba(15,16,22,0.78); border: 2px solid rgba(255,255,255,0.14);
                box-shadow: 0 30px 80px rgba(0,0,0,0.45); backdrop-filter: blur(22px); }}
      .panel-top {{ position: absolute; left: 0; top: 0; width: {WIDTH}px; height: 960px; overflow: hidden;
                    background: radial-gradient(120% 90% at 50% 30%, var(--bg2), var(--bg1));
                    border-bottom: 6px solid var(--accent); }}
      .split-inner {{ position: absolute; left: 120px; top: 300px; width: 768px; height: 600px;
                      display: flex; align-items: center; justify-content: center; }}
      .ov.explainer {{ background: radial-gradient(120% 80% at 50% 20%, var(--bg2), var(--bg1)); }}
      .ex-inner {{ position: absolute; left: 120px; top: 300px; width: 660px; height: 740px;
                   display: flex; align-items: center; justify-content: center; }}
      .pip-inner {{ position: absolute; left: 120px; top: 300px; width: 560px; height: 760px;
                    display: flex; align-items: center; }}
      .stack {{ display: flex; flex-direction: column; align-items: center; gap: 26px; text-align: center; width: 100%; }}
      .pip-inner .stack {{ align-items: flex-start; text-align: left; }}
      .kicker {{ font: 800 28px var(--font-body); letter-spacing: 0.2em; color: var(--accent); text-transform: uppercase; }}
      .headline {{ font-family: var(--font-display); font-weight: 900; font-size: 76px; line-height: 1.05;
                   letter-spacing: -0.02em; color: var(--ink); text-wrap: balance; }}
      .glass .headline {{ font-size: 64px; color: #ffffff; }}
      .w {{ display: inline-block; }}
      .hl {{ color: var(--accent); }}
      .headline .nohl {{ color: inherit; background: none; padding: 0; }}
      .body {{ font-size: 34px; line-height: 1.3; color: var(--muted); }}
      .card {{ background: var(--card); border: 3px solid var(--card-edge); border-radius: 30px; padding: 30px 32px; }}
      .list {{ list-style: none; display: flex; flex-direction: column; gap: 20px; width: 100%; text-align: left; }}
      .item {{ display: flex; align-items: center; gap: 20px; font: 700 36px var(--font-body); color: var(--card-ink); }}
      .num {{ flex: none; width: 56px; height: 56px; border-radius: 50%; background: var(--accent); color: var(--accent-ink);
              display: flex; align-items: center; justify-content: center; font: 900 30px var(--font-display); }}
      .stat {{ font-family: var(--font-display); font-weight: 900; font-size: 200px; line-height: 0.95; color: var(--accent); }}
      .cta {{ display: flex; flex-direction: column; align-items: center; gap: 20px; }}
      .cta-label {{ font: 800 34px var(--font-body); color: var(--card-ink); text-transform: uppercase; letter-spacing: 0.12em; }}
      .pill {{ font-family: var(--font-display); font-weight: 900; font-size: 80px; color: var(--accent-ink); background: var(--accent);
               padding: 12px 40px; border-radius: 999px; }}
      .cap {{ inset: auto; left: 120px; width: 660px; top: 1040px; height: 180px; z-index: 6;
              display: flex; align-items: flex-end; justify-content: center; }}
      .cap-box {{ display: flex; flex-wrap: wrap; justify-content: center; gap: 4px 16px; text-align: center;
                  font-family: var(--font-display); font-weight: 900; line-height: 1.1; text-transform: {cap_case}; }}
      .cap-bold .cap-box, .cap-karaoke .cap-box {{ font-size: 62px; color: #ffffff;
                  text-shadow: 0 4px 0 rgba(0,0,0,0.85), 0 0 28px rgba(0,0,0,0.65); -webkit-text-stroke: 2px rgba(0,0,0,0.7); }}
      .cap-boxed .cap-box {{ font-size: 50px; padding: 10px 22px; border-radius: 20px; background: var(--cap-bg); color: var(--cap-ink); }}
      .cap-minimal .cap-box {{ font: 700 44px var(--font-body); color: #ffffff; text-shadow: 0 2px 14px rgba(0,0,0,0.8); }}
      .cw {{ display: inline-block; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total:.3f}"
         data-width="{WIDTH}" data-height="{HEIGHT}" data-fps="{FPS}">
      {"".join(under)}
      {cam}
      {"".join(over)}
      {"".join(captions)}
      {"".join(audio)}
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {chr(10).join("      " + t for t in tweens).lstrip()}
      tl.set({{}}, {{}}, {total:.3f});
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>{shim}
  </body>
</html>
"""
    return page, tl


PREVIEW_SHIM = """
    <script>
      /* Browser preview only (never rendered): play media in step with the timeline and talk to the editor. */
      (function () {
        const tl = window.__timelines["main"];
        const clips = Array.from(document.querySelectorAll(".clip"));
        const media = Array.from(document.querySelectorAll("video.clip, audio[data-start]"));
        let playing = true, muted = true, lastPost = 0;
        media.forEach(function (m) { m.muted = true; m.preload = "auto"; });
        function sync() {
          const t = tl.time();
          clips.forEach(function (el) {
            const s = parseFloat(el.dataset.start), d = parseFloat(el.dataset.duration);
            el.style.visibility = t >= s && t < s + d ? "visible" : "hidden";
          });
          media.forEach(function (el) {
            const s = parseFloat(el.dataset.start), d = parseFloat(el.dataset.duration);
            const ms = parseFloat(el.dataset.mediaStart || "0");
            if (t >= s && t < s + d) {
              const want = ms + (t - s);
              if (Math.abs(el.currentTime - want) > 0.25) el.currentTime = want;
              el.volume = Math.min(1, parseFloat(el.dataset.volume || "1"));
              if (el.tagName === "AUDIO" || el.dataset.hasAudio) el.muted = muted;
              if (playing && el.paused) el.play().catch(function () {});
              if (!playing && !el.paused) el.pause();
            } else if (!el.paused) { el.pause(); }
          });
          const now = performance.now();
          if (now - lastPost > 100) {
            lastPost = now;
            parent.postMessage({ type: "elio-time", t: t, total: tl.duration(), playing: playing }, "*");
          }
        }
        tl.eventCallback("onUpdate", sync);
        tl.eventCallback("onComplete", function () { tl.restart(); });
        window.addEventListener("message", function (e) {
          const d = e.data || {};
          if (d.type !== "elio") return;
          if (d.cmd === "play") { playing = true; tl.play(); }
          if (d.cmd === "pause") { playing = false; tl.pause(); }
          if (d.cmd === "seek") { tl.seek(Math.max(0, d.t || 0)); if (playing) tl.play(); }
          if (d.cmd === "mute") { muted = !!d.value; }
          sync();
        });
        sync();
        tl.play(0);
      })();
    </script>"""


EDIT_GUIDE = """# Elio editor project (HyperFrames)

`edit.json` is the source of truth (words, cuts, lines, design). `index.html` is generated from it by Elio;
edit `edit.json` through Elio, not the HTML. Media lives in `media/`, generated sound effects in `sfx/`.
"""


def write_footage_project(project: Path, reel: Reel, *, source_duration: float) -> tuple[Path, Timeline]:
    from orchestrator.studio.media import ensure_sfx

    project.mkdir(parents=True, exist_ok=True)
    ensure_sfx(project / "sfx")
    page, tl = build_footage_html(reel, source_duration=source_duration)
    (project / "edit.json").write_text(reel.edit.model_dump_json(indent=2) if reel.edit else "{}")
    (project / "meta.json").write_text(json.dumps({"id": project.name, "name": reel.prompt[:80]}))
    (project / "hyperframes.json").write_text(json.dumps({"paths": {"blocks": "compositions",
                                                                    "components": "compositions/components",
                                                                    "assets": "assets"}}, indent=2))
    (project / "CLAUDE.md").write_text(EDIT_GUIDE)
    (project / "AGENTS.md").write_text(EDIT_GUIDE)
    index = project / "index.html"
    index.write_text(page)
    return index, tl


def kept_text(edit: Edit) -> str:
    return " ".join(w.text for w in edit.words if is_kept(edit, w))
