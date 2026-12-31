from __future__ import annotations

import asyncio
import sys

from celery import Celery

from orchestrator.config import settings
from orchestrator.tracing.otel import setup_tracing

setup_tracing()

celery_app = Celery(
    "orchestrator",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)
celery_app.conf.update(
    task_track_started=True,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    worker_prefetch_multiplier=1,
    task_acks_late=True,
)
if sys.platform in {"darwin", "win32"}:
    # Python uses the "spawn" start method here, which breaks Celery's prefork
    # pool ("not enough values to unpack"). Threads work; --pool still overrides.
    celery_app.conf.worker_pool = "threads"


@celery_app.task(name="orchestrator.run_task", bind=True)
def run_task_job(self, task_id: str, prompt: str, force_hitl: bool = True, preset_id: str = "") -> dict:
    from orchestrator.graph.workflow import run_task

    return asyncio.run(run_task(task_id, prompt, force_hitl=force_hitl, preset_id=preset_id or None))


@celery_app.task(name="studio.produce_reel", bind=True)
def produce_reel_job(self, reel_id: str) -> dict:
    from orchestrator.studio.pipeline import produce_reel

    reel = asyncio.run(produce_reel(reel_id))
    return {"id": reel.id, "status": reel.status.value}


@celery_app.task(name="studio.ingest_edit", bind=True)
def ingest_edit_job(self, reel_id: str) -> dict:
    from orchestrator.studio.editor_pipeline import ingest

    reel = asyncio.run(ingest(reel_id))
    if reel.mode == "talking_head" and reel.edit is not None and reel.edit.words:
        preview_looks_job.delay(reel_id)
    return {"id": reel.id, "status": reel.status.value}


@celery_app.task(name="studio.revoice", bind=True)
def revoice_job(self, reel_id: str) -> dict:
    from orchestrator.studio.editor_pipeline import revoice

    reel = asyncio.run(revoice(reel_id))
    return {"id": reel.id, "status": reel.status.value}


@celery_app.task(name="studio.film", bind=True)
def film_job(self, reel_id: str) -> dict:
    from orchestrator.studio.editor_pipeline import film

    reel = asyncio.run(film(reel_id))
    return {"id": reel.id, "status": reel.status.value}


@celery_app.task(name="studio.preview_looks", bind=True)
def preview_looks_job(self, reel_id: str) -> int:
    from orchestrator.studio import store
    from orchestrator.studio.editor_pipeline import cut_out_later, source_duration
    from orchestrator.studio.looks import preview

    cut_out_later(reel_id)  # some of the looks drawn below need it

    reel = store.reel_store.get(reel_id)
    if reel is None or reel.edit is None or not reel.edit.words:
        return 0
    return preview.draw(store.project_dir(reel.id), reel, source_duration=source_duration(reel))


@celery_app.task(name="studio.render_edit", bind=True)
def render_edit_job(self, reel_id: str, quality: str = "prototype") -> dict:
    from orchestrator.studio.editor_pipeline import render_edit

    reel = asyncio.run(render_edit(reel_id, quality))
    return {"id": reel.id, "status": reel.status.value}


@celery_app.task(name="studio.lab_learn", bind=True)
def lab_learn_job(self, lab_id: str, video: str) -> dict:
    from pathlib import Path

    from orchestrator.studio.lab import learn

    lab = asyncio.run(learn(lab_id, Path(video)))
    return {"id": lab.id, "status": lab.status}


@celery_app.task(name="studio.lab_try", bind=True)
def lab_try_job(self, lab_id: str, footage: str = "sample", auto_revise: bool = True) -> dict:
    from orchestrator.studio.lab import try_style

    lab = asyncio.run(try_style(lab_id, footage, auto_revise=auto_revise))
    return {"id": lab.id, "status": lab.status}


@celery_app.task(name="studio.publish_post")
def publish_post_job(reel_id: str, post_id: str) -> str:
    from orchestrator.studio.publishing import publish_post

    post = asyncio.run(publish_post(reel_id, post_id))
    return post.status if post else "missing"
