from __future__ import annotations

import re
import uuid
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

from orchestrator.schemas import utc_now
from orchestrator.studio.cast import Member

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
    ingesting = "ingesting"  # footage/voice upload: normalising, transcribing, first cut, storyboard
    editing = "editing"  # waiting for the creator in the editor (live preview, nothing rendered yet)


ACTIVE_STATUSES = {ReelStatus.queued, ReelStatus.scripting, ReelStatus.voicing,
                   ReelStatus.building, ReelStatus.rendering, ReelStatus.ingesting}

# What the creator starts from.
VIDEO_MODES = ("faceless", "talking_head", "voiceover", "broll")
# Per-line framing in the editor: the frame blocks of the blocks library (studio/blocks). The first six are
# the classic layouts; the rest are full-frame blocks that also work without a speaker on camera.
CLASSIC_LAYOUTS = ("face", "popin", "split", "pip", "broll", "explainer")
LAYOUTS = CLASSIC_LAYOUTS + ("wall", "chat", "bars", "stack", "quote", "typer")
FACELESS_LAYOUTS = ("broll", "explainer", "wall", "chat", "bars", "stack", "quote", "typer")
# Hit blocks: short effects fired on one spoken word, on top of the line's frame.
HITS = ("bigword", "counter", "flash", "lowerthird")
CAMERAS = ("hold", "push", "pull", "punch")
GRADES = ("original", "clean", "punch", "warm", "cool", "film", "mono", "night")
CAPTION_PLACES = ("", "top", "middle", "bottom")  # "" = where the style puts them
MOODS = ("", "happy", "excited", "curious", "worried", "wow")  # "" = read from the words
CAPTION_PRESETS = ("style", "bold", "boxed", "minimal", "karaoke", "none")


class Scene(BaseModel):
    kind: str = "point"
    kicker: str = ""  # small label above the headline
    headline: str
    highlight: str = ""  # word(s) in the headline drawn in the accent colour
    body: str = ""
    items: list[str] = Field(default_factory=list)  # for kind=list
    stat: str = ""  # for kind=stat, e.g. "48M"
    voiceover: str = ""
    speaker: int = 0  # who says it, in a script with more than one voice
    name: str = ""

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
        return value[:80]


class SceneTiming(BaseModel):
    start: float
    duration: float
    words: list[tuple[str, float, float]] = Field(default_factory=list)  # (word, start, end) absolute seconds


class Asset(BaseModel):
    """A file the creator brought: the main footage/voice, B-roll clips or photos, or music."""
    id: str = Field(default_factory=lambda: f"as_{uuid.uuid4().hex[:8]}")
    kind: str = "video"  # video | image | audio
    role: str = "broll"  # source | broll | music
    name: str = ""
    path: str = ""  # relative to the reel's project folder
    duration: float = 0.0
    width: int = 0
    height: int = 0
    has_audio: bool = False
    face: list[float] = Field(default_factory=list)  # the speaker's face in the frame: centre x, centre y, height (0-1)
    begin: float = 0.0  # play a clip from here (set per line, see Line.broll_start)
    cutout: str = ""  # the speaker on a transparent background: path like `path`


class Word(BaseModel):
    text: str
    start: float
    end: float
    cut: bool = False  # cut by the creator (or the Cutter agent)
    filler: bool = False  # um / uh ... (removed while Edit.cut_fillers is on)


class Hit(BaseModel):
    """A hit block fired on one word of a line (big word, counter, flash, lower third)."""
    block: str
    word: int = -1  # word index it lands on (-1: the line's first kept word)
    text: str = ""  # what it shows; empty = taken from the word

    @field_validator("block")
    @classmethod
    def _block(cls, value: str) -> str:
        if value not in HITS:
            raise ValueError(f"unknown hit block {value!r}")
        return value


