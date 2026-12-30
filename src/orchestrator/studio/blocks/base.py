"""What every block gets and gives back.

A block is one reusable piece of a 9:16 edit with its own markup, CSS and GSAP tweens:
- a *frame* block owns a whole line (where the speaker sits, what fills the frame);
- a *hit* block is a short effect fired on one spoken word, on top of the line's frame.
Timing hooks: a frame runs from the line's start (`in`) to its end (`out`); a hit lands on its word (`hit`).
"""
from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass, field
from typing import Optional

from orchestrator.studio.schemas import Asset, Line, Scene, Word

WIDTH, HEIGHT = 1080, 1920
# Text stays inside this box: clear of the platform buttons (right), the top bar and the caption band.
SAFE = {"left": 120, "right": 780, "top": 300, "bottom": 1000}

_NUM = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*((?:[kKmMbB%x×](?![A-Za-z]))?)")  # "8 more" is 8, not 8 m(illion)


def esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def js(obj) -> str:
    return json.dumps(obj)


def late(code: str) -> str:
    """A fromTo that starts after 0 must not paint its "from" state at load (it would hide other lines)."""
    return code.replace("}, {", "}, {immediateRender: false, ", 1)


def enter(out: "Out", sel: str, start: str, end: str, at: float) -> None:
    """An entrance that holds its start state until it plays, so nothing shows before its moment.

    The start state is set outside the timeline (a set at 0 inside it does not render at frame 0). In the
    opening quarter second there is no entrance at all: the first frame is the thumbnail, so it starts built.
    """
    if at <= 0.25:
        return
    out.tweens.append(f'gsap.set("{sel}", {{{start}}});')
    out.tweens.append(f'tl.fromTo("{sel}", {{{start}}}, {{{end}, immediateRender: false}}, {at:.3f});')


def plays(asset: Asset, start: float, dur: float) -> list[tuple[float, float, float]]:
    """(when, how long, from where in the clip): a clip too short for its line starts again, so it never runs out."""
    full = asset.duration or asset.begin + dur
    begin = round(asset.begin, 3) if full - asset.begin > 0.3 else 0.0
    out, at = [], start
    while start + dur - at > 0.05 and len(out) < 40:
        secs = min(full - begin, start + dur - at)
        out.append((round(at, 3), round(secs, 3), begin))
        at += secs
    return out or [(start, dur, begin)]


def media_el(asset: Asset, start: float, dur: float, cls: str, el_id: str, extra: str = "") -> str:
    style = f' style="{extra}"' if extra else ""
    common = f'id="{el_id}" class="clip {cls}" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="3"'
    if asset.kind == "video":
        return "".join(f'<video id="{el_id}{f"r{n}" if n else ""}" class="clip {cls}" data-start="{at:.3f}" data-duration="{secs:.3f}" '
                       f'data-track-index="3" data-media-start="{begin:g}"{style} src="{esc(asset.path)}" muted playsinline></video>'
                       for n, (at, secs, begin) in enumerate(plays(asset, start, dur)))
    return f'<img {common}{style} src="{esc(asset.path)}" alt="" />'


def numbers(text: str) -> list[tuple[float, str, str]]:
    """Numbers in a piece of text: (value, as written, suffix). "48K" -> (48000, "48K", "K")."""
    out = []
    for m in _NUM.finditer(text or ""):
        raw, suffix = m.group(1), m.group(2)
        try:
            value = float(raw.replace(",", ""))
        except ValueError:
            continue
        value *= {"k": 1e3, "m": 1e6, "b": 1e9}.get(suffix.lower(), 1)
        out.append((value, m.group(0).strip().rstrip(".,"), suffix))
    return out


@dataclass
class Ctx:
    """One line as a block sees it (all times are output seconds)."""
    oid: str
    ls: float
    le: float
    line: Line
    card: Optional[Scene]
    inner: str  # the card's markup, "" without a card
    has_face: bool
    broll: Optional[Asset]
    media: list[Asset]  # every visual for the line: its B-roll first, then line.media
    motion: str
    words: list[Word]
    word_times: dict[int, tuple[float, float]]

    @property
    def dur(self) -> float:
        return self.le - self.ls

    @property
    def out_at(self) -> float:
        return max(self.le - 0.3, self.ls + 0.2)

    def text(self) -> str:
        return " ".join(self.words[i].text for i in range(self.line.first, self.line.last + 1)
                        if i in self.word_times)

    def items(self, most: int = 4) -> list[str]:
        """The card's list, else the spoken line in short phrases."""
        if self.card is not None and self.card.items:
            return [i for i in self.card.items if i.strip()][:most]
        parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", self.text()) if p.strip()]
        if len(parts) < 2:  # one sentence: its clauses, and an opening "First," or "Yes," stays with what follows
            parts = [p.strip() for p in re.split(r"(?<=[,;:])\s+", self.text()) if p.strip()]
            if len(parts) > 1 and len(parts[0].split()) == 1:
                parts[:2] = [f"{parts[0]} {parts[1]}"]
        if len(parts) < 2:
            words = self.text().split()
            size = max(3, (len(words) + 2) // 3)
            parts = [" ".join(words[i:i + size]) for i in range(0, len(words), size)]
        return parts[:most]


@dataclass
class Out:
    under: list[str] = field(default_factory=list)  # below the speaker
    over: list[str] = field(default_factory=list)  # above the speaker, below captions
    tweens: list[str] = field(default_factory=list)
    sfx: list[tuple[str, float]] = field(default_factory=list)  # (whoosh|pop|tick|riser, at)


class Block:
    id = ""
    name = ""
    kind = "frame"  # frame | hit
    hint = ""  # one line for the creator
    needs = ""  # what it needs to look right, in plain words
    credit = "Elio"
    css = ""
    # frame blocks
    cam = "full"  # where the speaker sits: full | split | pip
    faceless = False  # works without a speaker on camera
    uses_card = False  # shows the line's card text
    animates_card = False  # the shared kicker/words/stat/list entrances apply
    camera_moves = False  # push / pull / punch apply to the speaker
    # hit blocks
    length = 1.0  # seconds on screen
    on_frames = ("face", "broll")  # frames it may sit on (rule-based planner)

    def usable(self, ctx: Ctx) -> bool:
        return True

    def render(self, ctx: Ctx, out: Out) -> None:  # frame blocks
        raise NotImplementedError

    def fire(self, ctx: Ctx, out: Out, *, hid: str, at: float, until: float, text: str) -> None:  # hit blocks
        raise NotImplementedError

    def public(self) -> dict:
        item = {"id": self.id, "name": self.name, "kind": self.kind, "hint": self.hint, "needs": self.needs,
                "credit": self.credit}
        if self.kind == "frame":
            item.update(faceless=self.faceless, uses_card=self.uses_card, camera_moves=self.camera_moves,
                        cam=self.cam)
        else:
            item.update(length=self.length)
        return item
