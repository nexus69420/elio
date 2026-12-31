"""Editor composition: an `Edit` (cuts + lines + design) -> HyperFrames index.html over the creator's media.

Layers, bottom to top: style background, picture-in-picture panels, the speaker (#cam > #zoom > one <video>
per kept piece), cards / split panels / B-roll / explainers, captions. Re-framing moves #cam with transforms,
camera moves scale #zoom, so the two never fight. Everything is deterministic for the renderer.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from orchestrator.studio.blocks import REGISTRY, Block, Ctx, Out, get_block
from orchestrator.studio.blocks.base import esc as _esc, js as _js, late as _late
from orchestrator.studio.composition import (FPS, GSAP_SRC, HEIGHT, MIN_CAPTION_SEC, WIDTH, _font_faces,
                                             _scene_inner, _word_tween)
from orchestrator.studio.edit import Timeline, build_timeline, is_kept
from orchestrator.studio.media import SFX
from orchestrator.studio.music import tags as music_tags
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

CAPTION_Y = {"top": 250, "middle": 860, "bottom": 1360}  # top of the captions when the creator picks a place

CAM_FULL = {"x": 0, "y": 0, "scale": 1, "clipPath": "inset(0px 0px 0px 0px round 0px)"}
CAM_SPLIT = {"x": 0, "y": 480, "scale": 1, "clipPath": "inset(480px 0px 480px 0px round 0px)"}
CAM_PIP = {"x": 716, "y": 300, "scale": 0.3, "clipPath": "inset(0px 0px 0px 0px round 120px)"}


def resolve_layout(layout: str, ctx: Ctx) -> str:
    """The frame block a line really gets: the chosen one if it can work here, else the nearest one that can."""
    if layout not in REGISTRY or REGISTRY[layout].kind != "frame":
        layout = "face"
    if not ctx.has_face and not REGISTRY[layout].faceless:
        layout = "explainer"
    if REGISTRY[layout].usable(ctx):
        return layout
    if layout in ("broll", "popin", "split"):
        return "face" if ctx.has_face else "explainer"
    if ctx.card is not None:
        return "explainer"
    if ctx.broll is not None:
        return "broll"
    return "face" if ctx.has_face else "explainer"


# The part of each card frame that slowly pushes in while its line is spoken.
DRIFT = {"explainer": ".ex-inner", "split": ".split-inner", "quote": ".q-inner", "typer": ".term", "chat": ".chat-win",
         "stack": ".stk", "bars": ".bars-in"}

# Every full-screen card surface a skin's own background is painted on.
PANELS = (".ov.explainer, .ov.wall, .ov.chat, .ov.bars, .ov.stack-push, .ov.quote, .ov.typer, "
          ".ov.pip:not(.has-media), .panel-top")


MARKER = "color-mix(in srgb, var(--accent) 38%, transparent)"  # see-through, so it never reads as a strikethrough


def skin_css(style: dict) -> str:
    """A catalogue skin's background and touches; "" for the original packs, whose pages stay as they were."""
    if not style.get("panel"):
        return f'\n      {style["css"]}' if style.get("css") else ""
    root = f'\n      #root {{ background: {style["panel"]}; }}'
    return (f'\n      {PANELS} {{ background: {style["panel"]}; }}{root}\n'
            f'      .grid-lite {{ display: none; }} .glow {{ opacity: 0.18; }}\n'
            f'      .q-hl {{ background-image: linear-gradient({MARKER}, {MARKER}); }}\n      {style.get("css", "")}')


def _asset(reel: Reel, asset_id: str) -> Optional[Asset]:
    return next((a for a in reel.assets if a.id == asset_id), None)


