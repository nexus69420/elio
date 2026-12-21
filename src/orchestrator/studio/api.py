from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from orchestrator.audit import audit_log
from orchestrator.auth import require_actor
from orchestrator.studio import composition, publishing, render, social
from orchestrator.studio.crew import CrewUpdate, studio_crew
from orchestrator.studio import store as store_mod
from orchestrator.studio.schemas import ACTIVE_STATUSES, PublishRequest, Reel, ReelCreate, ReelRevise, ReelStatus
from orchestrator.studio.styles import STYLES, list_styles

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
    return render.doctor()


@router.get("/styles")
async def studio_styles() -> list[dict]:
    return list_styles()


@router.get("/styles/{style_id}/preview", response_class=HTMLResponse)
async def style_preview(style_id: str) -> HTMLResponse:
    """A looping live preview of a style with sample text (for the Home carousel)."""
    if style_id not in STYLES:
        raise HTTPException(404, "Unknown style")
    return HTMLResponse(composition.preview_html(style_id))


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
    if body.style not in STYLES:
        raise HTTPException(422, f"Unknown style. Choose one of: {', '.join(STYLES)}")
    reel = store_mod.reel_store.save(Reel(prompt=body.prompt.strip(), style=body.style))
    audit_log.record(actor=actor, action="studio.reel.create", resource_type="reel", resource_id=reel.id)
    _enqueue(reel)
    return reel


@router.get("/reels", response_model=list[Reel])
async def list_reels(limit: int = 50) -> list[Reel]:
    return store_mod.reel_store.list_recent(limit=max(1, min(limit, 200)))


@router.get("/reels/{reel_id}", response_model=Reel)
async def get_reel(reel_id: str) -> Reel:
    return _get(reel_id)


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
    reel.status, reel.error, reel.stage_detail = ReelStatus.queued, "", "Queued again"
    reel = store_mod.reel_store.save(reel)
    audit_log.record(actor=actor, action="studio.reel.retry", resource_type="reel", resource_id=reel.id)
    _enqueue(reel)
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
