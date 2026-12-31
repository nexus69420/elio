from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel, Field, ValidationError

from orchestrator.audit import audit_log
from orchestrator.auth import require_actor
from orchestrator.studio import cast as cast_mod
from orchestrator.studio import filming
from orchestrator.studio import composition, publishing, render, social
from orchestrator.studio.crew import CrewUpdate, studio_crew
from orchestrator.studio import store as store_mod
from orchestrator.studio.schemas import (ACTIVE_STATUSES, VIDEO_MODES, Asset, Edit, PublishRequest, Reel,
                                         ReelCreate, ReelRevise, ReelStatus)
from orchestrator.studio.styles import STYLES, is_style, list_styles
from orchestrator.llm import client as llm_mod
from orchestrator.studio.recipes import get_recipe

router = APIRouter(prefix="/v1/studio", dependencies=[Depends(require_actor)])


def _enqueue(reel: Reel) -> None:
    from orchestrator.worker import produce_reel_job

    produce_reel_job.delay(reel.id)


def _get(reel_id: str) -> Reel:
    reel = store_mod.reel_store.get(reel_id)
    if reel is None:
        raise HTTPException(404, "Reel not found")
    return reel


@router.get("/doctor")
async def studio_doctor() -> dict:
    return {**render.doctor(), "writer": not llm_mod.llm_client.stub}  # writer: a model is connected to write scripts


@router.get("/styles")
async def studio_styles() -> list[dict]:
    return list_styles()


@router.get("/styles/{style_id}/preview", response_class=HTMLResponse)
async def style_preview(style_id: str) -> HTMLResponse:
    """A looping live preview of a style with sample text (for the Home carousel)."""
    if not is_style(style_id):
        raise HTTPException(404, "Unknown style")
    return HTMLResponse(composition.preview_html(style_id))


# ---------------------------------------------------------------- characters

@router.get("/characters")
async def studio_characters() -> dict:
    """The cast: Elio's own characters, the creator's changed ones, and what they can wear."""
    return {"characters": [*cast_mod.mine(), *cast_mod.built_in()],
            "outfits": [{"id": k, "name": v, "art": art} for art in ("2d", "3d") for k, v in cast_mod.outfits_of(art).items()],
            "most": {"2d": cast_mod.MOST, "3d": cast_mod.MOST_3D}}


@router.post("/characters")
async def keep_character(body: cast_mod.Member) -> dict:
    return cast_mod.keep(body)


@router.put("/characters/{char_id}")
async def change_character(char_id: str, body: cast_mod.Member) -> dict:
    try:
        return cast_mod.keep(body, char_id)
    except KeyError:
        raise HTTPException(404, "Character not found") from None


@router.delete("/characters/{char_id}")
async def remove_character(char_id: str) -> dict:
    try:
        cast_mod.remove(char_id)
    except KeyError:
        raise HTTPException(404, "Character not found") from None
    return {"removed": char_id}


@router.post("/characters/{char_id}/restore")
async def restore_character(char_id: str) -> dict:
    try:
        cast_mod.remove(char_id, hidden=False)
    except KeyError:
        raise HTTPException(404, "Character not found") from None
    return {"restored": char_id}


@router.get("/characters/portrait", response_class=HTMLResponse)
async def character_portrait(art: str = "2d") -> HTMLResponse:
    """A page that draws one character, or for 3D any number of them. The picker tells it who and what they wear."""
    from orchestrator.studio import worlds2d, worlds3d

    if art == "3d":
        return HTMLResponse(worlds3d.portraits())

    return HTMLResponse(worlds2d.portrait(cast_mod.Member(character="nora")))


@router.post("/characters/voice")
async def character_voice(body: cast_mod.Member) -> Response:
    """A short line in a character's voice."""
    import tempfile

    from orchestrator.studio import elevenlabs, voice

    if voice.engine() == "elevenlabs":
        try:
            return Response(await elevenlabs.preview(body.full().say_eleven(voice.is_hindi(body.full().name))[0]), media_type="audio/mpeg")
        except elevenlabs.ElevenLabsError as exc:
            raise HTTPException(502, str(exc)) from None
    if voice.resolve_provider() != "say":
        raise HTTPException(409, "Voices need the Narrator switched on, on a Mac.")
    with tempfile.TemporaryDirectory(prefix="elio-voice-") as tmp:
        out = Path(tmp) / "voice.wav"
        try:
            await run_in_threadpool(voice.sample, body, out)
        except (OSError, subprocess.SubprocessError):
            raise HTTPException(502, "That voice could not be played.") from None
        return Response(out.read_bytes(), media_type="audio/wav")


# ---------------------------------------------------------------- crew (Agents page)

@router.get("/voices")
async def studio_voices() -> list[str]:
    from orchestrator.studio.voice import available_voices

    return sorted(available_voices())


@router.get("/crew")
async def crew_list() -> list[dict]:
    return studio_crew.list()


@router.put("/crew/{agent_id}")
async def crew_update(agent_id: str, body: CrewUpdate, actor: str = Depends(require_actor)) -> dict:
    try:
        agent = studio_crew.update(agent_id, body)
    except KeyError:
        raise HTTPException(404, "Unknown agent") from None
    audit_log.record(actor=actor, action="studio.crew.update", resource_type="studio_agent", resource_id=agent_id)
    return agent


@router.post("/crew/{agent_id}/reset")
async def crew_reset(agent_id: str, actor: str = Depends(require_actor)) -> dict:
    try:
        agent = studio_crew.reset(agent_id)
    except KeyError:
        raise HTTPException(404, "Unknown agent") from None
    audit_log.record(actor=actor, action="studio.crew.reset", resource_type="studio_agent", resource_id=agent_id)
    return agent


# ---------------------------------------------------------------- social accounts

class SocialAppBody(BaseModel):
    client_id: str = ""
    client_secret: str = ""


def _platform(platform: str) -> str:
    if platform not in social.PLATFORMS:
        raise HTTPException(404, "Unknown platform")
    return platform


class SpellingBody(BaseModel):
    was: str = Field(min_length=1, max_length=200)
    now: str = Field(min_length=1, max_length=200)


@router.get("/spellings")
async def spellings_list() -> dict[str, str]:
    from orchestrator.studio import spellings

    return spellings.remembered()


@router.post("/spellings")
async def spellings_add(body: SpellingBody, actor: str = Depends(require_actor)) -> dict[str, str]:
    """Write a word this way in every new upload."""
    from orchestrator.studio import spellings

    try:
        known = spellings.remember(body.was, body.now)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    audit_log.record(actor=actor, action="studio.spelling.remember", resource_type="spelling", resource_id="list")
    return known


