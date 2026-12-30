"""The cast: characters in one art style that a creator picks, renames and dresses, then puts in any place.

There are two casts, each in one art style that never mixes with the other: drawn people ("2d") and 3D characters ("3d").
A character is a head (world2d_js/cast.js) or a 3D body (world_js/sets.js), a voice, an outfit and a colour. Everything but the head can be changed, for
one video or for good: a changed character is kept as one of "My characters" and is ready for the next video.
"""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

from pydantic import BaseModel, Field, computed_field, field_validator

OUTFITS = {"cardigan": "Cardigan", "hoodie": "Hoodie", "stripes": "Striped tee", "shirt": "Open shirt", "blazer": "Blazer",
           "suit": "Suit and tie", "kurta": "Kurta", "sweater": "Roll-neck sweater"}

# id: name, who they are, voice (macOS), Hindi voice, outfit, colour
_CAST_2D: dict[str, tuple[str, str, str, str, str, str]] = {
    "nora": ("Nora", "The host. Warm, quick and a little cheeky.", "Samantha", "Lekha", "blazer", "#e8a21f"),
    "dev": ("Dev", "The enthusiast. Cannot wait to explain it.", "Rishi", "Aman", "hoodie", "#9b86c9"),
    "asha": ("Asha", "The wise one. Has seen it all and will tell you.", "Moira", "Lekha", "cardigan", "#7d2338"),
    "theo": ("Theo", "The storyteller. Calm, steady, never in a rush.", "Daniel", "Aman", "shirt", "#4d6a92"),
    "mei": ("Mei", "The friend who asks what you are thinking.", "Karen", "Kiyara", "stripes", "#e8645a"),
    "zoya": ("Zoya", "The curious one. Good questions, better answers.", "Tessa", "Kiyara", "kurta", "#2f8f86"),
    "leo": ("Leo", "Eighteen and sure about everything.", "Daniel", "Aman", "sweater", "#3f7f9a"),
    "victor": ("Victor", "The anchor. Takes very silly things very seriously.", "Daniel", "Aman", "suit", "#27315c"),
}
# The 3D cast: what they wear is one extra on top of a body that is theirs.
_CAST_3D: dict[str, tuple[str, str, str, str, str, str]] = {
    "dabbu": ("Dabbu", "The box pet. Lives on your desk and has opinions about it.", "Junior", "Kiyara", "plain", "#ffc145"),
    "momo": ("Momo", "The soft-hearted monster. Asks what everyone is thinking.", "Daniel", "Aman", "plain", "#63c7b2"),
    "nila": ("Nila", "The clever friend. Always has the number ready.", "Samantha", "Lekha", "glasses", "#e9a12f"),
    "kiki": ("Kiki", "The cat. Unimpressed, and usually right.", "Karen", "Kiyara", "plain", "#b9a5ea"),
    "bolt": ("Bolt", "The little robot. Explains it one step at a time.", "Fred", "Aman", "plain", "#5fa8ee"),
    "kabir": ("Kabir", "The big brother. Relaxed, until it is about money.", "Rishi", "Aman", "plain", "#2f62c9"),
}
OUTFITS_3D = {"plain": "Nothing extra", "glasses": "Glasses", "headphones": "Headphones", "party": "Party hat"}
_CAST = {**_CAST_2D, **_CAST_3D}
MOST = 3  # people in one video
MOST_3D = 2
# The same few system voices play everyone, so some are pitched up or down to stay apart.
_PITCH = {"asha": 0.95, "dev": 1.04, "theo": 0.96, "mei": 1.05, "leo": 1.13, "victor": 0.9,
          "dabbu": 1.12, "kiki": 1.1, "bolt": 1.04}
