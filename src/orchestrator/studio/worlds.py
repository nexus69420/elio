"""Animated videos: a script, an idea or a voice recording acted out by a drawn host or cast.

The worlds themselves draw (worlds2d.py, worlds3d.py). This turns an edit into their timed beats and wraps the
result in a page with the voice, the creator's own music and the preview player, so these videos are trimmed,
captioned and rendered in the same editor as everything else.
"""
from __future__ import annotations

from typing import Any

from orchestrator.studio import worlds2d, worlds3d
from orchestrator.studio.acting import Beat, Page, parse_script
from orchestrator.studio.blocks.base import esc
from orchestrator.studio.schemas import Reel, Scene, Storyboard

WORLDS: dict[str, dict[str, Any]] = {wid: {"group": "story", **w} for wid, w in {**worlds3d.WORLDS, **worlds2d.WORLDS}.items()}


def script_board(script: str) -> Storyboard:
    """The creator's own script, word for word, one scene per sentence."""
    from orchestrator.studio.edit import make_card

    said = parse_script(script)
    if not said:
        raise ValueError("The script is empty.")
    scenes = []
    for n, (speaker, name, text) in enumerate(said):
        card = make_card(text, n, hook=n == 0)
        scenes.append(card.model_copy(update={"voiceover": text, "speaker": speaker, "name": name}))
    if len(scenes) > 2 and scenes[-1].kind == "point":
        scenes[-1].kind = "cta"
    return Storyboard(title=said[0][2][:80], scenes=scenes)


def beats_of(reel: Reel, tl) -> list[Beat]:
    edit = reel.edit
    by_id = {a.id: a for a in reel.assets}
    beats: list[Beat] = []
    for line, span in zip(edit.lines, tl.line_spans):
        words = [(edit.words[i].text, *tl.word_times[i]) for i in range(line.first, line.last + 1) if i in tl.word_times]
        if span is None or not words:
            continue
        card = line.card or Scene(headline=" ".join(w[0] for w in words)[:80])
        image = by_id.get(line.broll)
        beats.append(Beat(start=span[0], end=span[1], words=words, speaker=card.speaker, name=card.name, kind=card.kind,
                          headline=card.headline, highlight=card.highlight, items=list(card.items), stat=card.stat, kicker=card.kicker,
                          image=image.path if image else "", image_kind=image.kind if image else ""))
    for a, b in zip(beats, beats[1:]):
        a.end = b.start
    if beats:
        beats[-1].end = tl.total
    return beats


def build_world_html(reel: Reel, world_id: str, *, source_duration: float, preview: bool = False):
    from orchestrator.studio import footage
    from orchestrator.studio.edit import build_timeline
    from orchestrator.studio.media import SFX

    edit = reel.edit
    tl = build_timeline(edit, source_duration)
    if tl.total <= 0:
        raise ValueError("Everything is cut. Restore some words in Trim.")
    beats = beats_of(reel, tl)
    module = worlds2d if world_id in worlds2d.WORLDS else worlds3d
    page = module.build(world_id, beats, tl.total, accent=edit.accent, captions=edit.caption != "none")

    by_id = {a.id: a for a in reel.assets}
    audio: list[str] = []
    source = by_id.get(edit.source)
    if source is not None:
        audio += [f'<audio id="seg{n}" class="clip" data-start="{s.start:.3f}" data-duration="{s.duration:.3f}" '
                  f'data-media-start="{s.media_start:.3f}" data-track-index="20" src="{esc(source.path)}" data-volume="1"></audio>'
                  for n, s in enumerate(tl.segments)]
    if edit.sfx:
        n, last = 0, -9.0
        for beat in beats[1:]:  # a soft touch when something new arrives, never on every sentence
            name = "pop" if beat.stat or beat.items or beat.image else "whoosh" if beat.start - last > 6 else ""
            if name and beat.start - last > 2 and beat.start < tl.total - 0.4:
                audio.append(f'<audio id="sfx{n}" src="sfx/{name}.wav" data-start="{beat.start:.3f}" '
                             f'data-duration="{SFX[name][1]:.3f}" data-volume="0.2" data-track-index="21"></audio>')
                n, last = n + 1, beat.start
    music = by_id.get(edit.music)
    if music is not None and edit.music_volume > 0:
        length = min(tl.total, music.duration or tl.total)
        audio.append(f'<audio id="music" src="{esc(music.path)}" data-start="0" data-duration="{length:.3f}" '
                     f'data-volume="{edit.music_volume:.2f}" data-fade-out="{min(1.0, length / 4):.2f}" data-track-index="22"></audio>')
    return wrap_page(page, tl.total, title=reel.prompt[:80], extra="".join(audio), after=footage.PREVIEW_SHIM if preview else ""), tl


def wrap_page(page: Page, total: float, *, title: str, extra: str = "", after: str = "") -> str:
    """A world's parts as a complete HyperFrames page."""
    from orchestrator.studio.composition import FPS, GSAP_SRC

    faces = "\n      ".join(f"@font-face {{ font-family: '{n}'; src: local('{n}'); }}" for n in page.fonts)
    return f"""<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <title>{esc(title)}</title>
    <script src="{GSAP_SRC}"></script>
    {page.head}
    <style>
      {faces}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: #000; }}
      #root {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; }}
      {page.css}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total:.3f}" data-width="1080" data-height="1920" data-fps="{FPS}">
      {page.body}
      {extra}
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      const tl = gsap.timeline({{ paused: true }});
      {page.script}
      tl.set({{}}, {{}}, {total:.3f});
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>{after}
  </body>
</html>
"""