@router.delete("/spellings")
async def spellings_remove(was: str, actor: str = Depends(require_actor)) -> dict[str, str]:
    from orchestrator.studio import spellings

    audit_log.record(actor=actor, action="studio.spelling.forget", resource_type="spelling", resource_id="list")
    return spellings.forget(was)


@router.get("/elevenlabs")
async def elevenlabs_status() -> dict:
    from orchestrator.studio import elevenlabs

    return elevenlabs.public_view()


class SubtitlesBody(BaseModel):
    on: bool


@router.put("/elevenlabs/subtitles")
async def elevenlabs_subtitles(body: SubtitlesBody, actor: str = Depends(require_actor)) -> dict:
    """Whether the sound of uploads may be sent to ElevenLabs for subtitles."""
    from orchestrator.studio import elevenlabs

    audit_log.record(actor=actor, action=f"studio.elevenlabs.subtitles.{'on' if body.on else 'off'}", resource_type="elevenlabs", resource_id="account")
    return elevenlabs.set_subtitles(body.on)


@router.get("/elevenlabs/voices")
async def elevenlabs_voices() -> list[dict]:
    """Voices to pick from, or none when ElevenLabs is not what reads new videos."""
    from orchestrator.studio import elevenlabs, voice

    if voice.engine() != "elevenlabs":
        return []
    try:
        return await elevenlabs.voices()
    except elevenlabs.ElevenLabsError as exc:
        raise HTTPException(502, str(exc)) from None


@router.post("/elevenlabs/connect")
async def elevenlabs_connect(actor: str = Depends(require_actor)) -> dict:
    from orchestrator.studio import elevenlabs

    url = elevenlabs.start()
    audit_log.record(actor=actor, action="studio.elevenlabs.connect", resource_type="elevenlabs", resource_id="account")
    return {"url": url}


@router.delete("/elevenlabs")
async def elevenlabs_disconnect(actor: str = Depends(require_actor)) -> dict:
    from orchestrator.studio import elevenlabs

    view = await elevenlabs.disconnect()
    audit_log.record(actor=actor, action="studio.elevenlabs.disconnect", resource_type="elevenlabs", resource_id="account")
    return view


@router.get("/social")
async def social_status() -> dict:
    return social.public_view()


@router.put("/social/{platform}/app")
async def social_app(platform: str, body: SocialAppBody, actor: str = Depends(require_actor)) -> dict:
    view = social.set_app(_platform(platform), body.client_id, body.client_secret)
    audit_log.record(actor=actor, action="studio.social.app", resource_type="social", resource_id=platform)
    return view


@router.post("/social/{platform}/connect")
async def social_connect(platform: str, actor: str = Depends(require_actor)) -> dict:
    try:
        url = social.start(_platform(platform))
    except social.SocialError as exc:
        raise HTTPException(409, str(exc)) from None
    audit_log.record(actor=actor, action="studio.social.connect", resource_type="social", resource_id=platform)
    return {"url": url}


@router.delete("/social/{platform}")
async def social_disconnect(platform: str, actor: str = Depends(require_actor)) -> dict:
    view = social.disconnect(_platform(platform))
    audit_log.record(actor=actor, action="studio.social.disconnect", resource_type="social", resource_id=platform)
    return view


@router.post("/reels", response_model=Reel)
async def create_reel(body: ReelCreate, actor: str = Depends(require_actor)) -> Reel:
    if not is_style(body.style):
        raise HTTPException(422, f"Unknown style. Choose one of: {', '.join(STYLES)} or one of My styles")
    reel = store_mod.reel_store.save(Reel(prompt=body.prompt.strip(), style=body.style))
    audit_log.record(actor=actor, action="studio.reel.create", resource_type="reel", resource_id=reel.id)
    _enqueue(reel)
    return reel


@router.get("/reels", response_model=list[Reel])
async def list_reels(limit: int = 50) -> list[Reel]:
    limit = max(1, min(limit, 200))
    return [r for r in store_mod.reel_store.list_recent(limit=limit + 40) if not r.lab][:limit]


@router.get("/trash", response_model=list[Reel])
async def list_trash() -> list[Reel]:
    return [r for r in store_mod.reel_store.trashed() if not r.lab]


@router.get("/reels/{reel_id}", response_model=Reel)
async def get_reel(reel_id: str) -> Reel:
    return _get(reel_id)


def _age_seconds(iso: str) -> float:
    return (datetime.now(timezone.utc) - datetime.fromisoformat(iso)).total_seconds()


class ReelRename(BaseModel):
    name: str = Field(min_length=1, max_length=120)


@router.patch("/reels/{reel_id}", response_model=Reel)
async def rename_reel(reel_id: str, body: ReelRename) -> Reel:
    _get(reel_id)
    return store_mod.reel_store.rename(reel_id, body.name.strip())


@router.delete("/reels/{reel_id}")
async def delete_reel(reel_id: str, actor: str = Depends(require_actor)) -> dict:
    """Move a video to Elio's trash; `restore` brings it back."""
    reel = _get(reel_id)
    if reel.status in ACTIVE_STATUSES and _age_seconds(reel.updated_at) < 900:
        raise HTTPException(409, "Elio is still working on this video. Delete it when that finishes.")
    if any(p.status in ("scheduled", "posting") for p in reel.posts):
        raise HTTPException(409, "This video has a post waiting to go out. Cancel the post first.")
    store_mod.reel_store.trash(reel.id)
    audit_log.record(actor=actor, action="studio.reel.delete", resource_type="reel", resource_id=reel.id)
    return {"deleted": reel.id}


@router.post("/reels/{reel_id}/restore", response_model=Reel)
async def restore_reel(reel_id: str, actor: str = Depends(require_actor)) -> Reel:
    if store_mod.reel_store.get(reel_id) is not None or not reel_id.startswith("reel_") or not reel_id.isidentifier():
        raise HTTPException(409, "This video is not in the trash")
    try:
        reel = store_mod.reel_store.restore(reel_id)
    except KeyError:
        raise HTTPException(404, "This video is not in the trash") from None
    audit_log.record(actor=actor, action="studio.reel.restore", resource_type="reel", resource_id=reel.id)
    return reel


@router.get("/reels/{reel_id}/video")
async def reel_video(reel_id: str) -> FileResponse:
    reel = _get(reel_id)
    path = Path(reel.video_path) if reel.video_path else None
    root = store_mod.project_dir(reel.id)
    if not path or not path.exists() or root not in path.resolve().parents:
        raise HTTPException(404, "This reel has no rendered video yet")
    return FileResponse(path, media_type="video/mp4", filename=f"{reel.id}.mp4")


