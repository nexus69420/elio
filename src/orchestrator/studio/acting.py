"""What an animated scene is built from: the script as timed beats, the same for a prompt, a script or a recording.

A beat is one shot's worth of speech. Worlds (worlds2d.py, worlds3d.py) turn beats into a page:

    build(world_id: str, beats: list[Beat], total: float, *, accent: str = "", captions: bool = True) -> Page
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Beat:
    start: float
    end: float
    words: list[tuple[str, float, float]]  # (word, start, end) in seconds of the finished video
    speaker: int = 0  # who says it, in order of first appearance (0, 1, 2)
    name: str = ""  # that speaker's name, if the script gave one
    kind: str = "point"  # hook | point | list | stat | cta
    headline: str = ""
    highlight: str = ""  # the word in the headline that matters most
    items: list[str] = field(default_factory=list)
    stat: str = ""  # "48M", "3x"
    kicker: str = ""
    image: str = ""  # a creator's photo or clip for this beat: path relative to the page
    image_kind: str = ""  # image | video
    image_start: float = 0.0  # where in the clip it starts
    image_secs: float = 0.0  # how long the clip is
    mood: str = ""  # the creator's choice (schemas.MOODS); empty = read from the words

    @property
    def text(self) -> str:
        return " ".join(w[0] for w in self.words)

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass
class Page:
    """The parts of a HyperFrames page a world fills in; the caller adds sound, fonts and the preview player."""
    css: str = ""
    body: str = ""  # goes inside #root
    head: str = ""  # script tags (libraries)
    script: str = ""  # runs after `const tl = gsap.timeline({paused: true})` exists; adds tweens to tl
    fonts: list[str] = field(default_factory=list)  # macOS font faces to declare


_SPEAKER = re.compile(r"^\s*([A-Z\u0900-\u097F][\w\u0900-\u097F .']{0,18}?)\s*:\s+(.+)$")


def parse_script(text: str) -> list[tuple[int, str, str]]:
    """A creator's own script as (speaker, name, sentence). "Asha: Hi there." lines make a conversation."""
    names: list[str] = []
    out: list[tuple[int, str, str]] = []
    for row in (r.strip() for r in text.splitlines()):
        if not row:
            continue
        found = _SPEAKER.match(row)
        name = found[1].strip() if found else ""
        if name and name not in names:
            names.append(name)
        said = found[2] if found else row
        for sentence in re.split(r"(?<=[.!?।…])\s+", said):
            if sentence.strip():
                out.append((names.index(name) if name else 0, name, sentence.strip()))
    return out
