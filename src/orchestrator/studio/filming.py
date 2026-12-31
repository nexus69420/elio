"""Characters in an editing style: Elio films them talking in a place, and the style edits that like anyone's own video.

The take covers the whole recording, before any cuts, so trimming, captions and graphics never need a new one. It is
filmed again only when what is said, who says it, how they look or where they are changes.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from orchestrator.studio import media, render, speaker
from orchestrator.studio.acting import Beat
from orchestrator.studio.schemas import Asset, Line, Reel, Scene

VERSION = 2  # raise it when the drawing changes


def place_of(reel: Reel) -> str:
    """The world this video's characters are in, whether the world draws the video or an editing style cuts it."""
    from orchestrator.studio.recipes import get_recipe

    recipe = get_recipe(reel.style)
    return "" if recipe is None else recipe.world or (reel.place if recipe.look and reel.mode != "talking_head" else "")


def filmed(reel: Reel) -> bool:
    """An editing style on a character."""
    from orchestrator.studio.recipes import get_recipe

    recipe = get_recipe(reel.style)
    return bool(recipe is not None and recipe.look and place_of(reel))


def on_camera(reel: Reel) -> bool:
    """There is footage of someone talking: the creator's own, or a character's."""
    return reel.mode == "talking_head" or filmed(reel)


def restyle(reel: Reel, style: str, place: str = "") -> None:
    """Change the style. Characters stay where they are when an editing style takes over from their scene."""
    from orchestrator.studio.recipes import get_recipe
    from orchestrator.studio.worlds import WORLDS

    new, old = get_recipe(style), place_of(reel)
    if place and "cast" not in WORLDS.get(place, {}):
        raise ValueError("Pick a place that has characters")
    if new is not None and new.look and reel.mode != "talking_head":
        reel.place = place or old or reel.place
        if "cast" not in WORLDS.get(reel.place, {}):
            raise ValueError("That style edits someone talking to camera. Pick a character and a place first.")
    reel.style = style


# ---------------------------------------------------------------- lines

ENDS = re.compile(r"[.!?।…][\"'”’)]*$")


def _over(words, first: int, last: int, most: int) -> bool:
    """The sentence is finished, or long enough (a recording's words can come without any full stops)."""
    return bool(ENDS.search(words[last].text)) or last - first + 1 >= most


def shorten(reel: Reel) -> None:
    """New lines come with a scene's card, a whole sentence. An editing style shows a few words."""
    from orchestrator.studio import edit as edit_mod
    from orchestrator.studio.looks.stage import look_card

    words = reel.edit.words
    for line in reel.edit.lines:
        card = line.card
        if card is not None and len(card.headline.split()) > 4 and card.headline == edit_mod.make_card(edit_mod.line_text(words, line), 1).headline:
            line.card = look_card(words, line)
            line.card.speaker, line.card.name = card.speaker, card.name


def _bare(words, line: Line) -> Scene:
    """A line that shows nothing still says who is talking."""
    from orchestrator.studio.looks.stage import look_card

    return Scene(headline=look_card(words, line).headline)


async def direct(reel: Reel, broll: list[Asset], recipe, instructions: str = "", model: str = "") -> list[Line]:
    """The style's own cut of the script. Every line keeps who says it and their mood."""
    from orchestrator.studio import edit as edit_mod

    words, before = reel.edit.words, reel.edit.lines
    lines = await edit_mod.direct(words, "talking_head", broll, recipe, instructions, model, parts=[(ln.first, ln.last) for ln in before] or None, patience=25)
    for line in lines:
        was = next((ln for ln in before if ln.first <= line.first <= ln.last), None)
        line.card = line.card or _bare(words, line)
        if was is not None:
            line.mood = was.mood
            if was.card is not None:
                line.card.speaker, line.card.name = was.card.speaker, was.card.name
    return lines


def rejoin(reel: Reel) -> None:
    """Back from an editing style to a scene: whole sentences again, each acted out."""
    from orchestrator.studio import edit as edit_mod

    words, out = reel.edit.words, []
    for line in reel.edit.lines:
        last = out[-1] if out else None
        who = line.card.speaker if line.card else 0
        if last is not None and last.card.speaker == who and last.mood == line.mood and not _over(words, last.first, last.last, 16):
            last.last, last.broll = line.last, last.broll or line.broll
            continue
        out.append(line.model_copy(update={"card": Scene(headline="…", speaker=who, name=line.card.name if line.card else ""), "layout": "explainer", "camera": "hold", "why": ""}))
    for line in out:
        line.zoom_word = -1
        card = edit_mod.make_card(edit_mod.line_text(words, line), 1)
        card.speaker, card.name = line.card.speaker, line.card.name
        line.card = card
    reel.edit.lines = out


def takes(reel: Reel) -> list[list[Line]]:
    """The lines as they are read aloud: pieces of one sentence are said in one go."""
    out: list[list[Line]] = []
    for line in reel.edit.lines:
        last = out[-1][-1] if out else None
        same = last is not None and (last.card.speaker if last.card else 0) == (line.card.speaker if line.card else 0)
        if filmed(reel) and same and not _over(reel.edit.words, out[-1][0].first, last.last, 30):
            out[-1].append(line)
        else:
            out.append([line])
    return out