def clip_for(asset: Optional[Asset], line) -> Optional[Asset]:
    """The clip a line shows, playing from where the creator set it."""
    return asset.model_copy(update={"begin": line.broll_start}) if asset is not None and line.broll_start else asset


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
    recipe = get_recipe(reel.style)
    if recipe is not None and recipe.world:
        from orchestrator.studio.worlds import build_world_html

        return build_world_html(reel, recipe.world, source_duration=source_duration, preview=preview)
    from orchestrator.studio import filming

    reel = filming.on_set(reel)
    edit = reel.edit
    on_camera = _asset(reel, edit.source)
    if recipe is not None and recipe.look and filming.on_camera(reel) and on_camera is not None and on_camera.kind == "video":
        from orchestrator.studio.looks import LOOKS, build_look_html

        return build_look_html(reel, LOOKS[recipe.look], source_duration=source_duration, preview=preview)
    if edit.caption == "style":  # these older styles have no caption design of their own
        edit = edit.model_copy(update={"caption": "bold"})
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
    seams: list[tuple[float, float]] = []  # split-screen lines: captions sit on the seam, off the face
    used: list[str] = []  # block ids on the page (their CSS goes in)
    for n, (line, span) in enumerate(zip(edit.lines, tl.line_spans)):
        if span is None:
            continue
        ls, le = span
        dur = le - ls
        oid = f"o{n}"
        broll = clip_for(_asset(reel, line.broll), line) if line.broll else None
        extra = [a for a in (_asset(reel, i) for i in line.media) if a is not None and (broll is None or a.id != broll.id)]
        card = line.card
        ctx = Ctx(oid=oid, ls=ls, le=le, line=line, card=card, inner=_scene_inner(card, "") if card else "",
                  has_face=has_face, broll=broll, media=([broll] if broll else []) + extra, motion=motion,
                  words=edit.words, word_times=tl.word_times)
        layout = resolve_layout(line.layout, ctx)
        block = get_block(layout)
        if layout not in used:
            used.append(layout)

        if has_face and block.cam == "split":
            seams.append((ls, le))
        # re-frame the speaker for this line
        if has_face:
            state = {"split": CAM_SPLIT, "pip": CAM_PIP}.get(block.cam, CAM_FULL)
            ease = 0.0 if ls == 0 else 0.35
            tweens.append(f'tl.to("#cam", {_js({**state, "duration": ease, "ease": "power3.inOut"})}, {ls:.3f});')
            if block.camera_moves:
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

        out = Out(under=under, over=over, tweens=tweens, sfx=sfx)
        if block.usable(ctx):
            block.render(ctx, out)

        if layout in DRIFT and dur > 1.2:  # a card keeps easing in after its entrance, so it never freezes
            grow = 1 + min(0.08, 0.022 * dur)
            tweens.append(f'tl.fromTo("#{oid} {DRIFT[layout]}", {{scale: 1}}, {{scale: {grow:.3f}, duration: {dur:.3f}, '
                          f'ease: "none", immediateRender: false}}, {ls:.3f});')

        if card is not None and block.animates_card:
            for cls, code in (
                ("kicker", f'tl.fromTo("#{oid} .kicker", {{y: 30, opacity: 0}}, {{y: 0, opacity: 1, duration: 0.3}}, {ls + 0.1:.3f});'),
                ("w", _word_tween(motion, oid, ls + 0.05)),
                ("stat", f'tl.fromTo("#{oid} .stat", {{opacity: 0, scale: 0.4}}, {{opacity: 1, scale: 1, duration: 0.5, ease: "back.out(2)"}}, {ls + 0.15:.3f});'),
                ("item", f'tl.fromTo("#{oid} .item", {{opacity: 0, x: -40}}, {{opacity: 1, x: 0, duration: 0.3, stagger: 0.15}}, {ls + 0.4:.3f});'),
            ):
                if re.search(rf'class="[^"]*\b{cls}\b', ctx.inner):
                    tweens.append(_late(code))

        # hit blocks on this line's words
        for h, hit in enumerate(line.hits):
            if hit.word >= 0:  # a hit on a word the creator cut goes with it
                word = hit.word if hit.word in tl.word_times else None
            else:
                word = next((i for i in range(line.first, line.last + 1) if i in tl.word_times), None)
            if word is None:
                continue
            at = tl.word_times[word][0]
            hb = get_block(hit.block)
            if le - at < 0.3 or (hb.usable is not Block.usable and not hb.usable(ctx)):
                continue
            hb.fire(ctx, out, hid=f"{oid}h{h}", at=at, until=le, text=hit.text or edit.words[word].text)
            if hit.block not in used:
                used.append(hit.block)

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
            seam = " cap-seam" if any(a <= g_start < b for a, b in seams) else ""
            captions.append(f'<div id="cap{g}" class="clip cap cap-{edit.caption}{seam}" data-start="{g_start:.3f}" '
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
    audio.append(music_tags(music, total, edit.music_volume, 7))

    cam = (f'<div id="cam"><div id="kick"><div id="zoom">{"".join(media)}</div></div></div>' if has_face
           else "".join(media))
    block_css = "".join(REGISTRY[b].css for b in REGISTRY if b in used)
    cap_case = "uppercase" if edit.caption in ("bold", "karaoke") else "none"
    cap_own = (f"\n      .cap, .cap-seam {{ top: {CAPTION_Y[edit.caption_place]}px; }}" if edit.caption_place else "") \
        + (f"\n      .cap-box {{ zoom: {edit.caption_size:g}; }}" if edit.caption_size != 1 else "")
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
        --cap-bg: {cap["bg"]}; --cap-ink: {cap["ink"]}; --grade: {grade};
      }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden; background: #000; }}
      #root {{ position: relative; width: 100%; height: 100%; overflow: hidden; font-family: var(--font-body);
               background: radial-gradient(120% 80% at 50% 20%, var(--bg2), var(--bg1)); }}
      .clip {{ position: absolute; inset: 0; }}
      #cam {{ position: absolute; left: 0; top: 0; width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden; z-index: 2;
              will-change: transform; }}
      #kick {{ position: absolute; inset: 0; transform-origin: 50% 45%; }}
      #zoom {{ position: absolute; inset: 0; transform-origin: 50% 40%; }}
      #zoom video {{ width: 100%; height: 100%; object-fit: cover; filter: {grade}; }}
      .ov {{ z-index: 3; }}
      .hit {{ z-index: 5; pointer-events: none; }}
      .grid-lite {{ position: absolute; inset: 0; opacity: 0.14;
                    background-image: linear-gradient(var(--muted) 1px, transparent 1px), linear-gradient(90deg, var(--muted) 1px, transparent 1px);
                    background-size: 72px 72px; }}
      .glow {{ position: absolute; left: 290px; top: 420px; width: 500px; height: 500px; border-radius: 50%;
               background: var(--accent); filter: blur(160px); opacity: 0.35; }}
      .stack {{ display: flex; flex-direction: column; align-items: center; gap: 26px; text-align: center; width: 100%; }}
      .kicker {{ font: 800 28px var(--font-body); letter-spacing: 0.2em; color: var(--accent); text-transform: uppercase; }}
      .headline {{ font-family: var(--font-display); font-weight: 900; font-size: 76px; line-height: 1.05;
                   letter-spacing: -0.02em; color: var(--ink); text-wrap: balance; }}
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
      .cap-seam {{ top: 820px; }}
      .cap-box {{ display: flex; flex-wrap: wrap; justify-content: center; gap: 4px 16px; text-align: center;
                  font-family: var(--font-display); font-weight: 900; line-height: 1.1; text-transform: {cap_case}; }}
      .cap-bold .cap-box, .cap-karaoke .cap-box {{ font-size: 62px; color: #ffffff;
                  text-shadow: 0 4px 0 rgba(0,0,0,0.85), 0 0 28px rgba(0,0,0,0.65); -webkit-text-stroke: 2px rgba(0,0,0,0.7); }}
      .cap-boxed .cap-box {{ font-size: 50px; padding: 10px 22px; border-radius: 20px; background: var(--cap-bg); color: var(--cap-ink); }}
      .cap-minimal .cap-box {{ font: 700 44px var(--font-body); color: #ffffff; text-shadow: 0 0 5px rgba(0,0,0,0.85), 0 2px 16px rgba(0,0,0,0.85); }}
      .cw {{ display: inline-block; }}{cap_own}
      /* blocks on this page */{block_css}{skin_css(style)}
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
          if (d.cmd === "seek") { tl.seek(Math.min(Math.max(0, d.t || 0), tl.duration() - 0.02), false); /* false: drawn scenes hear about it */ if (playing) tl.play(); }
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
