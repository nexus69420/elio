"""Editor production: ingest (normalise, transcribe, cut, direct) -> creator edits -> render -> review -> post kit."""
from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from typing import Any

from orchestrator.llm import client as llm_mod
from orchestrator.studio import edit as edit_mod
from orchestrator.studio import filming, footage, media, render, speaker
from orchestrator.studio import store as store_mod
from orchestrator.studio.crew import studio_crew
from orchestrator.studio.review import _check_report
from orchestrator.studio.schemas import Asset, Edit, Reel, ReelStatus
from orchestrator.studio import spellings
from orchestrator.studio.recipes import get_recipe, pace_notes

log = logging.getLogger(__name__)


def _set(reel: Reel, status: ReelStatus, detail: str = "", **fields) -> Reel:
    reel.status = status
    reel.stage_detail = detail
    for key, value in fields.items():
        setattr(reel, key, value)
    return store_mod.reel_store.save(reel)


def source_asset(reel: Reel) -> Asset | None:
    return next((a for a in reel.assets if a.role == "source"), None)


def source_duration(reel: Reel) -> float:
    src = source_asset(reel)
    if src and src.duration:
        return src.duration
    if reel.edit and reel.edit.words:
        return reel.edit.words[-1].end + 0.5
    return 0.0


def add_asset(reel: Reel, upload: Path, filename: str, role: str) -> Asset:
    """Normalise an uploaded file into the project's media folder and register it."""
    project = store_mod.project_dir(reel.id)
    kind = media.kind_for(filename)
    if role == "music" and kind != "audio":
        raise media.MediaError("Music must be an audio file.")
    asset = Asset(kind=kind, role=role, name=Path(filename).name[:120])
    ext = {"video": ".mp4", "audio": ".m4a", "image": ".jpg"}[kind]
    rel = f"media/{asset.id}{ext}"
    if kind == "video":
        info = media.normalize_video(upload, project / rel, max_width=1080)
    elif kind == "audio":
        info = media.normalize_audio(upload, project / rel)
    else:
        info = media.normalize_image(upload, project / rel)
    asset.path, asset.duration = rel, info["duration"]
    asset.width, asset.height, asset.has_audio = info["width"], info["height"], info["has_audio"]
    return asset


def apply_recipe_defaults(edit: Edit, recipe, *, generated_voice: bool) -> None:
    """The style's own numbers: caption look and size, grade, the longest pause kept, music level."""
    if recipe is None:
        return
    edit.caption = recipe.captions.preset
    edit.caption_words = recipe.captions.words
    edit.grade = recipe.grade
    edit.music_volume = recipe.sound.music_volume
    if not generated_voice:
        edit.max_pause = recipe.pace.max_pause


def _crew_choice(agent: dict[str, Any], key: str) -> Any:
    """A setting the creator changed on the Agents page (None when it is still the default)."""
    from orchestrator.studio.crew import DEFAULT_CREW

    default = next((a for a in DEFAULT_CREW if a["id"] == agent["id"]), {}).get("settings", {}).get(key)
    value = agent["settings"].get(key)
    return value if value is not None and value != default else None


def _apply_crew_defaults(edit: Edit, *, generated_voice: bool) -> None:
    """The crew (Agents page) can switch the Cutter, Sound designer and Captioner off, and a setting the
    creator changed there wins over the style recipe's number (see apply_recipe_defaults)."""
    cutter = studio_crew.get("cutter")
    if generated_voice or not cutter["enabled"]:
        edit.max_pause, edit.cut_fillers = 3.0, False
    else:
        edit.cut_fillers = bool(cutter["settings"].get("cut_fillers", True))
        if (pause := _crew_choice(cutter, "max_pause")) is not None:
            edit.max_pause = max(0.1, min(float(pause), 3.0))
    sound = studio_crew.get("sound_designer")
    edit.sfx = bool(sound["enabled"])
    if (volume := _crew_choice(sound, "music_volume")) is not None:
        edit.music_volume = max(0.0, min(float(volume), 1.0))
    captioner = studio_crew.get("captioner")
    if (words := _crew_choice(captioner, "words_per_caption")) is not None:
        edit.caption_words = max(1, min(int(words), 6))
    if not captioner["enabled"]:
        edit.caption = "none"