def _decide(reel_id: str, status: ReelStatus, actor: str) -> Reel:
    reel = _get(reel_id)
    if reel.status != ReelStatus.review:
        raise HTTPException(409, "Only a rendered reel waiting for review can be approved or rejected")
    reel.status = status
    reel.stage_detail = "Approved" if status == ReelStatus.approved else "Rejected"
    reel = store_mod.reel_store.save(reel)
    audit_log.record(actor=actor, action=f"studio.reel.{status.value}", resource_type="reel", resource_id=reel.id)
    return reel


@router.post("/reels/{reel_id}/approve", response_model=Reel)
async def approve_reel(reel_id: str, actor: str = Depends(require_actor)) -> Reel:
    return _decide(reel_id, ReelStatus.approved, actor)


@router.post("/reels/{reel_id}/reject", response_model=Reel)
async def reject_reel(reel_id: str, actor: str = Depends(require_actor)) -> Reel:
    return _decide(reel_id, ReelStatus.rejected, actor)


@router.post("/reels/{reel_id}/revise", response_model=Reel)
async def revise_reel(reel_id: str, body: ReelRevise, actor: str = Depends(require_actor)) -> Reel:
    """Make a new version from this reel's storyboard and the creator's note."""
    parent = _get(reel_id)
    if parent.status in ACTIVE_STATUSES:
        raise HTTPException(409, "Wait for this reel to finish before revising it")
    if parent.edit is not None:
        raise HTTPException(409, "Change this video in the Editor")
    if parent.storyboard is None:
        raise HTTPException(409, "This reel has no storyboard to revise; start a new reel instead")
    child = store_mod.reel_store.save(Reel(prompt=parent.prompt, style=parent.style, parent_id=parent.id,
                                           revision_note=body.note.strip()))
    audit_log.record(actor=actor, action="studio.reel.revise", resource_type="reel", resource_id=child.id)
    _enqueue(child)
    return child


@router.post("/reels/{reel_id}/retry", response_model=Reel)
async def retry_reel(reel_id: str, actor: str = Depends(require_actor)) -> Reel:
    reel = _get(reel_id)
    if reel.status != ReelStatus.failed:
        raise HTTPException(409, "Only a failed reel can be retried")
    if reel.edit is not None and reel.edit.words:  # the edit is fine, only the render failed: back to the editor
        reel.status, reel.error, reel.stage_detail = ReelStatus.editing, "", "Ready to edit"
        return store_mod.reel_store.save(reel)
    reel.status, reel.error, reel.stage_detail = ReelStatus.queued, "", "Queued again"
    if reel.edit is not None:
        reel.status = ReelStatus.ingesting
    reel = store_mod.reel_store.save(reel)
    audit_log.record(actor=actor, action="studio.reel.retry", resource_type="reel", resource_id=reel.id)
    (_enqueue if reel.edit is None else _enqueue_ingest)(reel)
    return reel


# ---------------------------------------------------------------- publishing

def _enqueue_post(reel: Reel, post) -> None:
    from orchestrator.worker import publish_post_job

    when = publishing.parse_when(post.scheduled_at)
    publish_post_job.apply_async(args=[reel.id, post.id], eta=when)


