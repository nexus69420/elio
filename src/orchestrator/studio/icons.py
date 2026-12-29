"""Line icons picked by what is being said, so graphics fit the words even without an AI model.

Drawings from Lucide (https://lucide.dev, ISC licence, parts from Feather, MIT); see catalog/CREDITS.md.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def _load() -> tuple[dict[str, str], dict[str, str]]:
    data = json.loads(Path(__file__).with_name("icons.json").read_text())
    by_word: dict[str, str] = {}
    for name, icon in data.items():
        for word in icon["words"]:
            by_word.setdefault(word, name)
    return {name: icon["svg"] for name, icon in data.items()}, by_word


def find(word: str) -> str:
    """The icon for a word ("" if none). Handles plurals and common endings."""
    _, by_word = _load()
    bare = re.sub(r"[^\w]", "", word.lower())
    for form in (bare, bare.removesuffix("s"), bare.removesuffix("es"), bare.removesuffix("ed"), bare.removesuffix("ing"), bare + "s"):
        if len(form) > 1 and form in by_word:
            return by_word[form]
    return ""


def find_all(words: list[str], most: int = 3) -> list[tuple[int, str]]:
    """(position, icon) for the words that have one, no icon twice."""
    out: list[tuple[int, str]] = []
    for n, word in enumerate(words):
        name = find(word)
        if name and name not in [i for _, i in out]:
            out.append((n, name))
    return out[:most]


def svg(name: str, size: int, stroke: float = 2, cls: str = "ico", extra: str = "") -> str:
    """The icon in the current text colour. Every line has pathLength 1, so a dash of 1 draws it on."""
    drawing = _load()[0].get(name, "")
    return (f'<svg class="{cls}" {extra} width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">{drawing}</svg>')