def generated(reel: Reel) -> bool:
    """Elio wrote or read out the script, so there are no pauses or fillers to cut."""
    return reel.mode in ("broll", "faceless")


def in_place(reel: Reel) -> bool:
    """The video is played by characters from the cast, drawn or 3D."""
    from orchestrator.studio.worlds import WORLDS

    return "cast" in WORLDS.get(filming.place_of(reel), {})


def seat(reel: Reel, scenes: list | None = None) -> list:
    """Who plays each speaker of this video (empty when its style has no cast)."""
    from orchestrator.studio.cast import fill, seats
    from orchestrator.studio.worlds import WORLDS

    if not in_place(reel):
        return reel.cast
    world = WORLDS[filming.place_of(reel)]
    picked = [m for m in reel.cast if m.art == world["art"]]
    if scenes is None:
        scenes = [ln.card for ln in reel.edit.lines if ln.card] if reel.edit else []
    if not reel.edit or not reel.edit.words:  # a new video: names in the script say who plays whom
        names: dict[int, str] = {}
        for s in scenes:
            names[s.speaker] = names.get(s.speaker, "") or s.name
        if names and picked:
            chosen = fill(picked, [names.get(n, "") for n in range(max(names) + 1)], art=world["art"])
            idle = [m.full() for m in picked if m.character not in {c.character for c in chosen}]
            return (chosen + idle)[:min(world["speakers"], max(len(chosen), len(picked)))]  # someone picked who has no lines listens
    return seats(world, scenes, picked)


def recast(reel: Reel) -> None:
    """Write down who is in it now. Characters of the other art style are kept for when the video goes back to them."""
    now = seat(reel)
    drawn = {m.art for m in now}
    reel.cast = [*now, *(m for m in reel.cast if m.art not in drawn)]


SPOKEN = ("say", "elevenlabs")  # a voice Elio can record again


def voices_for(reel: Reel) -> dict:
    from orchestrator.studio import voice

    return voice.character_voices(seat(reel), voice.is_hindi(" ".join(w.text for w in reel.edit.words)), reel.voice)


def needs_voices(reel: Reel) -> bool:
    """The characters or who says what changed since Elio read the script out."""
    if not generated(reel) or reel.voice not in SPOKEN:
        return False
    if reel.recorded == ["changed"]:  # new words, not said yet
        return True
    if not in_place(reel):
        return False
    if reel.recorded and "*" not in reel.recorded[0]:  # noted line by line, before lines could be split without a new recording
        return reel.recorded != [run.rsplit("*", 1)[0] for run in _voices(reel)]
    return reel.recorded != spoken_by(reel)


def can_rewrite(reel: Reel) -> bool:
    """Elio reads the script out, so new words can be recorded."""
    return generated(reel) and reel.voice in SPOKEN and bool(reel.edit and reel.edit.source)


def _voices(reel: Reel) -> list[str]:
    """The voice of every line, and how many words it says."""
    voices = voices_for(reel)
    said = [(voices.get(ln.card.speaker if ln.card else 0) or voices[0], ln.last - ln.first + 1) for ln in reel.edit.lines]
    return [f"{v[0]}@{v[1]}*{count}" for v, count in said]


def spoken_by(reel: Reel) -> list[str]:
    """Who says how many words, in order. Cutting a line in two changes nothing here."""
    out: list[str] = []
    for run in _voices(reel):
        who, count = run.rsplit("*", 1)
        if out and out[-1].rsplit("*", 1)[0] == who:
            out[-1] = f"{who}*{int(out[-1].rsplit('*', 1)[1]) + int(count)}"
        else:
            out.append(run)
    return out


