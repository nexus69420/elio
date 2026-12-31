"""The Studio crew: the agents that make a reel, each one switchable and editable from the Agents page.

Defaults live here; edits are an overlay in Redis (same pattern as the other runtime settings), so
"Reset" simply drops the overlay. `status` is "live" when the pipeline really runs the agent and
"planned" when it is on the roadmap but not wired yet; the UI shows the difference.
"""
from __future__ import annotations

import copy
import json
from typing import Any, Optional

import redis
from pydantic import BaseModel

from orchestrator.config import settings

REDIS_KEY = "orchestrator:studio_crew"

SCRIPT_RULES = """Write for vertical short-form video (Instagram Reels, YouTube Shorts), 20-45 seconds.
- Scene 1 is a hook: one surprising, concrete line a viewer understands in under 2 seconds.
- Each scene's voiceover is one or two short spoken sentences (6-22 words). Talk like a person, not an ad.
- The last scene asks viewers to comment a single keyword (the CTA keyword, one uppercase word).
- Never invent statistics about real people, companies or products; use numbers only if the brief gives them.
- Write the post caption (1-2 sentences, no hashtags) and 3-6 relevant hashtags without the # sign."""

DIRECTOR_RULES = """Turn the script into 4 to 8 scenes.
- Headlines are on-screen text: at most 7 words, punchy, no trailing period. Put the single most important
  word or two in "highlight"; it must appear verbatim in the headline.
- Use kind "list" with 2-4 short "items" for steps, "stat" with a short "stat" value (e.g. "48M", "0", "5 min")
  for numbers, "point" for everything else, "hook" for scene 1 and "cta" for the last scene.
- A new visual idea every scene; keep the kicker (small label above the headline) to 1-3 words."""

SCENE_BUILDER_DIRECTION = """- Make each scene visually specific to what it says: inline SVG icons, UI-card mockups, simple charts or
  diagrams, layered backgrounds, camera-like moves (scale/pan of a scene container), and transitions
  between scenes. Something should move at least every second.
- Stay true to the style pack in style.json: its colours, fonts, background decoration and motion feel."""

REVIEWER_RULES = """Review the storyboard like a short-form editor before it is published:
- Does the hook make someone stop scrolling in the first 2 seconds? Is it concrete?
- Is every scene earning its place, with no repeated ideas?
- Is the CTA clear and the keyword easy to type?
- Flag anything that sounds made-up, risky or misleading.
Return JSON: {"score": 1-10, "notes": ["short actionable note", ...]}"""

DEFAULT_CREW: list[dict[str, Any]] = [
    {"id": "researcher", "name": "Researcher", "stage": "Ideas",
     "role": "Finds trending angles in your niche and what worked in your past posts, before scripting.",
     "status": "planned", "enabled": False, "required": False,
     "instructions": "Suggest 5 reel ideas for the creator's niche, each with a hook and why it should work.",
     "model": "", "settings": {}},
    {"id": "transcriber", "name": "Transcriber", "stage": "Ingest",
     "role": "Listens to your uploaded video or voice and writes down every word with its exact timing (on this "
             "computer, nothing is uploaded).",
     "status": "live", "enabled": True, "required": True, "instructions": "", "model": "", "settings": {}},
    {"id": "cutter", "name": "Cutter", "stage": "Ingest",
     "role": "Removes ums, uhs and dead air from your footage so the edit moves; you can restore any word in Trim.",
     "status": "live", "enabled": True, "required": False, "instructions": "", "model": "",
     "settings": {"max_pause": 0.35, "cut_fillers": True}},
    {"id": "scriptwriter", "name": "Scriptwriter", "stage": "Script",
     "role": "Writes the hook, the voiceover for every scene, the post caption and hashtags.",
     "status": "live", "enabled": True, "required": True,
     "instructions": SCRIPT_RULES, "model": "", "settings": {}},
    {"id": "director", "name": "Director", "stage": "Script",
     "role": "Breaks the script into scenes, and for your own footage picks a layout, camera move and card for every line.",
     "status": "live", "enabled": True, "required": True,
     "instructions": DIRECTOR_RULES, "model": "", "settings": {}},
    {"id": "editor", "name": "Editor", "stage": "Edit",
     "role": "Applies the changes you type in plain words (\"line 3 split\", \"warmer look\", \"cut the part where "
             "I say ...\") to the edit. Free-form requests need an AI model in Settings.",
     "status": "live", "enabled": True, "required": True,
     "instructions": "Make the smallest change that does what the creator asked. Never cut words they did not mention.",
     "model": "", "settings": {}},
    {"id": "sound_designer", "name": "Sound designer", "stage": "Sound",
     "role": "Adds whooshes on layout changes, pops on cards and ticks on zooms, and keeps music under your voice.",
     "status": "live", "enabled": True, "required": False, "instructions": "", "model": "",
     "settings": {"music_volume": 0.14}},
    {"id": "narrator", "name": "Narrator", "stage": "Voice",
     "role": "Records the voiceover. Off = silent reel timed by reading speed, captions only.",
     "status": "live", "enabled": True, "required": False,
     "instructions": "", "model": "",
     "settings": {"voice": "", "rate": 190}},
    {"id": "scene_builder", "name": "Scene builder (Claude)", "stage": "Animation",
     "role": "Claude (Agent SDK) rewrites the template scenes into richer motion design, then checks them. "
             "Needs an Anthropic API key; otherwise the style template is used.",
     "status": "live", "enabled": True, "required": False,
     "instructions": SCENE_BUILDER_DIRECTION, "model": "",
     "settings": {"max_budget_usd": 2.0}},
    {"id": "captioner", "name": "Captioner", "stage": "Captions",
     "role": "Burns word-by-word captions into the video, highlighting each word as it is spoken.",
     "status": "live", "enabled": True, "required": False,
     "instructions": "", "model": "",
     "settings": {"words_per_caption": 3, "uppercase": True}},
    {"id": "reviewer", "name": "Reviewer", "stage": "Review",
     "role": "Checks the reel before you see it: hook, length, CTA, layout check results, plus an editor's "
             "critique from your model when one is configured.",
     "status": "live", "enabled": True, "required": False,
     "instructions": REVIEWER_RULES, "model": "", "settings": {}},
    {"id": "packager", "name": "Packager", "stage": "Post kit",
     "role": "Writes the title, caption and hashtags and picks cover frames for every finished video.",
     "status": "live", "enabled": True, "required": False,
     "instructions": "Write like a creator, not a brand. Hook-first titles, no clickbait you can't back up.",
     "model": "", "settings": {}},
    {"id": "publisher", "name": "Publisher", "stage": "Posting",
     "role": "Posts approved reels to your connected YouTube and Instagram accounts, now or at a set time.",
     "status": "live", "enabled": True, "required": False,
     "instructions": "", "model": "",
     "settings": {"youtube_privacy": "private", "add_shorts_tag": True}},
    {"id": "analyst", "name": "Analyst", "stage": "Learning",
     "role": "Reads views, watch time and comments of posted reels and feeds lessons back to the Scriptwriter.",
     "status": "planned", "enabled": False, "required": False,
     "instructions": "Summarise what the best and worst reels did differently in 5 bullet points.",
     "model": "", "settings": {}},
]


