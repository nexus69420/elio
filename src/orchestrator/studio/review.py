"""Reviewer agent: checks a finished reel before the creator sees it.

Always runs plain rule checks (hook length, duration, CTA, HyperFrames check report). When a real model
is configured it also asks the model for an editor's critique using the Reviewer's instructions.
"""
from __future__ import annotations

import glob
import json
from pathlib import Path
from typing import Any

from orchestrator.llm import client as llm_mod
from orchestrator.studio.schemas import Reel


def _check_report(project: Path) -> dict[str, Any]:
    reports = sorted(glob.glob(str(project / ".hyperframes" / "artifacts" / "checks" / "*.json")))
    if not reports:
        return {}
    try:
        data = json.loads(Path(reports[-1]).read_text())
    except (OSError, ValueError):
        return {}
    out = {"ok": bool(data.get("ok"))}
    for section in ("runtime", "layout", "contrast", "craft", "audio"):
        part = data.get(section) or {}
        out[section] = {"errors": part.get("errorCount", 0), "warnings": part.get("warningCount", 0)}
    return out


def rule_notes(reel: Reel) -> list[str]:
    notes: list[str] = []
    board = reel.storyboard
    if board is None:
        return ["No storyboard."]
    hook = board.scenes[0]
    if len(hook.headline.split()) > 7:
        notes.append(f"Hook headline is {len(hook.headline.split())} words; 7 or fewer reads faster.")
    if hook.kind != "hook":
        notes.append("Scene 1 is not marked as a hook.")
    if board.scenes[-1].kind != "cta" or not board.cta_keyword:
        notes.append("No comment-keyword call to action at the end.")
    if reel.duration_sec and reel.duration_sec < 8:
        notes.append(f"Only {reel.duration_sec:.0f}s long; Shorts and Reels under 8s rarely hold attention.")
    if reel.duration_sec > 90:
        notes.append(f"{reel.duration_sec:.0f}s is over Instagram's 90s Reels limit for API posts.")
    if len(board.scenes) < 3:
        notes.append("Fewer than 3 scenes; add a visual change every few seconds.")
    if not board.hashtags:
        notes.append("No hashtags for the post caption.")
    return notes


async def review_reel(reel: Reel, project: Path, instructions: str, model: str = "") -> dict[str, Any]:
    checks = _check_report(project)
    notes = rule_notes(reel)
    for section, counts in checks.items():
        if isinstance(counts, dict) and counts.get("errors"):
            notes.append(f"HyperFrames {section} check found {counts['errors']} error(s).")
    result: dict[str, Any] = {"score": None, "notes": notes, "checks": checks, "critique": False}
    client = llm_mod.llm_client
    if client.stub or reel.storyboard is None:
        return result
    try:
        parsed, _ = await client.chat_json(
            system=instructions,
            user="Storyboard to review:\n" + reel.storyboard.model_dump_json(),
            model=model or None,
            temperature=0.2,
            role="specialist",
            required_keys=("notes",),
        )
        critique = [str(n)[:300] for n in (parsed.get("notes") or [])][:6]
        result["notes"] = notes + critique
        score = parsed.get("score")
        result["score"] = int(score) if isinstance(score, (int, float)) else None
        result["critique"] = True
    except Exception as exc:  # noqa: BLE001 - a failed critique must not fail the reel
        result["notes"] = notes + [f"Editor critique unavailable: {str(exc)[:160]}"]
    return result