def settle(reel: Reel) -> None:
    """Note who said what in a way that outlives the lines being split differently."""
    if reel.recorded and "*" not in reel.recorded[0] and reel.recorded != ["changed"] and in_place(reel) and not needs_voices(reel):
        reel.recorded = spoken_by(reel)


def needs_film(reel: Reel) -> bool:
    """An editing style on a character, and the footage it cuts is missing or of an earlier version."""
    return filming.filmed(reel) and bool(reel.edit and reel.edit.words) and not filming.ready(store_mod.project_dir(reel.id), reel)


async def film(reel_id: str) -> Reel:
    """Film the characters again after a change to who they are, where they are or how they feel."""
    reel = store_mod.reel_store.get(reel_id)
    if reel is None:
        raise KeyError(reel_id)
    project = store_mod.project_dir(reel.id)
    try:
        if needs_film(reel):
            reel = await _film(project, reel)
        footage.write_footage_project(project, reel, source_duration=source_duration(reel))
        return _set(reel, ReelStatus.editing, "Ready to edit", error="")
    except Exception as exc:  # noqa: BLE001
        log.exception("could not film the characters for %s", reel_id)
        return _set(reel, ReelStatus.editing, "Ready to edit", error=f"The characters could not be filmed: {str(exc)[:300]}")


async def _film(project: Path, reel: Reel, status: ReelStatus = ReelStatus.ingesting) -> Reel:
    reel = _set(reel, status, "Filming your characters")
    return _set(reel, status, take=await asyncio.to_thread(filming.film, project, reel), detail="Filming your characters")


async def revoice(reel_id: str) -> Reel:
    """Read the script again in the characters' voices. The words, cuts and cards stay; only the timing follows the new voices."""
    from orchestrator.studio import voice
    from orchestrator.studio.schemas import Scene, Storyboard

    reel = store_mod.reel_store.get(reel_id)
    if reel is None:
        raise KeyError(reel_id)
    project = store_mod.project_dir(reel.id)
    try:
        reel = _set(reel, ReelStatus.ingesting, "Recording the new voices")
        edit = reel.edit
        takes = [(t[0].first, t[-1].last, t[0].card.speaker if t[0].card else 0) for t in filming.takes(reel)]
        board = Storyboard(title="voices", scenes=[Scene(headline="line", voiceover=" ".join(w.text for w in edit.words[a:b + 1]), speaker=who)
                                                   for a, b, who in takes])
        voicing = {"members": seat(reel) if in_place(reel) else None, "engine": reel.voice,
                   **({"pad": 0.25, "shortest": 0.6} if filming.place_of(reel) else {})}  # as in the first cut
        reel.voice, timings, total, note = await asyncio.to_thread(voice.read_aloud, board, project, reel.style, **voicing)
        for (a, b, _), timing in zip(takes, timings):
            for word, (_, start, end) in zip(edit.words[a:b + 1], timing.words):
                word.start, word.end = start, end
        for asset in reel.assets:
            if asset.id == edit.source:
                asset.duration = total
        if filming.filmed(reel):
            reel.recorded = spoken_by(reel) if in_place(reel) else []  # said already, whatever happens to the footage
            filming.shorten(reel)
            reel = await _film(project, reel)
        footage.write_footage_project(project, reel, source_duration=source_duration(reel))
        tl = edit_mod.build_timeline(edit, source_duration(reel))
        return _set(reel, ReelStatus.editing, "Ready to edit", edit=edit, assets=reel.assets, voice=reel.voice, duration_sec=tl.total, recorded=spoken_by(reel) if in_place(reel) else [], error=note)
    except Exception as exc:  # noqa: BLE001
        log.exception("could not record new voices for %s", reel_id)
        return _set(reel, ReelStatus.editing, "Ready to edit", error=f"The new voices could not be recorded: {str(exc)[:300]}")


