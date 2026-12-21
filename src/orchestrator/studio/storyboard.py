"""Scriptwriter + director: turn a brief into a short-form storyboard with any configured model."""
from __future__ import annotations

import json
import re
from typing import Optional

from orchestrator.llm import client as llm_mod
from orchestrator.studio.schemas import Scene, Storyboard
from orchestrator.studio.styles import get_style

SYSTEM = """You are the scriptwriter and director for vertical short-form video (Instagram Reels, YouTube Shorts).
Write a storyboard for a 20-45 second video in the requested visual style.

Rules:
- Scene 1 is a hook: one surprising, concrete line a viewer understands in under 2 seconds.
- 4 to 8 scenes in total. Each scene's voiceover is one or two short spoken sentences (6-22 words).
- Headlines are on-screen text: at most 7 words, punchy, no trailing period. Put the single most important
  word or two in "highlight"; it must appear verbatim in the headline.
- Use kind "list" with 2-4 short "items" for steps, "stat" with a short "stat" value (e.g. "48M", "0", "5 min")
  for numbers, "point" for everything else. The last scene is kind "cta" asking viewers to comment
  a single keyword; also return that keyword as "cta_keyword" (one uppercase word).
- Never invent statistics about real people, companies or products; use numbers only if the brief gives them.
- Write the caption (1-2 sentences, no hashtags) and 3-6 relevant hashtags without the # sign.

Return only JSON:
{"title": str, "cta_keyword": str, "caption": str, "hashtags": [str],
 "scenes": [{"kind": "hook|point|list|stat|cta", "kicker": str, "headline": str, "highlight": str,
             "body": str, "items": [str], "stat": str, "voiceover": str}]}"""


def _user_prompt(brief: str, style: str, previous: Optional[Storyboard], note: str) -> str:
    style_info = get_style(style)
    parts = [f"Brief: {brief.strip()}", f"Visual style: {style_info['name']} — {style_info['description']}"]
    if previous is not None:
        parts.append("Previous storyboard (revise it, keep what the note does not change):\n"
                     + previous.model_dump_json())
    if note:
        parts.append(f"Revision note from the creator: {note.strip()}")
    return "\n\n".join(parts)


def _stub_storyboard(brief: str) -> Storyboard:
    topic = re.sub(r"\s+", " ", brief).strip().rstrip(".")[:60] or "your idea"
    words = topic.split()
    focus = words[-1] if words else "idea"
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
    parsed, _ = await client.chat_json(
        system=SYSTEM,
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