class Line(BaseModel):
    """One storyboard line: a span of words with its own framing."""
    id: str = Field(default_factory=lambda: f"ln_{uuid.uuid4().hex[:6]}")
    first: int  # word index, inclusive
    last: int  # word index, inclusive
    layout: str = "face"
    camera: str = "hold"
    card: Optional[Scene] = None  # text for popin / split / pip / explainer
    broll: str = ""  # asset id for layout=broll (or the panel of pip/split)
    broll_start: float = Field(default=0.0, ge=0.0)  # seconds into that clip where it starts playing
    mood: str = ""  # how a character plays it, see MOODS
    zoom_word: int = -1  # word index to punch in on
    media: list[str] = Field(default_factory=list)  # more asset ids, for blocks that show several (wall)
    hits: list[Hit] = Field(default_factory=list)  # hit blocks fired on words of this line
    why: str = ""  # the director's one-line reason

    @field_validator("mood")
    @classmethod
    def _mood(cls, value: str) -> str:
        return value if value in MOODS else ""

    @field_validator("layout")
    @classmethod
    def _layout(cls, value: str) -> str:
        return value if value in LAYOUTS else "face"

    @field_validator("camera")
    @classmethod
    def _camera(cls, value: str) -> str:
        return value if value in CAMERAS else "hold"


class Edit(BaseModel):
    """The single source of truth for an edited video. The UI and the agents only change this;
    the composition is rebuilt from it every time."""
    source: str = ""  # asset id of the main footage or voice
    language: str = ""
    words: list[Word] = Field(default_factory=list)
    lines: list[Line] = Field(default_factory=list)
    max_pause: float = Field(default=0.35, ge=0.1, le=3.0)
    cut_fillers: bool = True
    grade: str = "clean"
    caption: str = "bold"
    caption_words: int = Field(default=3, ge=1, le=6)
    caption_place: str = ""
    caption_size: float = Field(default=1.0, ge=0.7, le=1.4)
    accent: str = ""  # overrides the style's accent colour
    music: str = ""  # asset id
    music_volume: float = Field(default=0.14, ge=0.0, le=1.0)
    sfx: bool = True
    notes: list[str] = Field(default_factory=list)  # plain-words change requests applied so far

    @field_validator("grade")
    @classmethod
    def _grade(cls, value: str) -> str:
        return value if value in GRADES else "clean"

    @field_validator("caption")
    @classmethod
    def _caption(cls, value: str) -> str:
        return value if value in CAPTION_PRESETS else "bold"

    @field_validator("caption_place")
    @classmethod
    def _place(cls, value: str) -> str:
        return value if value in CAPTION_PLACES else ""

    @field_validator("accent")
    @classmethod
    def _accent(cls, value: str) -> str:
        value = (value or "").strip()
        return value if re.fullmatch(r"#[0-9a-fA-F]{6}", value) else ""


class Reel(BaseModel):
    id: str = Field(default_factory=lambda: f"reel_{uuid.uuid4().hex[:12]}")
    prompt: str
    name: str = ""  # the creator's own title; empty = show the generated title or the prompt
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
    mode: str = "faceless"  # see VIDEO_MODES
    script: str = ""  # the creator's own words, spoken exactly as written (animated videos)
    cast: list[Member] = Field(default_factory=list)  # who plays each speaker, in a place (cast.py)
    place: str = ""  # an editing style on a character: where they are filmed (a world with a cast)
    take: Optional[Asset] = None  # that footage; its name says what it was filmed from (filming.py)
    recorded: list[str] = Field(default_factory=list)  # the voice each line was recorded with
    edit: Optional[Edit] = None  # None: made by the old prompt-only pipeline
    assets: list[Asset] = Field(default_factory=list)
    quality: str = ""  # last render: prototype | final
    post_kit: dict[str, Any] = Field(default_factory=dict)  # {"title", "caption", "hashtags", "covers"}
    media_token: str = Field(default_factory=lambda: uuid.uuid4().hex)  # signs the live-preview media URLs
    lab: str = ""  # a Style Lab test render (hidden from the video lists)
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
