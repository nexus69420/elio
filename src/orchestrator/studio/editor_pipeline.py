"""Editor production: ingest (normalise, transcribe, cut, direct) -> creator edits -> render -> review -> post kit."""
from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

from orchestrator.llm import client as llm_mod
from orchestrator.studio import edit as edit_mod
from orchestrator.studio import footage, media, render
from orchestrator.studio import store as store_mod
from orchestrator.studio.crew import studio_crew
from orchestrator.studio.review import _check_report
from orchestrator.studio.schemas import Asset, Edit, Reel, ReelStatus
from orchestrator.studio.styles import get_style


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


def _apply_crew_defaults(edit: Edit, *, generated_voice: bool) -> None:
    """Starting settings come from the crew (Agents page): Cutter, Sound designer, Captioner."""
    cutter = studio_crew.get("cutter")
    if generated_voice or not cutter["enabled"]:
        edit.max_pause, edit.cut_fillers = 3.0, False
    else:
        edit.max_pause = float(cutter["settings"].get("max_pause") or 0.35)
        edit.cut_fillers = bool(cutter["settings"].get("cut_fillers", True))
    sound = studio_crew.get("sound_designer")
    edit.sfx = bool(sound["enabled"])
    edit.music_volume = float(sound["settings"].get("music_volume") or 0.14)
    captioner = studio_crew.get("captioner")
    edit.caption_words = max(1, min(int(captioner["settings"].get("words_per_caption") or 3), 6))
    if not captioner["enabled"]:
        edit.caption = "none"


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
                        info = media.normalize_video(upload, project / rel)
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
        if reel.mode == "broll":
            from orchestrator.studio import voice
            from orchestrator.studio.storyboard import write_storyboard

            reel = _set(reel, ReelStatus.ingesting, "Writing the script")
            board = await write_storyboard(reel.prompt, reel.style)
            reel = _set(reel, ReelStatus.ingesting, "Recording the voiceover", storyboard=board)
            provider, timings, total = voice.synthesize(board, project, reel.style)
            words, lines = edit_mod.lines_from_storyboard(board, timings)
            assets = [a for a in reel.assets if a.role != "source"]
            if provider != "none":
                assets.append(Asset(id="as_voice", kind="audio", role="source", name="Generated voice",
                                    path="audio/voice.wav", duration=total, has_audio=True))
            for k, line in enumerate(lines):  # cut away to B-roll on every other line
                if broll and k % 2 == 1:
                    line.layout, line.broll, line.why = "broll", broll[(k // 2) % len(broll)].id, edit_mod.WHY["broll"]
            edit = Edit(source="as_voice" if provider != "none" else "", words=words, lines=lines,
                        max_pause=3.0, cut_fillers=False, music=music.id if music else "")
            reel = _set(reel, ReelStatus.ingesting, "Building the first cut", assets=assets, voice=provider)
        else:
            src = source_asset(reel)
            if src is None:
                raise media.MediaError("Upload a video or a voice recording first.")
            from orchestrator.studio.transcribe import transcribe

            reel = _set(reel, ReelStatus.ingesting, "Listening to every word")
            language = reel.edit.language if reel.edit else ""
            words, detected = await asyncio.to_thread(transcribe, project / src.path, language)
            edit_mod.mark_fillers(words)
            director = studio_crew.get("director")
            reel = _set(reel, ReelStatus.ingesting, "Director is storyboarding each line")
            lines = await edit_mod.direct(words, reel.mode, broll, get_style(reel.style)["name"],
                                          director["instructions"], director["model"])
            edit = Edit(source=src.id, language=detected, words=words, lines=lines,
                        music=music.id if music else "")
        _apply_crew_defaults(edit, generated_voice=reel.mode == "broll")
        reel.edit = edit
        footage.write_footage_project(project, reel, source_duration=source_duration(reel))
        tl = edit_mod.build_timeline(edit, source_duration(reel))
        return _set(reel, ReelStatus.editing, "Ready to edit", edit=edit, duration_sec=tl.total, error="")
    except Exception as exc:  # noqa: BLE001
        return _set(reel, ReelStatus.failed, "", error=str(exc)[:2000])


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
        reel = _set(reel, ReelStatus.rendering, f"Rendering the {label}", quality=label)
        _, tl = footage.write_footage_project(project, reel, source_duration=source_duration(reel))
        q = config.settings.studio_final_quality if label == "final" else config.settings.studio_render_quality
        output = render.render(project, project / "renders" / f"{reel.id}_{label}.mp4", quality=q)
        reel = _set(reel, ReelStatus.rendering, "Reviewer and packager are checking it", video_path=str(output),
                    duration_sec=tl.total)
        review: dict[str, Any] = {"score": None, "notes": edit_notes(reel, tl), "checks": {}, "critique": False}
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
