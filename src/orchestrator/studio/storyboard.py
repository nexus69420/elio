"""Scriptwriter + director: turn a brief into a short-form storyboard with any configured model."""
from __future__ import annotations

import json
import logging
import re
from typing import Optional

from orchestrator.llm import client as llm_mod
from orchestrator.studio.schemas import Scene, Storyboard
from orchestrator.studio.recipes import get_recipe
from orchestrator.studio.styles import get_style

log = logging.getLogger(__name__)

JSON_SPEC = """Return only JSON:
{"title": str, "cta_keyword": str, "caption": str, "hashtags": [str],
 "scenes": [{"kind": "hook|point|list|stat|cta", "kicker": str, "headline": str, "highlight": str,
             "body": str, "items": [str], "stat": str, "voiceover": str}]}"""


WORDS_PER_SECOND = 2.9  # how fast the characters talk; measured, with the breath between short lines

CHARACTER_RULES = """How characters talk (this wins over the general script and scene rules where they differ):
- Write what this character would really say out loud, with an attitude: a complaint, a confession, a theory, a grudge.
- Open on a bold, odd or dramatic claim. Never open by naming the topic, and never explain that something is funny or true.
- Be specific to this topic: real objects, places and small moments the viewer has lived through, not general statements.
- Every line builds on the one before it: set something up, make it worse, then pay it off.
- End on a twist or a callback that changes how the first line sounds. The last scene is that line, with kind "point".
- Ask viewers to comment or follow only if the brief asks for it; otherwise leave "cta_keyword" empty.
- If the brief wants a fact, use one well-known fact you are certain of and say it plainly. Never make up a study or a number.
- Headlines are the few words worth reading on the screen behind them, not a label for the scene."""


def asked_seconds(brief: str) -> Optional[float]:
    """The length the creator asked for ("about 25 seconds", "1 minute", "20-30s"), in seconds."""
    m = re.search(r"(?<!the )(?<![\d.])(?:(\d+)\s*(?:-|–|to)\s*)?(\d+(?:\.\d+)?)[\s-]*(seconds?|secs?|s|minutes?|mins?)\b", brief, re.I)
    if not m:
        return None
    value = (float(m[1]) + float(m[2])) / 2 if m[1] else float(m[2])
    value *= 60 if m[3].lower().startswith("m") else 1
    return value if 5 <= value <= 180 else None


def target_words(brief: str, style: str) -> Optional[int]:
    """How many spoken words fill the video. Characters get 30 seconds when the brief does not say."""
    recipe = get_recipe(style)
    seconds = asked_seconds(brief) or (30 if recipe is not None and recipe.world else None)
    return round(seconds * WORDS_PER_SECOND) if seconds else None


def spoken_words(board: Storyboard) -> int:
    return sum(len(s.voiceover.split()) for s in board.scenes)


def system_prompt() -> str:
    """Scriptwriter + Director instructions (editable on the Agents page) plus the fixed JSON contract."""
    from orchestrator.studio.crew import studio_crew

    script = studio_crew.get("scriptwriter")["instructions"]
    scenes = studio_crew.get("director")["instructions"]
    return ("You are the scriptwriter and director for vertical short-form video in the requested visual style.\n\n"
            f"Script rules:\n{script}\n\nScene rules:\n{scenes}\n\n{JSON_SPEC}")


def _user_prompt(brief: str, style: str, previous: Optional[Storyboard], note: str, names: Optional[list[str]] = None) -> str:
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
        if names and len(names) == 1:
            parts.append(f'One character, {names[0]}, says all of it to camera. Give every scene "speaker": 0 and "name": "{names[0]}".')
        elif names:
            parts.append("It is a conversation between " + ", ".join(names) + '. Give every scene "speaker" ('
                         + ", ".join(f"{n} for {name}" for n, name in enumerate(names)) + ') and "name", and let them answer each other.')
        elif recipe.speakers > 1:
            parts.append(f'It is a conversation between up to {recipe.speakers} characters. Give every scene "speaker" (a number from 0) and '
                         '"name" (that character\'s first name, always the same for the same number), and let them answer each other.')
        parts.append(CHARACTER_RULES)
    if previous is None and (words := target_words(brief, style)):
        parts.append(f"Length: {words} spoken words in total, give or take 10%, which is about {words / WORDS_PER_SECOND:.0f} seconds. "
                     f"That is about {max(3, round(words / 10))} scenes of 6 to 14 words; use as many scenes as that needs. Count before you answer.")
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
                           note: str = "", names: Optional[list[str]] = None, seconds: Optional[int] = None) -> Storyboard:
    client = llm_mod.llm_client
    if client.stub:
        board = previous.model_copy(deep=True) if previous is not None else _stub_storyboard(brief)
        if note and previous is not None:
            board.scenes[0].voiceover = f"{board.scenes[0].voiceover} ({note.strip()[:60]})"
        return _fix_highlights(board)
    from orchestrator.studio.crew import studio_crew

    async def ask(before: Optional[Storyboard], change: str) -> Storyboard:
        parsed, _ = await client.chat_json(
            system=system_prompt(),
            model=studio_crew.get("scriptwriter")["model"] or None,
            user=_user_prompt(brief, style, before, change, names),
            temperature=0.7,
            role="supervisor",
            required_keys=("title", "scenes"),
        )
        try:
            parsed["scenes"] = [{k: v for k, v in s.items() if v is not None} for s in parsed["scenes"]]
            return _fix_highlights(Storyboard.model_validate({k: v for k, v in parsed.items() if v is not None}))
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"The model's storyboard was not usable: {str(exc)[:300]}") from exc

    board = await ask(previous, note)
    words = (round(seconds * WORDS_PER_SECOND) if seconds else target_words(brief, style)) if previous is None else None
    if words and not 0.8 * words <= spoken_words(board) <= 1.25 * words:  # models miscount: one more go, keep the closer one
        have = spoken_words(board)
        fix = (f"This script has {have} spoken words and needs about {words}. "
               + ("Add scenes in the middle that escalate it with new, specific moments; keep the opening and the ending."
                  if have < words else "Cut the weakest scenes; keep the opening and the ending."))
        try:
            second = await ask(board, fix)
            if abs(spoken_words(second) - words) < abs(have - words):
                board = second
        except Exception as exc:  # noqa: BLE001 - the first script is still a script
            log.warning("could not fit the script to its length: %s", exc)
    return board


def storyboard_json(board: Storyboard) -> str:
    return json.dumps(board.model_dump(), indent=2, ensure_ascii=False)