# ---------------------------------------------------------------- the footage

def beats(reel: Reel) -> list[Beat]:
    """Everything recorded, a sentence at a time. Where the creator split the lines makes no difference."""
    out: list[Beat] = []
    edit = reel.edit
    for line in edit.lines:
        who, name = (line.card.speaker, line.card.name) if line.card else (0, "")
        for w in edit.words[line.first:line.last + 1]:
            last = out[-1] if out else None
            if last is None or last.speaker != who or last.mood != line.mood or ENDS.search(last.words[-1][0]) or len(last.words) >= 20:
                last = Beat(w.start, w.end, [], speaker=who, name=name, mood=line.mood)
                out.append(last)
            last.words.append((w.text, w.start, w.end))
            last.end = w.end
    for beat in out:
        beat.headline = " ".join(w[0] for w in beat.words)
    for a, b in zip(out, out[1:]):
        a.end = b.start
    return out


def _plan(reel: Reel) -> tuple[str, list[Beat], float, list]:
    from orchestrator.studio.editor_pipeline import seat, source_duration

    said, total, cast = beats(reel), round(source_duration(reel), 3), seat(reel)
    text = json.dumps([VERSION, reel.place, total, [(b.words, b.speaker, b.mood) for b in said],
                       [(m.character, m.outfit, m.color) for m in cast]], ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()[:16], said, total, cast


def ready(project: Path, reel: Reel) -> bool:
    """There is a take of exactly this, cut out of its background if the style needs that."""
    from orchestrator.studio.editor_pipeline import wants_cutout

    take = reel.take
    return bool(take and take.name == _plan(reel)[0] and (project / take.path).is_file()
                and (not wants_cutout(reel.style) or (take.cutout and (project / take.cutout).is_file())))


def film(project: Path, reel: Reel, quality: str = "draft") -> Asset:
    """Film what is missing and return the footage."""
    from orchestrator.studio import worlds2d, worlds3d
    from orchestrator.studio.editor_pipeline import source_asset, wants_cutout
    from orchestrator.studio.worlds import wrap_page

    key, said, total, cast = _plan(reel)
    world = next(m for m in (worlds2d, worlds3d) if reel.place in m.WORLDS)
    voice = source_asset(reel)
    if not said:
        raise media.MediaError("There is nothing recorded for the characters to say yet.")
    video, cut = f"media/take_{key}.mp4", f"media/take_{key}_cut.webm"
    (project / "media").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=project) as tmp:
        root = Path(tmp)

        def shoot(matte: bool) -> Path:
            folder = root / ("matte" if matte else "take")
            folder.mkdir()
            (folder / "index.html").write_text(wrap_page(world.film(reel.place, said, total, cast, matte=matte), total, title="Take"))
            (folder / "meta.json").write_text(json.dumps({"id": "take", "name": "Take"}))
            return render.render(folder, folder / "out.mp4", quality)

        need_video = not (project / video).is_file()
        need_cut = wants_cutout(reel.style) and not (project / cut).is_file()
        with ThreadPoolExecutor(2) as pool:
            jobs = {matte: pool.submit(shoot, matte) for matte, need in ((False, need_video), (True, need_cut)) if need}
            made = {matte: job.result() for matte, job in jobs.items()}
        if need_video:
            sound = ["-i", str(project / voice.path)] if voice is not None else ["-f", "lavfi", "-t", str(total), "-i", "anullsrc=r=48000:cl=mono"]  # no voice on this machine
            media._run([media._tool("ffmpeg"), "-v", "error", "-y", "-i", str(made[False]), *sound, "-map", "0:v", "-map", "1:a",
                        "-c:v", "libx264", "-crf", "18", "-g", "15", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", str(root / "take.mp4")], timeout=1800)
            shutil.move(root / "take.mp4", project / video)
        if need_cut:
            speaker.merge(project / video, made[True], root / "cut.webm")
            shutil.move(root / "cut.webm", project / cut)
    for old in (project / "media").glob("take_*"):  # Elio's own footage of an earlier version
        if not old.name.startswith(f"take_{key}"):
            old.unlink(missing_ok=True)
    media.extract_frame(project / video, min(1.0, total / 2), project / "thumb.jpg", 360)
    return Asset(id="as_take", kind="video", role="take", name=key, path=video, duration=total, width=1080, height=1920, has_audio=True,
                 face=world.film_face(cast), cutout=cut if (project / cut).is_file() else "")


def on_set(reel: Reel) -> Reel:
    """The video as the editing style sees it: the voice recording replaced by the footage of whoever says it."""
    if not filmed(reel) or reel.take is None:
        return reel
    if not reel.edit.source:
        return reel.model_copy(update={"assets": [*reel.assets, reel.take], "edit": reel.edit.model_copy(update={"source": reel.take.id})})
    take = reel.take.model_copy(update={"id": reel.edit.source})
    return reel.model_copy(update={"assets": [take if a.id == reel.edit.source else a for a in reel.assets]})
