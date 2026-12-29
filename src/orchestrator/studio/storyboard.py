"""Scriptwriter + director: turn a brief into a short-form storyboard with any configured model."""
from __future__ import annotations

import json
import re
from typing import Optional

from orchestrator.llm import client as llm_mod
from orchestrator.studio.schemas import Scene, Storyboard
from orchestrator.studio.recipes import get_recipe
from orchestrator.studio.styles import get_style

JSON_SPEC = """Return only JSON:
{"title": str, "cta_keyword": str, "caption": str, "hashtags": [str],
 "scenes": [{"kind": "hook|point|list|stat|cta", "kicker": str, "headline": str, "highlight": str,
             "body": str, "items": [str], "stat": str, "voiceover": str}]}"""


def system_prompt() -> str:
    """Scriptwriter + Director instructions (editable on the Agents page) plus the fixed JSON contract."""
    from orchestrator.studio.crew import studio_crew

    script = studio_crew.get("scriptwriter")["instructions"]
    scenes = studio_crew.get("director")["instructions"]
    return ("You are the scriptwriter and director for vertical short-form video in the requested visual style.\n\n"
            f"Script rules:\n{script}\n\nScene rules:\n{scenes}\n\n{JSON_SPEC}")


def _user_prompt(brief: str, style: str, previous: Optional[Storyboard], note: str) -> str:
    style_info = get_style(style)
    parts = [f"Brief: {brief.strip()}", f"Visual style: {style_info['name']} — {style_info['description']}"]
    if style_info.get("language_hint"):
        parts.append(f"Language and tone: {style_info['language_hint']}")
    recipe = get_recipe(style)
    if recipe is not None:
        lo, hi = recipe.pace.shot
        parts.append(f"Editing rule: {recipe.rule} Pace: one scene every {lo:g}-{hi:g} seconds of voiceover, "
                     "so size each scene's voiceover to fit."
                     + (" Never: " + "; ".join(recipe.never) + "." if recipe.never else ""))
    if recipe is not None and recipe.world:
        parts.append("Characters act this out word for word, so write each scene's voiceover as spoken lines, one or two short sentences.")
        if recipe.speakers > 1:
            parts.append(f'It is a conversation between up to {recipe.speakers} characters. Give every scene "speaker" (a number from 0) and '
                         '"name" (that character\'s first name, always the same for the same number), and let them answer each other.')
    if previous is not None:
        parts.append("Previous storyboard (revise it, keep what the note does not change):\n"
                     + previous.model_dump_json())
    if note:
        parts.append(f"Revision note from the creator: {note.strip()}")
    return "\n\n".join(parts)


def _stub_storyboard(brief: str) -> Storyboard:
    topic = re.sub(r"\s+", " ", brief).strip().rstrip(".")[:60] or "your idea"
    words = [w.strip(",.!?:;") for w in topic.split()]
    focus = max(words, key=len) if words else "idea"  # placeholder script only (no model configured)
    return Storyboard(
        title=topic[:80],
        cta_keyword="SETUP",
        caption=f"A 30-second look at {topic}.",
        hashtags=["shorts", "reels", "claude"],
        scenes=[
            Scene(kind="hook", kicker="WAIT", headline=f"Nobody explains {focus} like this",
                  highlight=focus, voiceover=f"Nobody explains {topic} like this."),
            Scene(kind="point", kicker="STEP 1", headline="Start with one clear rule", highlight="one clear rule",
                  voiceover="Start with one clear rule your viewer remembers."),
            Scene(kind="list", kicker="THE FORMULA", headline="Three parts every time", highlight="Three parts",
                  items=["A surprising hook", "A fast narrator", "A new shot every second"],
                  voiceover="Every video uses three parts: a hook, a fast narrator, and a new shot every second."),
            Scene(kind="stat", kicker="VIDEO CREDITS", headline="Credits spent", highlight="spent", stat="0",
                  voiceover="And it spends zero video credits, because every frame is code."),
            Scene(kind="cta", kicker="WANT IT?", headline="Comment SETUP", highlight="SETUP",
                  voiceover="Want the setup? Comment setup and I'll send it to you."),
        ],
    )


def _fix_highlights(board: Storyboard) -> Storyboard:
    for scene in board.scenes:
        if scene.highlight and scene.highlight.lower() not in scene.headline.lower():
            scene.highlight = ""
        if not scene.voiceover.strip():
            scene.voiceover = scene.headline
    board.cta_keyword = re.sub(r"[^A-Za-z0-9]", "", board.cta_keyword or "").upper()[:20]
    board.hashtags = [h.lstrip("#").strip() for h in board.hashtags if h.strip()][:8]
    return board


async def write_storyboard(brief: str, style: str = "kinetic", *, previous: Optional[Storyboard] = None,
                           note: str = "") -> Storyboard:
    client = llm_mod.llm_client
    if client.stub:
        board = previous.model_copy(deep=True) if previous is not None else _stub_storyboard(brief)
        if note and previous is not None:
            board.scenes[0].voiceover = f"{board.scenes[0].voiceover} ({note.strip()[:60]})"
        return _fix_highlights(board)
    from orchestrator.studio.crew import studio_crew

    parsed, _ = await client.chat_json(
        system=system_prompt(),
        model=studio_crew.get("scriptwriter")["model"] or None,
        user=_user_prompt(brief, style, previous, note),
        temperature=0.6,
        role="supervisor",
        required_keys=("title", "scenes"),
    )
    try:
        board = Storyboard.model_validate(parsed)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"The model's storyboard was not usable: {str(exc)[:300]}") from exc
    return _fix_highlights(board)


def storyboard_json(board: Storyboard) -> str:
    return json.dumps(board.model_dump(), indent=2, ensure_ascii=False)
