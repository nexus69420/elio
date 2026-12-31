"""Names the creator corrected once ("Gopeisa" is GoPaisa), written right in every later upload."""
from __future__ import annotations

import unicodedata

import redis

from orchestrator import config

REDIS_KEY = "orchestrator:spellings"
MOST = 300


def _r() -> redis.Redis:
    return redis.Redis.from_url(config.settings.redis_url, decode_responses=True)


def _split(text: str) -> tuple[str, str, str]:
    """The punctuation before a word, the word, and the punctuation after it."""
    inside = [i for i, c in enumerate(text) if unicodedata.category(c)[0] in "LNM"]
    return (text[:inside[0]], text[inside[0]:inside[-1] + 1], text[inside[-1] + 1:]) if inside else ("", text, "")


def _key(text: str) -> str:
    return unicodedata.normalize("NFC", _split(text.strip())[1]).lower()


def remembered() -> dict[str, str]:
    """What is heard, in lower case, and how to write it."""
    return dict(sorted(_r().hgetall(REDIS_KEY).items()))


def remember(was: str, now: str) -> dict[str, str]:
    was, now = _key(was), _split(" ".join(now.split()))[1][:60]
    known = remembered()
    if not was or not now:
        raise ValueError("Both spellings are needed")
    if was not in known and len(known) >= MOST:
        raise ValueError(f"Elio remembers up to {MOST} words. Remove one first.")
    # Corrected twice: what led to the first correction now leads to the second.
    _r().hset(REDIS_KEY, mapping={**{k: now for k, v in known.items() if _key(v) == was}, was: now})
    return remembered()


def forget(was: str) -> dict[str, str]:
    _r().hdel(REDIS_KEY, was)
    return remembered()


def correct(words: list) -> None:
    """Write remembered names right in a new recording. Only how words are written changes."""
    try:
        known = remembered()
    except redis.RedisError:  # a spelling is never worth losing an upload
        return
    for w in words:
        if now := known.get(_key(w.text)):
            before, _, after = _split(w.text)
            w.text = before + now + after