@router.post("/reels/{reel_id}/publish", response_model=Reel)
async def publish_reel(reel_id: str, body: PublishRequest, actor: str = Depends(require_actor)) -> Reel:
    reel = _get(reel_id)
    if reel.status != ReelStatus.approved:
        raise HTTPException(409, "Approve the reel before posting it")
    try:
        posts = publishing.build_posts(reel, body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    reel.posts = [*reel.posts, *posts]
    reel = store_mod.reel_store.save(reel)
    for post in posts:
        _enqueue_post(reel, post)
        audit_log.record(actor=actor, action=f"studio.post.{post.platform}", resource_type="reel",
                         resource_id=reel.id, detail={"post_id": post.id, "scheduled_at": post.scheduled_at})
    return reel


@router.post("/reels/{reel_id}/posts/{post_id}/cancel", response_model=Reel)
async def cancel_post(reel_id: str, post_id: str, actor: str = Depends(require_actor)) -> Reel:
    reel = _get(reel_id)
    post = next((p for p in reel.posts if p.id == post_id), None)
    if post is None:
        raise HTTPException(404, "Post not found")
    if post.status not in {"scheduled", "failed"}:
        raise HTTPException(409, "Only a scheduled or failed post can be canceled")
    post.status = "canceled"
    reel = store_mod.reel_store.save(reel)
    audit_log.record(actor=actor, action="studio.post.cancel", resource_type="reel", resource_id=reel.id)
    return reel


@router.post("/reels/{reel_id}/posts/{post_id}/retry", response_model=Reel)
async def retry_post(reel_id: str, post_id: str, actor: str = Depends(require_actor)) -> Reel:
    reel = _get(reel_id)
    post = next((p for p in reel.posts if p.id == post_id), None)
    if post is None:
        raise HTTPException(404, "Post not found")
    if post.status != "failed":
        raise HTTPException(409, "Only a failed post can be retried")
    post.scheduled_at = ""
    reel = store_mod.reel_store.save(reel)
    _enqueue_post(reel, post)
    audit_log.record(actor=actor, action="studio.post.retry", resource_type="reel", resource_id=reel.id)
    return reel


# ---------------------------------------------------------------- editor (your footage, voice, B-roll)

MAX_UPLOAD_BYTES = 1024 * 1024 * 1024  # 1 GB per file


def _save_upload(upload: UploadFile, folder: Path) -> Path:
    from orchestrator.studio import media

    name = Path(upload.filename or "upload").name.replace("/", "_")[:120] or "upload"
    media.kind_for(name)  # rejects unsupported types early
    folder.mkdir(parents=True, exist_ok=True)
    dst = folder / name
    size = 0
    with dst.open("wb") as out:
        while chunk := upload.file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_UPLOAD_BYTES:
                out.close()
                dst.unlink(missing_ok=True)
                raise HTTPException(413, "Files up to 1 GB.")
            out.write(chunk)
    return dst


def _enqueue_ingest(reel: Reel) -> None:
    from orchestrator.worker import ingest_edit_job

    ingest_edit_job.delay(reel.id)


@router.post("/projects", response_model=Reel)
async def create_project(
    mode: str = Form(...),
    style: str = Form("kinetic"),
    prompt: str = Form(""),
    script: str = Form(""),
    language: str = Form(""),
    cast: str = Form(""),
    place: str = Form(""),
    file: Optional[UploadFile] = File(None),
    broll: list[UploadFile] = File(default=[]),
    music: Optional[UploadFile] = File(None),
    track: str = Form(""),
    actor: str = Depends(require_actor),
) -> Reel:
    """Start any kind of video: your talking head, a voice recording, a prompt, or a prompt plus B-roll."""
    from orchestrator.studio import media

    if mode not in VIDEO_MODES:
        raise HTTPException(422, f"mode must be one of {', '.join(VIDEO_MODES)}")
    if not is_style(style):
        raise HTTPException(422, "Unknown style")
    recipe = get_recipe(style)
    if mode == "talking_head" and recipe is not None and recipe.world:
        raise HTTPException(422, "That style draws its own host. Pick one from Edit my video, or start from your voice.")
    try:
        filming.restyle(start := Reel(prompt="new", mode=mode), style, place)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    animated = bool(filming.place_of(start))
    try:
        members = [cast_mod.Member(**m) for m in json.loads(cast or "[]")][:cast_mod.MOST] if animated else []
    except (ValueError, TypeError, ValidationError):
        raise HTTPException(422, "Pick the characters again") from None
    if animated and mode in ("faceless", "broll"):
        if len(script.strip()) > 6000:
            raise HTTPException(422, "Keep the script under 6,000 characters (about six minutes).")
        if not script.strip():
            if len(prompt.strip()) < 3:
                raise HTTPException(422, "Write a script, or describe the video")
            if llm_mod.llm_client.stub:
                raise HTTPException(422, "Elio needs an AI model to write a script. Paste your own script, or connect a model in Settings.")
        prompt = prompt.strip() or script.strip()[:200]
    elif mode == "faceless":
        if len(prompt.strip()) < 3:
            raise HTTPException(422, "Describe the video")
        reel = store_mod.reel_store.save(Reel(prompt=prompt.strip(), style=style))
        audit_log.record(actor=actor, action="studio.reel.create", resource_type="reel", resource_id=reel.id)
        _enqueue(reel)
        return reel
    if mode in ("talking_head", "voiceover") and file is None:
        raise HTTPException(422, "Upload your video or voice recording")
    if mode == "broll" and len(prompt.strip()) < 3:
        raise HTTPException(422, "Describe the story the B-roll should tell")
    title = prompt.strip() or Path(file.filename or "My video").stem if file else prompt.strip()
    reel = Reel(prompt=(title or "My video")[:4000], style=style, mode=mode, place=start.place, script=script.strip() if animated else "", cast=members,
                status=ReelStatus.ingesting, stage_detail="Uploading")
    reel.edit = Edit(language=language.strip()[:8])
    project = store_mod.project_dir(reel.id)
    uploads = project / "uploads"
    try:
        if file is not None:
            kind = media.kind_for(file.filename or "")
            if mode == "talking_head" and kind != "video":
                raise HTTPException(422, "Upload a video for a talking-head edit (or choose Voiceover).")
            if mode == "voiceover" and kind == "image":
                raise HTTPException(422, "Upload a voice recording or a video with sound.")
            raw = await run_in_threadpool(_save_upload, file, uploads)
            reel.assets.append(Asset(kind="video" if mode == "talking_head" else "audio", role="source",
                                     name=raw.name, path=f"uploads/{raw.name}"))
        for item in broll:
            raw = await run_in_threadpool(_save_upload, item, uploads)
            reel.assets.append(Asset(kind=media.kind_for(raw.name), role="broll", name=raw.name,
                                     path=f"uploads/{raw.name}"))
        if music is not None:
            raw = await run_in_threadpool(_save_upload, music, uploads)
            reel.assets.append(Asset(kind="audio", role="music", name=raw.name, path=f"uploads/{raw.name}"))
        elif track:
            from orchestrator.studio import music as music_mod

            if track not in music_mod.TRACKS:
                raise HTTPException(422, "Unknown music track")
            await run_in_threadpool(music_mod.add_track, reel.assets, project, track)
    except media.MediaError as exc:
        raise HTTPException(422, str(exc)) from None
    reel = store_mod.reel_store.save(reel)
    audit_log.record(actor=actor, action="studio.project.create", resource_type="reel", resource_id=reel.id,
                     detail={"mode": mode})
    _enqueue_ingest(reel)
    return reel


def _editable(reel_id: str) -> Reel:
    reel = _get(reel_id)
    if reel.edit is None:
        raise HTTPException(409, "This video was made from a prompt; use Revise instead")
    if reel.status in ACTIVE_STATUSES:
        raise HTTPException(409, "Wait for the current step to finish")
    return reel


def _touch(reel: Reel) -> Reel:
    """Any change sends the video back to editing; the last render stays playable until a new one."""
    if reel.status in (ReelStatus.review, ReelStatus.approved, ReelStatus.rejected, ReelStatus.failed):
        reel.status = ReelStatus.editing
        reel.stage_detail = "Edited since the last render"
    reel.error = ""
    return store_mod.reel_store.save(reel)


class EditBody(BaseModel):
    edit: Edit
    style: str = ""
    place: str = ""  # with an editing style on a character: where they are
    base: str = ""  # updated_at of the version this was made from


@router.put("/reels/{reel_id}/edit", response_model=Reel)
async def save_edit(reel_id: str, body: EditBody) -> Reel:
    reel = _editable(reel_id)
    if body.base and body.base != reel.updated_at:  # another window saved since: never write an old copy over it
        raise HTTPException(412, "This video was changed somewhere else")
    if body.style:
        if not is_style(body.style):
            raise HTTPException(422, "Unknown style")
        from orchestrator.studio.editor_pipeline import settle

        settle(reel)
        try:
            filming.restyle(reel, body.style, body.place)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
    if len(body.edit.words) != len(reel.edit.words):
        raise HTTPException(422, "The transcript can't change length; cut words instead")
    ids = {a.id for a in reel.assets}
    for line in body.edit.lines:
        if line.broll and line.broll not in ids:
            line.broll = ""
    if body.edit.music and body.edit.music not in ids:
        body.edit.music = ""
    body.edit.source = reel.edit.source
    from orchestrator.studio import edit as edit_mod

    try:
        edit_mod.check_lines(body.edit)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    reel.edit = body.edit
    from orchestrator.studio.editor_pipeline import source_duration

    reel.duration_sec = edit_mod.build_timeline(reel.edit, source_duration(reel)).total
    return _touch(reel)


class ScriptLine(BaseModel):
    id: str = ""  # empty = a new line
    say: str = Field(max_length=600)
    speaker: Optional[int] = Field(default=None, ge=0, lt=3)


class ScriptBody(BaseModel):
    lines: list[ScriptLine] = Field(min_length=1, max_length=80)
    base: str = ""


@router.put("/reels/{reel_id}/script", response_model=Reel)
async def save_script(reel_id: str, body: ScriptBody, actor: str = Depends(require_actor)) -> Reel:
    """Change what is said, line by line, and record it again."""
    from orchestrator.studio import edit as edit_mod
    from orchestrator.studio.editor_pipeline import can_rewrite, in_place, recast

    reel = _editable(reel_id)
    if body.base and body.base != reel.updated_at:
        raise HTTPException(412, "This video was changed somewhere else")
    if not can_rewrite(reel):
        raise HTTPException(409, "The words come from a real recording, so they can be cut but not rewritten")
    if sum(len(ln.say) for ln in body.lines) > 6000:
        raise HTTPException(422, "Keep the script under 6,000 characters (about six minutes).")
    try:
        changed = edit_mod.set_script(reel.edit, [ln.model_dump() for ln in body.lines])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    if not changed:
        return reel
    if in_place(reel):
        recast(reel)
    reel = _touch(reel)
    reel.recorded = ["changed"]
    audit_log.record(actor=actor, action="studio.edit.script", resource_type="reel", resource_id=reel.id)
    return _record(reel)


class WriteBody(BaseModel):
    idea: str = Field(min_length=3, max_length=4000)
    style: str
    seconds: int = Field(default=30, ge=10, le=120)
    language: Literal["", "english", "hinglish", "hindi"] = ""
    names: list[str] = Field(default=[], max_length=3)


WRITE_IN = {"english": "Write it in English.", "hinglish": "Write it in Hinglish: natural spoken Hindi mixed with English, all in English letters.",
            "hindi": "Write it in Hindi, in Devanagari script."}


@router.post("/script")
async def write_script(body: WriteBody) -> dict:
    """Turn an idea into a script the creator can read and change before anything is made."""
    from orchestrator.studio.storyboard import write_storyboard

    if not is_style(body.style):
        raise HTTPException(422, "Unknown style")
    if llm_mod.llm_client.stub:
        raise HTTPException(422, "Elio needs an AI model to write a script. Paste your own script, or connect a model in Settings.")
    brief = " ".join(filter(None, [body.idea.strip(), WRITE_IN.get(body.language, ""), f"The video is about {body.seconds} seconds long."]))
    names = [n.strip()[:20] for n in body.names if n.strip()]
    try:
        board = await write_storyboard(brief, body.style, seconds=body.seconds, **({"names": names} if names else {}))
    except Exception as exc:  # noqa: BLE001 - model errors are shown to the creator
        raise HTTPException(502, f"The script could not be written: {str(exc)[:300]}") from None
    many = len({s.speaker for s in board.scenes}) > 1
    rows = []
    for s in board.scenes:
        who = (names[s.speaker] if s.speaker < len(names) else s.name) or f"Speaker {s.speaker + 1}"
        said = re.sub(r"\s+", " ", s.voiceover).strip()
        rows.append(f"{who}: {said}" if many else said)
    return {"title": board.title, "script": "\n".join(rows)}


class TrackBody(BaseModel):
    track: str


@router.get("/music")
async def music_list() -> list[dict[str, str]]:
    from orchestrator.studio import music

    return music.public()


@router.post("/reels/{reel_id}/music", response_model=Reel)
async def use_track(reel_id: str, body: TrackBody) -> Reel:
    """Put one of Elio's own tracks under the video."""
    from orchestrator.studio import music

    reel = _editable(reel_id)
    try:
        track = await run_in_threadpool(music.add_track, reel.assets, store_mod.project_dir(reel.id), body.track)
    except KeyError:
        raise HTTPException(404, "Track not found") from None
    reel.edit.music = track.id
    return _touch(reel)


@router.post("/reels/{reel_id}/copy", response_model=Reel)
async def copy_reel(reel_id: str, actor: str = Depends(require_actor)) -> Reel:
    """Another version to try things on; the first one stays as it is."""
    reel = _editable(reel_id)
    if not reel.edit.words:
        raise HTTPException(409, "There is nothing to copy yet")
    fresh = Reel(prompt="copy")
    title = reel.name or (reel.post_kit or {}).get("title") or (reel.storyboard.title if reel.storyboard else "") or reel.prompt
    copy = reel.model_copy(deep=True, update={
        "id": fresh.id, "media_token": fresh.media_token, "created_at": fresh.created_at, "name": f"{title[:110]} (copy)", "posts": [], "video_path": "",
        "quality": "", "review": {}, "post_kit": {}, "status": ReelStatus.editing, "stage_detail": "Ready to edit", "error": ""})
    await run_in_threadpool(shutil.copytree, store_mod.project_dir(reel.id), store_mod.project_dir(copy.id), dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("renders", "covers", "cover.jpg", "uploads"))
    copy = store_mod.reel_store.save(copy)
    audit_log.record(actor=actor, action="studio.reel.copy", resource_type="reel", resource_id=copy.id)
    return copy


class CastBody(BaseModel):
    cast: list[cast_mod.Member] = Field(min_length=1, max_length=cast_mod.MOST)


@router.put("/reels/{reel_id}/cast", response_model=Reel)
async def save_cast(reel_id: str, body: CastBody) -> Reel:
    """Change who is in the video: their names, clothes and voices, or the character altogether."""
    from orchestrator.studio.editor_pipeline import in_place, recast, spoken_by

    reel = _editable(reel_id)
    if not in_place(reel):
        raise HTTPException(409, "Only videos with characters you can pick have a cast")
    reel.recorded = reel.recorded or spoken_by(reel)  # a video from before the cast keeps its voice until someone changes it
    from orchestrator.studio.worlds import WORLDS

    art = WORLDS[filming.place_of(reel)]["art"]
    reel.cast = [*(m for m in body.cast if m.art == art), *(m for m in reel.cast if m.art != art)]
    recast(reel)  # nobody who speaks can be left out
    return _spoken(_touch(reel))


@router.post("/reels/{reel_id}/voices", response_model=Reel)
async def record_voices(reel_id: str) -> Reel:
    """Read the lines again after giving them to someone else."""
    return _spoken(_editable(reel_id))


class ReadWithBody(BaseModel):
    engine: Literal["elevenlabs", "say"]


@router.put("/reels/{reel_id}/voices", response_model=Reel)
async def read_with(reel_id: str, body: ReadWithBody, actor: str = Depends(require_actor)) -> Reel:
    """Read this whole video again with ElevenLabs, or with the Mac's voices."""
    from orchestrator.studio import elevenlabs
    from orchestrator.studio.editor_pipeline import can_rewrite

    reel = _editable(reel_id)
    if not can_rewrite(reel):
        raise HTTPException(409, "Only videos Elio reads aloud can change voices")
    if body.engine == "elevenlabs" and not elevenlabs.connected():
        raise HTTPException(409, "Connect ElevenLabs on the Accounts page first")
    reel.voice, reel.recorded = body.engine, ["changed"]
    audit_log.record(actor=actor, action="studio.edit.voices", resource_type="reel", resource_id=reel.id)
    return _record(reel)


def _spoken(reel: Reel) -> Reel:
    """Record the lines again when they are now said by someone with another voice, and film whoever says them again if they changed."""
    from orchestrator.studio.editor_pipeline import needs_film, needs_voices

    if needs_voices(reel):
        return _record(reel)
    if not needs_film(reel):
        return reel
    from orchestrator.worker import film_job

    reel.status, reel.stage_detail = ReelStatus.ingesting, "Filming your characters"
    reel = store_mod.reel_store.save(reel)
    film_job.delay(reel.id)
    return reel


def _record(reel: Reel) -> Reel:
    from orchestrator.worker import revoice_job

    reel.status, reel.stage_detail = ReelStatus.ingesting, "Recording the new voices"
    reel = store_mod.reel_store.save(reel)
    revoice_job.delay(reel.id)
    return reel


class AskBody(BaseModel):
    note: str = Field(min_length=2, max_length=2000)


@router.post("/reels/{reel_id}/edit/ask")
async def ask_editor(reel_id: str, body: AskBody, actor: str = Depends(require_actor)) -> dict:
    """The Editor agent applies a plain-words change."""
    from orchestrator.studio import edit as edit_mod
    from orchestrator.studio.editor_pipeline import can_rewrite, in_place

    reel = _editable(reel_id)
    agent = studio_crew.get("editor")
    before = [w.text for w in reel.edit.words]
    try:
        changed, summary = await edit_mod.apply_note(reel.edit, body.note, reel.assets, agent["instructions"],
                                                     agent["model"], rewrite=can_rewrite(reel), characters=in_place(reel))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except Exception as exc:  # noqa: BLE001 - model errors are shown to the creator
        raise HTTPException(502, f"The Editor agent failed: {str(exc)[:300]}") from None
    reel = _touch(reel)
    audit_log.record(actor=actor, action="studio.edit.ask", resource_type="reel", resource_id=reel.id)
    if [w.text for w in reel.edit.words] != before:  # new words need a new recording
        reel.recorded = ["changed"]
        reel = _record(reel)
    elif in_place(reel):
        reel = _spoken(reel)
    return {"reel": reel.model_dump(), "summary": summary, "changed": changed}


@router.post("/reels/{reel_id}/edit/redirect", response_model=Reel)
async def redirect_edit(reel_id: str, style_too: bool = False) -> Reel:
    """Ask the Director for a fresh storyboard (layouts, cards, camera) over the same cut."""
    from orchestrator.studio import edit as edit_mod
    from orchestrator.studio.editor_pipeline import adopt_cutout, apply_recipe_defaults, generated, settle, source_asset, spoken_by, study_speaker

    reel = _editable(reel_id)
    settle(reel)
    director = studio_crew.get("director")
    broll = [a for a in reel.assets if a.role == "broll"]
    recipe = get_recipe(reel.style)
    if filming.filmed(reel):
        reel.edit.lines = await filming.direct(reel, broll, recipe, director["instructions"], director["model"])
    elif recipe is not None and recipe.world and any(ln.layout != "explainer" or ln.card is None for ln in reel.edit.lines):
        filming.rejoin(reel)
    elif recipe is None or not recipe.world:  # an animated world acts out the lines as they are
        reel.edit.lines = await edit_mod.direct(reel.edit.words, reel.mode, broll, recipe,
                                                director["instructions"], director["model"])
    source = source_asset(reel)
    if recipe is not None and recipe.look and reel.mode == "talking_head" and source is not None and not source.face:
        from orchestrator.worker import preview_looks_job

        await run_in_threadpool(study_speaker, store_mod.project_dir(reel.id), source, False)  # a video from before looks existed
        preview_looks_job.delay(reel.id)  # the cut-out follows; it takes too long to wait for here
    adopt_cutout(store_mod.project_dir(reel.id), source)
    from orchestrator.studio.editor_pipeline import in_place, recast

    if in_place(reel):
        recast(reel)
        if filming.filmed(reel) and not reel.recorded and generated(reel):  # from before that was noted: its voice stays
            reel.recorded = spoken_by(reel)
    if style_too:  # the caption, grade and sound settings follow the style as well
        apply_recipe_defaults(reel.edit, recipe, generated_voice=generated(reel))
    reel = _touch(reel)
    return _spoken(reel) if reel.recorded or filming.filmed(reel) else reel  # another cast has other voices


@router.post("/reels/{reel_id}/assets", response_model=Reel)
async def add_assets(reel_id: str, role: str = Form("broll"), files: list[UploadFile] = File(...)) -> Reel:
    from orchestrator.studio import media
    from orchestrator.studio.editor_pipeline import add_asset

    if role not in ("broll", "music"):
        raise HTTPException(422, "role must be broll or music")
    reel = _editable(reel_id)
    tmp = store_mod.project_dir(reel.id) / "uploads"
    for item in files[:20]:
        raw = await run_in_threadpool(_save_upload, item, tmp)
        try:
            asset = await run_in_threadpool(add_asset, reel, raw, raw.name, role)
        except media.MediaError as exc:
            raise HTTPException(422, f"{raw.name}: {exc}") from None
        finally:
            raw.unlink(missing_ok=True)
        reel.assets.append(asset)
        if role == "music" and not reel.edit.music:
            reel.edit.music = asset.id
    return _touch(reel)


@router.delete("/reels/{reel_id}/assets/{asset_id}", response_model=Reel)
async def delete_asset(reel_id: str, asset_id: str) -> Reel:
    reel = _editable(reel_id)
    asset = next((a for a in reel.assets if a.id == asset_id), None)
    if asset is None or asset.role == "source":
        raise HTTPException(404, "No such B-roll or music file")
    reel.assets = [a for a in reel.assets if a.id != asset_id]
    for line in reel.edit.lines:
        if line.broll == asset_id:
            line.broll = ""
            if line.layout == "broll":
                line.layout = "face" if filming.on_camera(reel) else "explainer"
    if reel.edit.music == asset_id:
        reel.edit.music = ""
    (store_mod.project_dir(reel.id) / asset.path).unlink(missing_ok=True)
    return _touch(reel)


class RenderBody(BaseModel):
    quality: str = "prototype"  # prototype | final


@router.post("/reels/{reel_id}/render", response_model=Reel)
async def render_project(reel_id: str, body: RenderBody, actor: str = Depends(require_actor)) -> Reel:
    from orchestrator.worker import render_edit_job

    reel = _editable(reel_id)
    quality = "final" if body.quality == "final" else "prototype"
    reel.status, reel.stage_detail = ReelStatus.rendering, f"Queued: {quality}"
    reel = store_mod.reel_store.save(reel)
    render_edit_job.delay(reel.id, quality)
    audit_log.record(actor=actor, action=f"studio.render.{quality}", resource_type="reel", resource_id=reel.id)
    return reel


@router.get("/reels/{reel_id}/media")
async def reel_media(reel_id: str) -> dict:
    """Base URL for the live preview and the project's files (signed per video, for iframes and <video>)."""
    reel = _get(reel_id)
    return {"base": f"/studio-media/{reel.id}/{reel.media_token}/"}


@router.get("/reels/{reel_id}/timeline")
async def reel_timeline(reel_id: str) -> dict:
    """The edited video's timeline for the editor UI: lines, kept words and markers, in output seconds."""
    from orchestrator.studio import edit as edit_mod
    from orchestrator.studio.editor_pipeline import source_duration

    reel = _get(reel_id)
    if reel.edit is None:
        return {"total": 0, "lines": [], "words": {}, "zooms": [], "cuts": 0}
    tl = edit_mod.build_timeline(reel.edit, source_duration(reel))
    lines = [{"id": ln.id, "n": n, "start": sp[0], "end": sp[1], "layout": ln.layout}
             for n, (ln, sp) in enumerate(zip(reel.edit.lines, tl.line_spans)) if sp]
    zooms = [tl.word_times[ln.zoom_word][0] for ln in reel.edit.lines
             if ln.camera == "punch" and ln.zoom_word in tl.word_times]
    removed = round(source_duration(reel) - tl.total, 2) if reel.mode in ("talking_head", "voiceover") else 0
    return {"total": tl.total, "lines": lines, "words": {str(k): v for k, v in tl.word_times.items()},
            "zooms": zooms, "removed_sec": max(removed, 0), "segments": len(tl.segments)}


@router.get("/layouts")
async def studio_layouts() -> dict:
    """The editor's menus: frame blocks (layouts), hit blocks, grades, captions and camera moves."""
    from orchestrator.studio.blocks import REGISTRY
    from orchestrator.studio.footage import GRADE_LABELS

    frames = [b for b in REGISTRY.values() if b.kind == "frame"]
    return {
        "layouts": [{**b.public(), "letter": chr(65 + n)} for n, b in enumerate(frames)],
        "hits": [b.public() for b in REGISTRY.values() if b.kind == "hit"],
        "grades": [{"id": k, "name": v} for k, v in GRADE_LABELS.items()],
        "captions": [{"id": "style", "name": "Made for this style"}, {"id": "bold", "name": "Bold"}, {"id": "boxed", "name": "Boxed (style colours)"},
                     {"id": "karaoke", "name": "Word by word"}, {"id": "minimal", "name": "Minimal"},
                     {"id": "none", "name": "Off"}],
        "cameras": [{"id": "hold", "name": "Hold"}, {"id": "push", "name": "Slow push-in"},
                    {"id": "pull", "name": "Pull out"}, {"id": "punch", "name": "Punch-in on a word"}],
    }


# ---------------------------------------------------------------- Style Lab (learn a style from a reel)

class LabRecipeBody(BaseModel):
    recipe: str = Field(min_length=10, max_length=20000)


class LabTryBody(BaseModel):
    footage: str = "sample"  # "sample" or the id of one of your edited videos
    auto_revise: bool = True


class LabSaveBody(BaseModel):
    name: str = Field(default="", max_length=60)


def _lab(lab_id: str):
    from orchestrator.studio.lab import lab_store

    lab = lab_store.get(lab_id)
    if lab is None:
        raise HTTPException(404, "Style not found")
    return lab


@router.get("/lab")
async def lab_list() -> list[dict]:
    from orchestrator.studio.lab import lab_store, public

    return [public(x) for x in lab_store.list_recent()]


@router.get("/lab/footage")
async def lab_footage() -> list[dict]:
    from orchestrator.studio.lab import footage_choices

    return await run_in_threadpool(footage_choices)


@router.post("/lab")
async def lab_create(file: UploadFile = File(...), rights: bool = Form(False), name: str = Form(""),
                     actor: str = Depends(require_actor)) -> dict:
    """Upload a reference reel. It is scanned, then deleted; only measurements and a contact sheet stay."""
    from orchestrator.studio import media
    from orchestrator.studio.lab import LabStyle, lab_dir, lab_store, public

    if not rights:
        raise HTTPException(422, "Confirm you made this reel or have the right to use it.")
    if media.kind_for(file.filename or "") != "video":
        raise HTTPException(422, "Upload a video reel.")
    lab = LabStyle(rights=True, name=name.strip()[:60] or "My style", stage_detail="Uploading")
    folder = lab_dir(lab.id)
    try:
        raw = await run_in_threadpool(_save_upload, file, folder / "reference")
    except media.MediaError as exc:
        raise HTTPException(422, str(exc)) from None
    lab = lab_store.save(lab)
    audit_log.record(actor=actor, action="studio.lab.create", resource_type="lab", resource_id=lab.id)
    from orchestrator.worker import lab_learn_job

    lab_learn_job.delay(lab.id, str(raw))
    return public(lab)


@router.get("/lab/{lab_id}")
async def lab_get(lab_id: str) -> dict:
    from orchestrator.studio.lab import public

    return public(_lab(lab_id))


@router.put("/lab/{lab_id}/recipe")
async def lab_recipe(lab_id: str, body: LabRecipeBody) -> dict:
    from orchestrator.studio.lab import public, set_recipe
    from orchestrator.studio.recipes import RecipeError

    lab = _lab(lab_id)
    if lab.status in ("scanning", "reading", "trying"):
        raise HTTPException(409, "Wait until the Lab finishes this step")
    try:
        lab = set_recipe(lab, body.recipe)
    except (RecipeError, ValueError) as exc:
        raise HTTPException(422, str(exc)[:1500]) from None
    return public(lab)


@router.post("/lab/{lab_id}/try")
async def lab_try(lab_id: str, body: LabTryBody, actor: str = Depends(require_actor)) -> dict:
    from orchestrator.studio import render
    from orchestrator.studio.lab import lab_store, public

    lab = _lab(lab_id)
    if lab.status in ("scanning", "reading", "trying") or not lab.recipe:
        raise HTTPException(409, "The draft isn't ready to try yet")
    doc = render.doctor()
    if not doc["render_ready"]:
        raise HTTPException(409, "This machine can't render yet; see Settings > Studio checks")
    lab.status, lab.stage_detail, lab.error = "trying", "Queued", ""
    lab = lab_store.save(lab)
    audit_log.record(actor=actor, action="studio.lab.try", resource_type="lab", resource_id=lab.id,
                     detail={"footage": body.footage})
    from orchestrator.worker import lab_try_job

    lab_try_job.delay(lab.id, body.footage, body.auto_revise)
    return public(lab)


@router.post("/lab/{lab_id}/save")
async def lab_save(lab_id: str, body: LabSaveBody, actor: str = Depends(require_actor)) -> dict:
    from orchestrator.studio.lab import public, save_style
    from orchestrator.studio.recipes import RecipeError

    lab = _lab(lab_id)
    if lab.status in ("scanning", "reading", "trying"):
        raise HTTPException(409, "Wait until the Lab finishes this step")
    try:
        lab = save_style(lab, body.name)
    except (RecipeError, ValueError) as exc:
        raise HTTPException(422, str(exc)[:1500]) from None
    audit_log.record(actor=actor, action="studio.lab.save", resource_type="lab", resource_id=lab.id)
    return public(lab)


@router.delete("/lab/{lab_id}")
async def lab_delete(lab_id: str, actor: str = Depends(require_actor)) -> dict:
    from orchestrator.studio.lab import lab_store

    lab = _lab(lab_id)
    if lab.status in ("scanning", "reading", "trying"):
        raise HTTPException(409, "Wait until the Lab finishes this step")
    lab_store.delete(lab.id)
    audit_log.record(actor=actor, action="studio.lab.delete", resource_type="lab", resource_id=lab.id)
    return {"deleted": lab.id}


# Signed, unauthenticated: iframes and <video> elements cannot send the API key header. Each video has its
# own random token, so a URL only opens that one project's files.
media_router = APIRouter(prefix="/studio-media")


@media_router.get("/examples/{name}")
async def example_media(name: str):
    """A catalogue style's example video or poster: our own footage, so no signature is needed."""
    from orchestrator.studio.examples import EXAMPLES_DIR
    from orchestrator.studio.recipes import load_all

    style_id, _, ext = name.rpartition(".")
    target = EXAMPLES_DIR / f"{style_id}.{ext}"
    if style_id not in load_all() or ext not in ("mp4", "jpg") or not target.is_file():
        raise HTTPException(404, "Not found")
    return FileResponse(target, headers={"Cache-Control": "public, max-age=86400"})


@media_router.get("/music/{track_id}.wav")
async def music_file(track_id: str):
    """One of Elio's own tracks, to listen to before choosing it."""
    from orchestrator.studio import music

    try:
        return FileResponse(await run_in_threadpool(music.file_for, track_id), media_type="audio/wav", headers={"Cache-Control": "public, max-age=86400"})
    except KeyError:
        raise HTTPException(404, "Not found") from None


@media_router.get("/lab/{lab_id}/{token}/{path:path}")
async def lab_media(lab_id: str, token: str, path: str):
    """The contact sheet and its frames (signed like the reel media URLs)."""
    from orchestrator.studio.lab import lab_dir, lab_store

    lab = lab_store.get(lab_id)
    if lab is None or not token or token != lab.media_token:
        raise HTTPException(404, "Not found")
    root = lab_dir(lab.id, create=False)
    target = (root / path).resolve()
    if root not in target.parents or not target.is_file() or target.suffix.lower() not in (".jpg", ".png"):
        raise HTTPException(404, "Not found")
    return FileResponse(target, headers={"Cache-Control": "private, max-age=3600"})


def _make_cover(reel: Reel, root: Path) -> None:
    """The library picture for a video: a frame of the latest render, or of the footage before the first render."""
    from orchestrator.studio import media
    from orchestrator.studio.editor_pipeline import source_asset

    cover, src, at = root / "cover.jpg", Path(reel.video_path), max(reel.duration_sec, 3) / 3
    if not reel.video_path or not src.is_file():
        asset = reel.take if filming.filmed(reel) else source_asset(reel)
        if asset is None or asset.kind != "video":
            return
        src, at = root / asset.path, min(1.0, asset.duration / 2)
    if not src.is_file() or (cover.exists() and cover.stat().st_mtime >= src.stat().st_mtime):
        return
    try:
        media.extract_frame(src, at, cover, 360)
    except media.MediaError:
        pass


@media_router.get("/{reel_id}/{token}/{path:path}")
async def studio_media(reel_id: str, token: str, path: str, save: str = ""):
    from orchestrator.studio import footage
    from orchestrator.studio.editor_pipeline import source_duration
    from orchestrator.studio.media import ensure_sfx

    reel = store_mod.reel_store.get(reel_id)
    if reel is None or not token or token != reel.media_token:
        raise HTTPException(404, "Not found")
    root = store_mod.project_dir(reel.id)
    if path == "preview.html":
        if reel.edit is None or not reel.edit.words:
            raise HTTPException(409, "Nothing to preview yet")
        ensure_sfx(root / "sfx")
        try:
            page, _ = footage.build_footage_html(reel, source_duration=source_duration(reel), preview=True)
        except ValueError as exc:
            return HTMLResponse(f"<body style='background:#111;color:#ccc;font:16px sans-serif;padding:40px'>{exc}</body>")
        return HTMLResponse(page, headers={"Cache-Control": "no-store"})
    if path == "thumb.jpg" and not (root / path).exists():
        from orchestrator.studio import media
        from orchestrator.studio.editor_pipeline import source_asset

        src = source_asset(reel)
        if src and src.kind == "video" and (root / src.path).exists():
            try:
                await run_in_threadpool(media.extract_frame, root / src.path, min(1.0, src.duration / 2),
                                        root / "thumb.jpg", 360)
            except media.MediaError:
                pass
    if path.startswith("looks/") and not (root / path).is_file():
        raise HTTPException(404, "Still being drawn", headers={"Cache-Control": "no-store"})
    if path == "cover.jpg":
        await run_in_threadpool(_make_cover, reel, root)
    target = (root / path).resolve()
    if root not in target.parents or not target.is_file():
        raise HTTPException(404, "Not found")
    if target.suffix.lower() in (".html", ".json", ".md"):
        raise HTTPException(404, "Not found")
    # the preview runs in a sandboxed frame with no origin of its own, and 3D scenes read pictures as textures;
    # the address already carries this video's secret token
    if save:  # the Download button: the browser keeps it under this name
        name = re.sub(r"[^\w\u0900-\u097F \-]", "", save).strip()[:80] or reel.id
        return FileResponse(target, filename=f"{name}{target.suffix}", content_disposition_type="attachment")
    return FileResponse(target, headers={"Access-Control-Allow-Origin": "*"})