class CrewUpdate(BaseModel):
    enabled: Optional[bool] = None
    instructions: Optional[str] = None
    model: Optional[str] = None
    settings: Optional[dict[str, Any]] = None


class StudioCrew:
    def _r(self) -> redis.Redis:
        return redis.Redis.from_url(settings.redis_url, decode_responses=True)

    def _overlay(self) -> dict[str, Any]:
        try:
            raw = self._r().get(REDIS_KEY)
        except redis.RedisError:
            return {}
        try:
            return json.loads(raw) if raw else {}
        except ValueError:
            return {}

    def _save(self, overlay: dict[str, Any]) -> None:
        self._r().set(REDIS_KEY, json.dumps(overlay))

    def list(self) -> list[dict[str, Any]]:
        overlay = self._overlay()
        out = []
        for default in DEFAULT_CREW:
            agent = copy.deepcopy(default)
            edit = overlay.get(agent["id"], {})
            for key in ("enabled", "instructions", "model"):
                if key in edit:
                    agent[key] = edit[key]
            agent["settings"] = {**agent["settings"], **edit.get("settings", {})}
            agent["customized"] = bool(edit)
            agent["default_instructions"] = default["instructions"]
            if agent["required"]:
                agent["enabled"] = True
            out.append(agent)
        return out

    def get(self, agent_id: str) -> dict[str, Any]:
        for agent in self.list():
            if agent["id"] == agent_id:
                return agent
        raise KeyError(agent_id)

    def active(self, agent_id: str) -> bool:
        agent = self.get(agent_id)
        return agent["status"] == "live" and agent["enabled"]

    def update(self, agent_id: str, body: CrewUpdate) -> dict[str, Any]:
        default = next((a for a in DEFAULT_CREW if a["id"] == agent_id), None)
        if default is None:
            raise KeyError(agent_id)
        overlay = self._overlay()
        edit = overlay.get(agent_id, {})
        if body.enabled is not None and not default["required"]:
            edit["enabled"] = body.enabled
        if body.instructions is not None:
            edit["instructions"] = body.instructions.strip()[:8000]
        if body.model is not None:
            edit["model"] = body.model.strip()[:200]
        if body.settings is not None:
            known = default["settings"]
            clean = {k: v for k, v in body.settings.items() if k in known}
            edit["settings"] = {**edit.get("settings", {}), **clean}
        overlay[agent_id] = edit
        self._save(overlay)
        return self.get(agent_id)

    def reset(self, agent_id: str) -> dict[str, Any]:
        overlay = self._overlay()
        overlay.pop(agent_id, None)
        self._save(overlay)
        return self.get(agent_id)


studio_crew = StudioCrew()
