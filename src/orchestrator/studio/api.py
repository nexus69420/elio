from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from orchestrator.audit import audit_log
from orchestrator.auth import require_actor
from orchestrator.studio import render
from orchestrator.studio import store as store_mod
from orchestrator.studio.schemas import ACTIVE_STATUSES, Reel, ReelCreate, ReelRevise, ReelStatus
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
async def studio_styles() -> list[dict[str, str]]:
    return list_styles()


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