# The same characters read by ElevenLabs: English voice, Hindi voice.
_ELEVEN = {
    "nora": ("cgSgspJ2msm6clMCkdW9", "kY16hiiyqpyKMJo5kD4D"), "dev": ("5gLmwAt5f6ds5Lk8THRi", "0GX60Gc0c2xLTa6QCDkV"),
    "asha": ("XrExE9yKIg1WjnnlVkGX", "wSMP2ehaozb5I36yi8vg"), "theo": ("JBFqnCBsd6RMkjVDRZzb", "Aano0MRpH01ekWzUtv60"),
    "mei": ("FGY2WhTYpPnrIDTdsKH5", "UjyXWA6lD39dFijK4hDa"), "zoya": ("ycCum1y4YWyW2cbxhfSp", "MwzZwj0XtnTo34qWrhtK"),
    "leo": ("bIHbv24MWmeRgasZH58o", "BHfE7vYtX7ZOsFMEVIZA"), "victor": ("onwK4e9ZLuTAKqWW03F9", "K24eC7JpUgk8zMtQYrpV"),
    "dabbu": ("TX3LPaxmHKxFdv7VOQHJ", "BFNscmhmWcKCrLj7X2Qw"), "momo": ("N2lVS1w4EtoT3dr4eOWO", "VyOoqdI3mQKU0Vp6J6PT"),
    "nila": ("EXAVITQu4vr4xnSDxMaL", "YLl8jniOrWWYxdmKuWsg"), "kiki": ("pFZP5JQG7iQjIQuC4Bku", "MwzZwj0XtnTo34qWrhtK"),
    "bolt": ("cjVigY5qzO86Huf0OWal", "J6PG1todfcXriRLxBRCR"), "kabir": ("ztqec8EkKigDU4ai0DaX", "0GX60Gc0c2xLTa6QCDkV"),
}
_HEX = re.compile(r"#[0-9a-fA-F]{6}")


def art_of(character: str) -> str:
    return "3d" if character in _CAST_3D else "2d"


def outfits_of(art: str) -> dict[str, str]:
    return OUTFITS_3D if art == "3d" else OUTFITS


class Member(BaseModel):
    """One character as they appear in a video."""
    character: str
    name: str = ""
    voice: str = ""  # empty: the character's own
    outfit: str = ""
    color: str = ""
    saved: str = ""  # id in My characters it was picked from

    @field_validator("character")
    @classmethod
    def _known(cls, value: str) -> str:
        if value not in _CAST:
            raise ValueError("Unknown character")
        return value

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return re.sub(r"[\s:]+", " ", value or "").strip()[:18]

    @field_validator("outfit")
    @classmethod
    def _outfit(cls, value: str) -> str:
        return value if value in OUTFITS or value in OUTFITS_3D else ""

    @field_validator("color")
    @classmethod
    def _color(cls, value: str) -> str:
        return value.lower() if _HEX.fullmatch(value or "") else ""

    @computed_field
    @property
    def art(self) -> str:
        return art_of(self.character)

    def full(self) -> "Member":
        """With everything left open filled in from the character."""
        name, _, _, _, outfit, color = _CAST[self.character]
        return self.model_copy(update={"name": self.name or name, "outfit": self.outfit if self.outfit in outfits_of(self.art) else outfit, "color": self.color or color})

    def say(self, hindi: bool) -> tuple[str, float]:
        """The voice that reads their lines and how far to pitch it. A voice picked by hand is left as it is."""
        return (self.voice, 1.0) if self.voice and not self.voice.startswith("el:") else (_CAST[self.character][3 if hindi else 2], _PITCH.get(self.character, 1.0))

    def say_eleven(self, hindi: bool) -> tuple[str, float]:
        """The same with ElevenLabs. A Mac voice picked by hand does not exist there, so the character's own is used."""
        if self.voice.startswith("el:"):
            return self.voice, 1.0
        return f"el:{_ELEVEN[self.character][1 if hindi else 0]}", 1.12 if self.character == "dabbu" and not hindi else 1.0


def built_in() -> list[dict[str, Any]]:
    return [{"id": cid, "character": cid, "name": c[0], "about": c[1], "voice": "", "outfit": c[4], "color": c[5], "art": art_of(cid), "mine": False}
            for cid, c in _CAST.items()]