def wants_cutout(style: str) -> bool:
    """The style puts something behind the speaker, so it needs them without their background."""
    from orchestrator.studio.looks import LOOKS

    return bool(getattr(LOOKS.get(style), "needs_cut", False))


def adopt_cutout(project: Path, src: Asset | None) -> bool:
    """Use a cut-out that finished in the background. True when it is new to this video."""
    cut = src.path.rsplit(".", 1)[0] + "_cut.webm" if src is not None else ""
    if src is None or src.kind != "video" or src.cutout or not (project / cut).exists():
        return False
    src.cutout = cut
    return True


def study_speaker(project: Path, src: Asset, cut: bool = True) -> None:
    """Find the speaker's face and, for styles that need it, cut them out of their background. The cut-out takes about as
    long as the video plays, so other styles leave it for later (see cut_out_later).
    Never stops the edit: without it, styles keep the speaker in a frame."""
    try:
        src.face = src.face or speaker.find_face(project / src.path)
        if cut and src.face and not adopt_cutout(project, src) and not src.cutout:
            speaker.cut_out(project / src.path, project / (src.path.rsplit(".", 1)[0] + "_cut.webm"))
            adopt_cutout(project, src)
    except Exception:  # noqa: BLE001 - a missing cut-out only means a simpler picture
        log.exception("could not study the speaker in %s", src.path)


def cut_out_later(reel_id: str) -> None:
    """The background cut-out, made while the creator is already editing, for when they pick a style that uses it."""
    reel = store_mod.reel_store.get(reel_id)
    src = source_asset(reel) if reel is not None else None
    if src is None or src.kind != "video" or src.cutout:
        return
    project = store_mod.project_dir(reel_id)
    study_speaker(project, src)
    fresh = store_mod.reel_store.get(reel_id)  # they may have changed the edit meanwhile: touch only the cut-out
    now = source_asset(fresh) if fresh is not None else None
    if now is not None and adopt_cutout(project, now):
        now.face = now.face or src.face
        store_mod.reel_store.save(fresh)


