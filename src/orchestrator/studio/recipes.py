"""Style recipes: the editing grammar of a style, separate from its skin.

A recipe says what is on screen when, which moves are set off by what is heard, how fast the cuts come,
how captions and sound behave, and what the style never does. The skin (palette, fonts, decoration) stays in
`styles.py` and can be swapped for a creator's brand without changing the grammar.

Recipes live as YAML files in `studio/catalog/`, one per style, and are validated when loaded.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from orchestrator.studio.schemas import (CAMERAS, CAPTION_PRESETS, FACELESS_LAYOUTS, GRADES, HITS, LAYOUTS,
                                         VIDEO_MODES)

CATALOG_DIR = Path(__file__).with_name("catalog")
SECTIONS = ("edit", "host", "cast3d", "motion", "world", "talking_head", "faceless", "story", "tutorial", "promo", "addon")
SECTION_NAMES = {"edit": "Edit my video", "host": "Characters", "cast3d": "3D characters", "motion": "Motion design", "world": "Other art styles", "talking_head": "Talking head", "faceless": "Faceless & explainer", "story": "Stories",
                 "tutorial": "Tutorials & screen", "promo": "Promo & launch", "addon": "Add-ons"}
SFX_NAMES = ("whoosh", "pop", "tick", "riser", "none")

# What can set a move off. Every move must be set off by something heard or seen, never a bare timer.
TRIGGERS = re.compile(r"^(line_start|line_end|first_line|last_line|layout_change|card|list|punch|number|"
                      r"word:(emphasis|number|keyword|longest)|beat)$")
# What a move can do: the editor's layouts, cameras, cards, captions and sound, and `block.<id>` for any
# block in the blocks library. Block moves are carried out by the Director: a frame block takes over the
# lines its trigger picks, a hit block lands on the word its trigger picks.
ACTIONS = re.compile(r"^(layout\.(" + "|".join(LAYOUTS) + r")|camera\.(" + "|".join(CAMERAS) + r")|"
                     r"card\.(pop|slide|drop|type|fade)|caption\.(highlight|pop|swap)|"
                     r"sfx\.(" + "|".join(SFX_NAMES[:-1]) + r")|block\.(" + "|".join(LAYOUTS + HITS) + r"))$")
# Frame blocks take whole lines, so a word trigger makes no sense for them.
FRAME_TRIGGERS = ("first_line", "last_line", "card", "list", "number")
EASES = re.compile(r"^(none|hard|steps|(power[1-4]|back|expo|sine|circ|elastic)\.(in|out|inOut))$")


class RecipeError(ValueError):
    pass


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a typo in a recipe is an error, not silently ignored


class Move(_Strict):
    when: str
    do: str
    secs: float = Field(0.3, ge=0.0, le=4.0)
    ease: str = "power3.out"
    note: str = ""

    @field_validator("when")
    @classmethod
    def _when(cls, v: str) -> str:
        if not TRIGGERS.match(v):
            raise ValueError(f"unknown trigger {v!r}")
        return v

    @field_validator("do")
    @classmethod
    def _do(cls, v: str) -> str:
        if not ACTIONS.match(v):
            raise ValueError(f"unknown action {v!r}")
        return v

    @field_validator("ease")
    @classmethod
    def _ease(cls, v: str) -> str:
        if not EASES.match(v):
            raise ValueError(f"unknown easing {v!r}")
        return v

    @model_validator(mode="after")
    def _block_trigger(self) -> "Move":
        block = self.block
        if block in LAYOUTS and self.when not in FRAME_TRIGGERS:
            raise ValueError(f"block.{block} takes whole lines; set it off with one of {', '.join(FRAME_TRIGGERS)}")
        return self

    @property
    def block(self) -> str:
        return self.do.split(".", 1)[1] if self.do.startswith("block.") else ""


class Shots(_Strict):
    """How the Director lays lines out. `cycle` repeats after the opener."""
    opener: str = "popin"
    cycle: list[str] = Field(default_factory=lambda: ["face", "split", "face", "explainer", "popin", "pip"])
    no_face_opener: str = "explainer"
    no_face_cycle: list[str] = Field(default_factory=lambda: ["broll", "explainer"])
    broll_every: int = Field(4, ge=0, le=12)  # with a speaker: every Nth line cuts away to B-roll (0 = never)
    cameras: list[str] = Field(default_factory=lambda: ["push", "punch", "hold"])
    hits_every: int = Field(2, ge=1, le=12)  # at most one hit block (big word, counter...) every N lines

    @model_validator(mode="after")
    def _check(self) -> "Shots":
        for name in [self.opener, *self.cycle]:
            if name not in LAYOUTS:
                raise ValueError(f"unknown layout {name!r}")
        for name in [self.no_face_opener, *self.no_face_cycle]:
            if name not in FACELESS_LAYOUTS:
                raise ValueError(f"{name!r} needs a speaker; without one use {', '.join(FACELESS_LAYOUTS)}")
        if not self.cycle or not self.no_face_cycle:
            raise ValueError("cycle and no_face_cycle need at least one layout")
        if any(c not in CAMERAS for c in self.cameras) or not self.cameras:
            raise ValueError(f"cameras must be some of {CAMERAS}")
        for a, b, c in zip(self.cycle, self.cycle[1:], self.cycle[2:]):
            if a == b == c:
                raise ValueError("the cycle repeats one layout three times in a row")
        return self


class Pace(_Strict):
    shot: tuple[float, float] = (1.5, 4.0)    # median seconds between visual changes
    longest_shot: float = 8.0                  # no framing held longer than this
    longest_still: float = 3.5                 # without a speaker: the picture never freezes longer than this
    max_pause: float = Field(0.35, ge=0.1, le=3.0)  # longest silence the Cutter keeps
    # How the planner splits speech into lines (one line = one shot). The defaults suit 2-4 s shots; fast
    # styles (Style Lab measures them) cut sooner: fewer words per line and a shorter minimum.
    line_words: int = Field(12, ge=2, le=16)       # a line ends after this many words at the latest
    min_line: float = Field(1.8, ge=0.5, le=4.0)   # a line shorter than this folds into its neighbour

    @model_validator(mode="after")
    def _check(self) -> "Pace":
        lo, hi = self.shot
        if not 0.2 <= lo <= hi <= 20:
            raise ValueError("shot must be [low, high] seconds with 0.2 <= low <= high <= 20")
        if self.longest_shot < hi:
            raise ValueError("longest_shot must be at least the top of the shot range")
        return self


class Captions(_Strict):
    preset: str = "bold"
    words: int = Field(3, ge=1, le=6)

    @field_validator("preset")
    @classmethod
    def _preset(cls, v: str) -> str:
        if v not in CAPTION_PRESETS:
            raise ValueError(f"caption preset must be one of {CAPTION_PRESETS}")
        return v


class Sound(_Strict):
    """Which generated effect plays on which event ("none" = silent)."""
    layout_change: str = "whoosh"
    card: str = "pop"
    punch: str = "tick"
    music_volume: float = Field(0.14, ge=0.0, le=0.6)

    @field_validator("layout_change", "card", "punch")
    @classmethod
    def _sfx(cls, v: str) -> str:
        if v not in SFX_NAMES:
            raise ValueError(f"sound must be one of {SFX_NAMES}")
        return v


class Example(_Strict):
    """What Elio renders to show the style in the catalogue (see examples.py): our own words, drawn footage."""
    script: str = Field(min_length=40, max_length=420)
    speaker: bool = False                # True: the drawn presenter talks to camera; False: voice only
    look: int = Field(0, ge=0, le=3)     # which drawn presenter
    scenes: list[str] = Field(default_factory=list)  # drawn B-roll, by name (samples.SCENES)
    voice: str = "Samantha"

    @field_validator("scenes")
    @classmethod
    def _scenes(cls, v: list[str]) -> list[str]:
        from orchestrator.studio.samples import SCENES

        bad = [n for n in v if n not in SCENES]
        if bad:
            raise ValueError(f"unknown scene {bad[0]!r}; use some of {', '.join(SCENES)}")
        return v


class Recipe(_Strict):
    id: str
    name: str
    section: Literal["edit", "host", "cast3d", "motion", "world", "talking_head", "faceless", "story", "tutorial", "promo", "addon"]
    modes: list[str]                     # which kinds of video it works for (VIDEO_MODES)
    footage: str                         # what the creator needs to bring, in plain words
    fits: list[str] = Field(default_factory=list)
    rule: str                            # the one rule that makes the style what it is
    shots: Shots = Field(default_factory=Shots)
    moves: list[Move] = Field(default_factory=list)
    pace: Pace = Field(default_factory=Pace)
    captions: Captions = Field(default_factory=Captions)
    sound: Sound = Field(default_factory=Sound)
    grade: str = "clean"
    never: list[str] = Field(default_factory=list)
    checks: list[str] = Field(default_factory=list)
    skin: str                            # a style id from styles.py
    look: str = ""                       # studio/looks: draws the creator's own video in this style
    world: str = ""                      # studio/worlds.py: an animated host or story drawn from the script
    credits: str = ""
    example: Optional[Example] = None    # every catalogue style has one; styles from Style Lab do not

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not re.fullmatch(r"[a-z][a-z0-9-]{1,40}", v):
            raise ValueError("id must be lowercase letters, digits and dashes")
        return v

    @field_validator("modes")
    @classmethod
    def _modes(cls, v: list[str]) -> list[str]:
        bad = [m for m in v if m not in VIDEO_MODES]
        if bad or not v:
            raise ValueError(f"modes must be some of {VIDEO_MODES}")
        return v

    @field_validator("grade")
    @classmethod
    def _grade(cls, v: str) -> str:
        if v not in GRADES:
            raise ValueError(f"grade must be one of {GRADES}")
        return v

    @model_validator(mode="after")
    def _check(self) -> "Recipe":
        from orchestrator.studio.styles import STYLES

        if self.skin not in STYLES:
            raise ValueError(f"skin {self.skin!r} is not a style in styles.py")
        if len(self.rule) > 160:
            raise ValueError("rule must be one sentence (160 characters or fewer)")
        if self.look:
            from orchestrator.studio.looks import LAYOUTS as LOOK_LAYOUTS, LOOKS

            if self.look not in LOOKS:
                raise ValueError(f"unknown look {self.look!r}")
            if bad := [x for x in (self.shots.opener, *self.shots.cycle) if x not in LOOK_LAYOUTS]:
                raise ValueError(f"a look has no layout {bad[0]!r}")
        if not self.moves and not self.look and not self.world:
            raise ValueError("a recipe needs at least one move")
        return self

    # ---------------------------------------------------------------- for agents and the UI

    def brief(self) -> str:
        """The recipe as plain instructions for the Director model."""
        moves = "; ".join(f"on {m.when}: {m.do} ({m.secs:g}s{', ' + m.note if m.note else ''})" for m in self.moves)
        lo, hi = self.pace.shot
        parts = [
            f"Style: {self.name}. The rule: {self.rule}",
            f"Shot order with a speaker: open on {self.shots.opener}, then repeat {', '.join(self.shots.cycle)}"
            + (f"; cut away to B-roll about every {self.shots.broll_every} lines" if self.shots.broll_every else ""),
            f"Without a speaker: open on {self.shots.no_face_opener}, then {', '.join(self.shots.no_face_cycle)}.",
            f"Camera moves to use: {', '.join(self.shots.cameras)}.",
            f"Moves: {moves}.",
            f"At most one hit block every {self.shots.hits_every} lines.",
            f"Pace: a visual change every {lo:g}-{hi:g}s, never hold one framing over {self.pace.longest_shot:g}s.",
        ]
        if self.look:
            parts = [parts[0], parts[1], parts[3], parts[6],
                     "Layouts to use: face, popin, split, pip, explainer, and broll when there is footage. No hit blocks.",
                     "A card's headline is 1-3 words taken from the line exactly as spoken; add items only for a spoken list."]
        if self.never:
            parts.append("Never: " + "; ".join(self.never) + ".")
        return "\n".join(parts)

    @property
    def speakers(self) -> int:
        """How many people a script for this style can have."""
        if not self.world:
            return 1
        from orchestrator.studio.worlds import WORLDS

        return WORLDS[self.world].get("speakers", 1)

    def blocks(self) -> list[str]:
        """The library blocks this style uses, in order of first use."""
        seen: list[str] = []
        for name in [self.shots.opener, *self.shots.cycle, *(m.block for m in self.moves)]:
            if name and name not in seen:
                seen.append(name)
        return seen

    def fingerprint_json(self) -> str:
        """The recipe without fields it does not use, so adding one never makes a finished example look stale."""
        return self.model_dump_json(exclude={k for k in ("look", "world") if not getattr(self, k)})

    def public(self) -> dict:
        lo, hi = self.pace.shot
        return {"id": self.id, "section": self.section, "section_name": SECTION_NAMES[self.section],
                "modes": self.modes, "footage": self.footage, "fits": self.fits, "rule": self.rule,
                "pace": {"shot": [lo, hi], "label": pace_label(self.pace)},
                "moves": [m.model_dump() for m in self.moves], "never": self.never, "blocks": self.blocks(),
                "captions": self.captions.model_dump(), "grade": self.grade,
                "speakers": self.speakers,
                "kind": "look" if self.look else "world" if self.world else "classic"}


def pace_label(pace: Pace) -> str:
    mid = sum(pace.shot) / 2
    return "Hyper" if mid < 1.5 else "Fast" if mid < 2.6 else "Steady" if mid < 4 else "Calm"


def parse(text: str, source: str = "recipe") -> Recipe:
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise RecipeError(f"{source}: not valid YAML ({exc})") from exc
    if not isinstance(data, dict):
        raise RecipeError(f"{source}: a recipe must be a mapping")
    _no_yes_no_keys(data, source)
    try:
        return Recipe.model_validate(data)
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'recipe'}: {e['msg']}" for e in exc.errors())
        raise RecipeError(f"{source}: {problems}") from exc


def _no_yes_no_keys(node, source: str, where: str = "recipe") -> None:
    """YAML reads the bare keys on/off/yes/no as true/false: say so plainly instead of a confusing error."""
    if isinstance(node, dict):
        for key, value in node.items():
            if isinstance(key, bool):
                raise RecipeError(f"{source}: {where} has a key YAML reads as {str(key).lower()} "
                                  "(on, off, yes or no); moves use `when:`")
            _no_yes_no_keys(value, source, f"{where}.{key}")
    elif isinstance(node, list):
        for n, item in enumerate(node):
            _no_yes_no_keys(item, source, f"{where}.{n}")


@lru_cache(maxsize=1)
def load_all() -> dict[str, Recipe]:
    recipes: dict[str, Recipe] = {}
    for path in sorted(CATALOG_DIR.glob("*.yaml")):
        recipe = parse(path.read_text(encoding="utf-8"), path.name)
        if recipe.id != path.stem:
            raise RecipeError(f"{path.name}: id {recipe.id!r} must match the file name")
        recipes[recipe.id] = recipe
    return {**recipes, **_world_recipes()}


def _world_recipes() -> dict[str, Recipe]:
    """Places and other animated worlds are drawn whole by their world; here is only what the editor needs of them."""
    from orchestrator.studio.worlds import WORLDS

    return {wid: Recipe(id=wid, name=w["name"], section=w["group"] if w["group"] in ("host", "cast3d", "motion") else "world",
                        modes=["faceless", "voiceover", "broll"], footage="A script, an idea or a voice recording",
                        fits=w.get("fits", []), rule=w["tagline"].rstrip(".") + ".", world=wid, skin="kinetic",
                        shots=Shots(no_face_opener="explainer", no_face_cycle=["explainer", "broll"]),
                        pace=Pace(shot=(1.2, 5.0), longest_shot=9, line_words=14, min_line=1.4),
                        captions=Captions(preset="style", words=3), sound=Sound(music_volume=0.12), grade="original")
            for wid, w in WORLDS.items()}


MY_PREFIX = "my-"  # styles learned in Style Lab ("My styles"); catalogue ids never start with it


def user_recipe(style_id: str) -> Optional[Recipe]:
    """A style the creator learned in Style Lab (a draft being tried, or a saved one)."""
    if not style_id.startswith(MY_PREFIX):
        return None
    from orchestrator.studio.lab import lab_store

    lab = lab_store.by_style(style_id)
    if lab is None or not lab.recipe:
        return None
    try:
        return parse(lab.recipe, style_id)
    except RecipeError:
        return None


def get_recipe(style_id: str) -> Optional[Recipe]:
    """The recipe for a style id (falls back to the default style's recipe)."""
    from orchestrator.studio.styles import DEFAULT_STYLE

    recipes = load_all()
    return recipes.get(style_id) or user_recipe(style_id) or recipes.get(DEFAULT_STYLE)


# ---------------------------------------------------------------- reviewer: does the render keep the pace?

def pace_notes(recipe: Recipe, shots: list[float], scan_result=None, *, has_speaker: bool) -> list[str]:
    """Compare planned shot lengths (and, without a speaker, the scanned stillness) with the recipe."""
    notes: list[str] = []
    if not shots:
        return notes
    lo, hi = recipe.pace.shot
    ordered = sorted(shots)
    median = ordered[len(ordered) // 2] if len(ordered) % 2 else sum(ordered[len(ordered) // 2 - 1:len(ordered) // 2 + 1]) / 2
    if median > hi * 1.15:
        notes.append(f"Pace: shots last {median:.1f}s on average; {recipe.name} wants {lo:g}-{hi:g}s. "
                     "Split long lines or add cutaways.")
    elif median < lo * 0.85:
        notes.append(f"Pace: shots last {median:.1f}s on average; {recipe.name} breathes at {lo:g}-{hi:g}s. "
                     "Merge some lines or hold the face longer.")
    longest = max(shots)
    if longest > recipe.pace.longest_shot:
        notes.append(f"Pace: one framing holds for {longest:.1f}s; {recipe.name} changes it within "
                     f"{recipe.pace.longest_shot:g}s.")
    if scan_result is not None and not has_speaker and scan_result.longest_still > recipe.pace.longest_still:
        notes.append(f"The picture freezes for {scan_result.longest_still:.1f}s at a stretch; keep something "
                     f"moving at least every {recipe.pace.longest_still:g}s (a push-in, a new card, a cutaway).")
    return notes
