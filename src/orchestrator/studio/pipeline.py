"""Reel production: script -> voice -> scenes (template, optionally improved by the Agent SDK) -> render."""
from __future__ import annotations

from orchestrator.studio import agent_builder, composition, render, review, voice
from orchestrator.studio.crew import studio_crew
from orchestrator.studio import store as store_mod
from orchestrator.studio.schemas import Reel, ReelStatus
from orchestrator.studio.storyboard import write_storyboard


def _set(reel: Reel, status: ReelStatus, detail: str = "", **fields) -> Reel:
    reel.status = status
    reel.stage_detail = detail
    for key, value in fields.items():
        setattr(reel, key, value)
    return store_mod.reel_store.save(reel)


async def produce_reel(reel_id: str) -> Reel:
    store = store_mod.reel_store
    reel = store.get(reel_id)
    if reel is None:
        raise KeyError(reel_id)
    project = store_mod.project_dir(reel.id)
    try:
        previous = None
        if reel.parent_id:
            parent = store.get(reel.parent_id)
            previous = parent.storyboard if parent else None
        reel = _set(reel, ReelStatus.scripting, "Writing the script and storyboard")
        board = await write_storyboard(reel.prompt, reel.style, previous=previous, note=reel.revision_note)
        reel = _set(reel, ReelStatus.voicing, "Recording the voiceover", storyboard=board)

        provider, timings, total, _ = voice.read_aloud(board, project, reel.style, engine=voice.engine())
        reel = _set(reel, ReelStatus.building, "Building scenes", voice=provider, timings=timings,
                    duration_sec=total)

        captioner = studio_crew.get("captioner")
        words = int(captioner["settings"].get("words_per_caption") or 3) if captioner["enabled"] else 0
        composition.write_project(project, board, timings, total, reel.style, has_audio=provider != "none",
                                  hyperframes_cmd=" ".join(render.hyperframes_argv()),
                                  caption_words=max(0, min(words, 6)),
                                  caption_upper=bool(captioner["settings"].get("uppercase", True)))
        doc = render.doctor()
        if not doc["render_ready"]:
            missing = [f"{name}: {c['fix']}" for name, c in doc["checks"].items()
                       if not c["ok"] and not c.get("optional")]
            raise render.RenderError("This machine can't render yet. " + " ".join(missing))

        builder, notes, cost = "template", "", 0.0
        if agent_builder.wants_agent():
            reel = _set(reel, ReelStatus.building, "Claude is designing the scenes")
            result = await agent_builder.build_with_agent(project, reel)
            builder = "agent_sdk" if result["ok"] else "template"
            notes, cost = result["notes"], result["cost_usd"]
        reel = _set(reel, ReelStatus.rendering, "Rendering video", scene_builder=builder,
                    builder_notes=notes, agent_cost_usd=cost)

        output = render.render(project, project / "renders" / f"{reel.id}.mp4")
        notes: dict = {}
        reviewer = studio_crew.get("reviewer")
        if studio_crew.active("reviewer"):
            reel = _set(reel, ReelStatus.rendering, "Reviewer is checking the reel", video_path=str(output))
            if builder == "template":  # the scene builder already ran `check` on its own version
                render.check(project)
            notes = await review.review_reel(reel, project, reviewer["instructions"], reviewer["model"])
            from orchestrator.studio.editor_pipeline import pace_review

            pace, notes["pace"] = pace_review(reel, output, [tm.duration for tm in reel.timings], has_speaker=False)
            notes["notes"] = notes.get("notes", []) + pace
        return _set(reel, ReelStatus.review, "Ready for your review", video_path=str(output), error="",
                    review=notes)
    except Exception as exc:  # noqa: BLE001
        return _set(reel, ReelStatus.failed, "", error=str(exc)[:2000])