async def ingest(reel_id: str) -> Reel:
    store = store_mod.reel_store
    reel = store.get(reel_id)
    if reel is None:
        raise KeyError(reel_id)
    project = store_mod.project_dir(reel.id)
    try:
        raw = [a for a in reel.assets if a.path.startswith("uploads/")]
        if raw:
            reel = _set(reel, ReelStatus.ingesting, "Preparing your media")
            ready: list[Asset] = []
            for a in reel.assets:
                if not a.path.startswith("uploads/"):
                    ready.append(a)
                    continue
                upload = project / a.path
                if a.role == "source":
                    kind = media.kind_for(upload.name)
                    if a.kind == "audio" and kind == "video":  # voiceover mode from a video: keep its sound only
                        rel = f"media/{a.id}.m4a"
                        info = media.normalize_audio(upload, project / rel)
                    elif a.kind == "video":
                        rel = f"media/{a.id}.mp4"
                        info = media.normalize_video(upload, project / rel, on_progress=lambda n: _set(reel, ReelStatus.ingesting, f"Preparing your video: {n}%"))
                    else:
                        rel = f"media/{a.id}.m4a"
                        info = media.normalize_audio(upload, project / rel)
                    if a.kind == "video" and not info["has_audio"]:
                        raise media.MediaError("Your video has no sound to edit around.")
                    a.path, a.duration, a.width, a.height = rel, info["duration"], info["width"], info["height"]
                    a.has_audio = info["has_audio"]
                    ready.append(a)
                else:
                    new = add_asset(reel, upload, upload.name, a.role)
                    new.id = a.id
                    ready.append(new)
                upload.unlink(missing_ok=True)
            src_ready = next((a for a in ready if a.role == "source" and a.kind == "video"), None)
            if src_ready:
                try:
                    media.extract_frame(project / src_ready.path, min(1.0, src_ready.duration / 2),
                                        project / "thumb.jpg", 360)
                except media.MediaError:
                    pass
            reel = _set(reel, ReelStatus.ingesting, "Media ready", assets=ready)
        broll = [a for a in reel.assets if a.role == "broll"]
        music = next((a for a in reel.assets if a.role == "music"), None)
        recipe = get_recipe(reel.style)
        world = recipe.world if recipe is not None else ""
        place = filming.place_of(reel)
        director = studio_crew.get("director")
        note = ""
        if generated(reel):
            from orchestrator.studio import voice
            from orchestrator.studio.storyboard import write_storyboard

            if reel.script.strip():
                from orchestrator.studio.worlds import script_board

                board = script_board(reel.script)
            else:
                reel = _set(reel, ReelStatus.ingesting, "Writing the script")
                board = await write_storyboard(reel.prompt, place or reel.style, **({"names": [m.full().name for m in seat(reel)]} if in_place(reel) else {}))
            reel = _set(reel, ReelStatus.ingesting, "Recording the voiceover", storyboard=board)
            cast = seat(reel, board.scenes)
            provider, timings, total, note = await asyncio.to_thread(voice.read_aloud, board, project, reel.style, members=cast, engine=voice.engine(),
                                                                     **({"pad": 0.25, "shortest": 0.6} if place else {}))
            words, lines = edit_mod.lines_from_storyboard(board, timings)
            assets = [a for a in reel.assets if a.role != "source"]
            if provider != "none":
                assets.append(Asset(id="as_voice", kind="audio", role="source", name="Generated voice",
                                    path="audio/voice.wav", duration=total, has_audio=True))
            b = 0
            for k, line in enumerate(lines if world else []):  # pictures appear inside the scene, spread over the story
                line.why = ""
                if broll and k * len(broll) // len(lines) != (k - 1) * len(broll) // len(lines):
                    line.broll = broll[k * len(broll) // len(lines)].id
            for k, line in enumerate([] if place else lines):  # the recipe decides when to cut away to B-roll
                if edit_mod.layout_for(k, has_face=False, has_broll=bool(broll), shots=recipe.shots) == "broll":
                    line.layout, line.broll, line.why = "broll", broll[b % len(broll)].id, edit_mod.WHY["broll"]
                    b += 1
            edit = Edit(source="as_voice" if provider != "none" else "", words=words, lines=lines,
                        max_pause=3.0, cut_fillers=False, music=music.id if music else "")
            reel = _set(reel, ReelStatus.ingesting, "Building the first cut", assets=assets, voice=provider, cast=cast)
        else:
            src = source_asset(reel)
            if src is None:
                raise media.MediaError("Upload a video or a voice recording first.")
            from orchestrator.studio.transcribe import write_down

            reel = _set(reel, ReelStatus.ingesting, "Listening to every word")
            language = reel.edit.language if reel.edit else ""
            jobs = [asyncio.to_thread(write_down, project / src.path, language, src.duration)]
            if reel.mode == "talking_head":
                jobs.append(asyncio.to_thread(study_speaker, project, src, wants_cutout(reel.style)))
            words, detected, note = (await asyncio.gather(*jobs))[0]
            spellings.correct(words)
            edit_mod.mark_fillers(words)
            reel = _set(reel, ReelStatus.ingesting, "Director is storyboarding each line")
            lines = await edit_mod.direct(words, "talking_head" if filming.on_camera(reel) else reel.mode, broll, recipe,
                                          director["instructions"], director["model"])
            edit = Edit(source=src.id, language=detected, words=words, lines=lines,
                        music=music.id if music else "")
        apply_recipe_defaults(edit, recipe, generated_voice=generated(reel))
        _apply_crew_defaults(edit, generated_voice=generated(reel))
        reel.edit = edit
        if filming.filmed(reel):
            edit.lines = await filming.direct(reel, broll, recipe, director["instructions"], director["model"]) if generated(reel) else edit.lines
            for line in edit.lines:
                line.card = line.card or filming._bare(edit.words, line)
        if generated(reel) and in_place(reel):
            reel.recorded = spoken_by(reel)
        elif in_place(reel):
            recast(reel)
        if filming.filmed(reel):
            reel = await _film(project, reel)
        footage.write_footage_project(project, reel, source_duration=source_duration(reel))
        tl = edit_mod.build_timeline(edit, source_duration(reel))
        return _set(reel, ReelStatus.editing, "Ready to edit", edit=edit, duration_sec=tl.total, error=note)
    except Exception as exc:  # noqa: BLE001
        return _set(reel, ReelStatus.failed, "", error=str(exc)[:2000])


def planned_shots(edit: Edit, tl: edit_mod.Timeline) -> list[float]:
    """Seconds between visual changes in the edit: a new layout, card, cutaway or camera move."""
    shots: list[float] = []
    prev = None
    for line, span in zip(edit.lines, tl.line_spans):
        if not span:
            continue
        key = (line.layout, line.camera, line.broll) if line.layout in ("face", "broll") and line.camera == "hold" \
            else (line.id,)
        if shots and key == prev:
            shots[-1] += span[1] - span[0]
        else:
            shots.append(span[1] - span[0])
        prev = key
    return shots


def pace_review(reel: Reel, video: Path, shots: list[float], *, has_speaker: bool) -> tuple[list[str], dict]:
    """The reviewer's pace check against the style recipe: planned shot lengths, plus a scan of the render
    for frozen stretches when no one is on camera."""
    from orchestrator.studio import scan as scan_mod

    recipe = get_recipe(reel.style)
    if recipe is None:
        return [], {}
    found = None
    if not has_speaker:
        try:
            found = scan_mod.scan(video)
        except media.MediaError:
            found = None
    report = {"recipe": recipe.id, "shots": [round(s, 2) for s in shots],
              "target": list(recipe.pace.shot), "scan": found.summary() if found else None}
    return pace_notes(recipe, shots, found, has_speaker=has_speaker), report


def edit_notes(reel: Reel, tl: edit_mod.Timeline) -> list[str]:
    notes: list[str] = []
    edit = reel.edit
    if edit is None:
        return notes
    visible = [(ln, sp) for ln, sp in zip(edit.lines, tl.line_spans) if sp]
    if tl.total < 8:
        notes.append(f"Only {tl.total:.0f}s long; Shorts and Reels under 8s rarely hold attention.")
    if tl.total > 90:
        notes.append(f"{tl.total:.0f}s is over Instagram's 90s limit for API posts.")
    if visible and visible[0][0].layout == "face" and visible[0][0].camera == "hold":
        notes.append("The first line has no card or camera move; a hook card or push-in holds the first second.")
    long_static = [n + 1 for n, (ln, sp) in enumerate(visible) if sp[1] - sp[0] > 8 and ln.layout == "face"
                   and ln.camera == "hold"]
    if long_static:
        notes.append(f"Line(s) {', '.join(map(str, long_static))} hold one framing for over 8s; add a zoom or cutaway.")
    if edit.caption == "none":
        notes.append("Captions are off; most viewers watch muted.")
    for n, (a, b) in enumerate(zip(visible, visible[1:]), 1):
        if n + 1 < len(visible) and a[0].layout == b[0].layout == visible[n + 1][0].layout:
            notes.append(f"Lines {n}-{n + 2} use the same layout three times in a row.")
            break
    return notes


async def build_post_kit(reel: Reel, project: Path, video: Path, tl: edit_mod.Timeline) -> dict[str, Any]:
    edit = reel.edit
    text = footage.kept_text(edit) if edit else reel.prompt
    sentences = [s.strip() for s in re.split(r"(?<=[.?!])\s+", text) if s.strip()]
    def clip(s: str, n: int) -> str:
        return s if len(s) <= n else s[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"

    title = clip((sentences[0] if sentences else reel.prompt).rstrip("."), 70)
    caption = clip(" ".join(sentences[:2]), 280)
    longest = sorted({re.sub(r"\W", "", w).lower() for w in text.split() if len(re.sub(r"\W", "", w)) > 5},
                     key=len, reverse=True)[:5]
    hashtags = [*longest, "reels", "shorts"]
    client = llm_mod.llm_client
    if not client.stub:
        packager = studio_crew.get("packager") if "packager" in {a["id"] for a in studio_crew.list()} else None
        try:
            parsed, _ = await client.chat_json(
                system=(packager["instructions"] if packager else "") + "\n\nWrite the post for this short video. "
                       'Return only JSON {"title": <=70 chars, "caption": <=400 chars ending with a call to action, '
                       '"hashtags": [<=8 without #]}',
                user=f"Transcript: {text[:4000]}", model=(packager or {}).get("model") or None, temperature=0.6,
                role="specialist", required_keys=("title", "caption"))
            title = str(parsed.get("title") or title)[:100]
            caption = str(parsed.get("caption") or caption)[:2000]
            hashtags = [str(h).lstrip("#") for h in parsed.get("hashtags") or hashtags][:8]
        except Exception:  # noqa: BLE001 - the plain kit is fine
            pass
    covers: list[str] = []
    picks = [sp[0] + 0.7 for ln, sp in zip(edit.lines, tl.line_spans) if sp and ln.card][:3] if edit else []
    picks = picks or [min(1.0, tl.total / 2)]
    for n, at in enumerate(picks):
        try:
            media.extract_frame(video, min(at, max(tl.total - 0.1, 0)), project / "covers" / f"cover{n}.jpg", 720)
            covers.append(f"covers/cover{n}.jpg")
        except media.MediaError:
            continue
    return {"title": title, "caption": caption, "hashtags": hashtags, "covers": covers}


async def render_edit(reel_id: str, quality: str = "prototype") -> Reel:
    from orchestrator import config

    store = store_mod.reel_store
    reel = store.get(reel_id)
    if reel is None:
        raise KeyError(reel_id)
    project = store_mod.project_dir(reel.id)
    try:
        doc = render.doctor()
        if not doc["render_ready"]:
            missing = [f"{name}: {c['fix']}" for name, c in doc["checks"].items()
                       if not c["ok"] and not c.get("optional")]
            raise render.RenderError("This machine can't render yet. " + " ".join(missing))
        label = "final" if quality == "final" else "prototype"
        adopt_cutout(project, source_asset(reel))
        if needs_film(reel):
            reel = await _film(project, reel, ReelStatus.rendering)
        reel = _set(reel, ReelStatus.rendering, f"Rendering the {label}", quality=label)
        _, tl = footage.write_footage_project(project, reel, source_duration=source_duration(reel))
        q = config.settings.studio_final_quality if label == "final" else config.settings.studio_render_quality
        output = render.render(project, project / "renders" / f"{reel.id}_{label}.mp4", quality=q)
        reel = _set(reel, ReelStatus.rendering, "Reviewer and packager are checking it", video_path=str(output),
                    duration_sec=tl.total)
        review: dict[str, Any] = {"score": None, "notes": edit_notes(reel, tl), "checks": {}, "critique": False}
        pace, review["pace"] = pace_review(reel, output, planned_shots(reel.edit, tl),
                                           has_speaker=filming.on_camera(reel))
        review["notes"] += pace
        if studio_crew.active("reviewer"):
            render.check(project)
            review["checks"] = _check_report(project)
            for section, counts in review["checks"].items():
                if isinstance(counts, dict) and counts.get("errors"):
                    review["notes"].append(f"HyperFrames {section} check found {counts['errors']} error(s).")
        kit = await build_post_kit(reel, project, output, tl)
        return _set(reel, ReelStatus.review, f"{label.title()} ready for your review", review=review,
                    post_kit=kit, error="")
    except Exception as exc:  # noqa: BLE001
        return _set(reel, ReelStatus.failed, "", error=str(exc)[:2000])