def fill(members: list[Member], speakers: list[str], taken: list[Member] | None = None, art: str = "2d") -> list[Member]:
    """Who plays each voice in the script. A name in the script takes the picked character of that name; the rest
    are handed out in the order they were picked, then from the characters nobody picked. `taken` already have a place. Only `art` characters play."""
    everyone, most = (_CAST_3D, MOST_3D) if art == "3d" else (_CAST_2D, MOST)
    count = max(1, min(max(len(speakers), 1), most))
    left = [m.full() for m in members if m.art == art]
    out: list[Member | None] = [*(taken or []), *[None] * count][:max(count, len(taken or []))]
    for n, name in enumerate(speakers[:count]):
        if out[n] is None and name and (match := next((m for m in left if m.name.lower() == name.lower()), None)):
            out[n] = match
            left.remove(match)
    for n, name in enumerate(speakers[:count]):  # an unpicked character whose own name is in the script
        if out[n] is None and name and name.lower() in everyone and all(m.character != name.lower() for m in left + [o for o in out if o]):
            out[n] = Member(character=name.lower()).full()
    used = {m.character for m in out if m}
    for n in range(count):
        if out[n] is None:
            if left:
                pick = left.pop(0)
            else:
                pick = Member(character=next((c for c in everyone if c not in used), next(iter(everyone)))).full()
            name = speakers[n] if n < len(speakers) else ""
            out[n] = pick.model_copy(update={"name": Member(character=pick.character, name=name).name or pick.name})
        used.add(out[n].character)
    return [m for m in out if m]


def seats(world: dict[str, Any], beats: list[Any], cast: list[Member]) -> list[Member]:
    """Who is in the scene, one for each speaker number in `beats` (or scenes). Someone picked who never speaks still
    sits there and listens. People from the other art style cannot be drawn here, so the scene's own cast stands in."""
    art, most = world["art"], world["speakers"]
    names: dict[int, str] = {}
    for beat in beats:
        names[max(0, beat.speaker)] = names.get(max(0, beat.speaker), "") or beat.name
    count = min(most, max(names, default=0) + 1)
    chosen = [m.full() for m in cast if m.art == art][:most]
    if len(chosen) >= count:
        return chosen
    said = [names.get(n, "") for n in range(count)]
    if chosen:
        return chosen + fill([], said, taken=chosen, art=art)[len(chosen):]
    own = fill([Member(character=c) for c in world["cast"][:count]], said, art=art)
    playing = {m.character for m in own}
    return own + [Member(character=c).full() for c in world["cast"] if c not in playing][:max(0, world.get("least", 1) - len(own))]


# ---------------------------------------------------------------- My characters

class Mine(Member):
    id: str = Field(default_factory=lambda: f"char_{uuid.uuid4().hex[:8]}")
    hidden: bool = False  # removed from the list; kept so it can come back


def _file():
    from orchestrator import config

    return config.settings.studio_dir / "characters.json"


def _all() -> list[Mine]:
    try:
        return [Mine(**m) for m in json.loads(_file().read_text(encoding="utf-8"))]
    except (OSError, ValueError):
        return []


def mine() -> list[dict[str, Any]]:
    return [{**m.full().model_dump(exclude={"saved", "hidden"}), "about": f"Based on {_CAST[m.character][0]}", "mine": True}
            for m in _all() if not m.hidden]


def keep(member: Member, char_id: str = "") -> dict[str, Any]:
    """Save a character for the next video: a new one, or a change to one already saved."""
    everyone = _all()
    new = Mine(**{**member.model_dump(exclude={"id", "hidden"}), "saved": ""}, **({"id": char_id} if char_id else {}))
    at = next((n for n, m in enumerate(everyone) if m.id == char_id), None) if char_id else None
    if char_id and at is None:
        raise KeyError(char_id)
    if at is None:
        everyone.append(new)
    else:
        everyone[at] = new
    _write(everyone)
    return next(m for m in mine() if m["id"] == new.id)


def remove(char_id: str, hidden: bool = True) -> None:
    everyone = _all()
    found = next((m for m in everyone if m.id == char_id), None)
    if found is None:
        raise KeyError(char_id)
    found.hidden = hidden
    _write(everyone)


def _write(everyone: list[Mine]) -> None:
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps([m.model_dump() for m in everyone], ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)
