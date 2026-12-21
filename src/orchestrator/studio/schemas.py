from __future__ import annotations

import uuid
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

from orchestrator.schemas import utc_now

SCENE_KINDS = ("hook", "point", "list", "stat", "cta")


class ReelStatus(str, Enum):
    queued = "queued"
    scripting = "scripting"
    voicing = "voicing"
    building = "building"
    rendering = "rendering"
    review = "review"  # rendered; waiting for the owner's approval
    approved = "approved"
    rejected = "rejected"
    failed = "failed"


ACTIVE_STATUSES = {ReelStatus.queued, ReelStatus.scripting, ReelStatus.voicing,
                   ReelStatus.building, ReelStatus.rendering}


class Scene(BaseModel):
    kind: str = "point"
    kicker: str = ""  # small label above the headline
    headline: str
    highlight: str = ""  # word(s) in the headline drawn in the accent colour
    body: str = ""
    items: list[str] = Field(default_factory=list)  # for kind=list
    stat: str = ""  # for kind=stat, e.g. "48M"
    voiceover: str = ""

    @field_validator("kind")
    @classmethod
    def _kind(cls, value: str) -> str:
        value = (value or "point").strip().lower()
        return value if value in SCENE_KINDS else "point"

    @field_validator("items")
    @classmethod
    def _items(cls, value: list[str]) -> list[str]:
        return [str(v).strip() for v in value if str(v).strip()][:5]


class Storyboard(BaseModel):
    title: str
    cta_keyword: str = ""
    caption: str = ""  # post caption
    hashtags: list[str] = Field(default_factory=list)
    scenes: list[Scene]

    @field_validator("scenes")
    @classmethod
    def _scenes(cls, value: list[Scene]) -> list[Scene]:
        if not value:
            raise ValueError("storyboard needs at least one scene")
        return value[:12]


class SceneTiming(BaseModel):
    start: float
    duration: float
    words: list[tuple[str, float, float]] = Field(default_factory=list)  # (word, start, end) absolute seconds


class Reel(BaseModel):
    id: str = Field(default_factory=lambda: f"reel_{uuid.uuid4().hex[:12]}")
    prompt: str
    style: str = "kinetic"
    parent_id: str = ""
    revision_note: str = ""
    status: ReelStatus = ReelStatus.queued
    stage_detail: str = ""
    error: str = ""
    storyboard: Optional[Storyboard] = None
    timings: list[SceneTiming] = Field(default_factory=list)
    duration_sec: float = 0.0
    voice: str = ""  # provider used: say | none
    scene_builder: str = ""  # template | agent_sdk
    builder_notes: str = ""
    agent_cost_usd: float = 0.0
    video_path: str = ""
    review: dict[str, Any] = Field(default_factory=dict)  # Reviewer: {"score", "notes", "checks"}
    posts: list["Post"] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)


class Post(BaseModel):
    """One publish of a reel to one platform."""
    id: str = Field(default_factory=lambda: f"post_{uuid.uuid4().hex[:10]}")
    platform: str  # youtube | instagram
    status: str = "scheduled"  # scheduled | posting | posted | failed | canceled
    scheduled_at: str = ""  # ISO UTC; empty = as soon as possible
    title: str = ""
    caption: str = ""
    privacy: str = ""  # youtube only
    remote_id: str = ""
    url: str = ""
    error: str = ""
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)


class PublishRequest(BaseModel):
    platforms: list[str] = Field(min_length=1)
    scheduled_at: str = ""  # ISO 8601; empty = now
    title: str = Field(default="", max_length=100)
    caption: str = Field(default="", max_length=2200)
    youtube_privacy: str = ""  # private | unlisted | public


Reel.model_rebuild()


class ReelCreate(BaseModel):
    prompt: str = Field(min_length=3, max_length=4000)
    style: str = "kinetic"


class ReelRevise(BaseModel):
    note: str = Field(min_length=2, max_length=2000)
