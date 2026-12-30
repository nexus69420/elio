"""Animated formats without characters: type, diagrams and a conversation, drawn in code from the script.

Same contract as worlds2d.py, whose reading of the script (stressed words, icons, captions, moods) is reused here.
Python cuts the beats into cards, stations or messages; world2d_js/ draws each as a pure function of the time.
"""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Any

from orchestrator.studio import icons
from orchestrator.studio.acting import Beat, Page
from orchestrator.studio.worlds2d import _GOOD, _bare, _icon, _media, _page, _weight, plan

FACES = {  # single cuts, so nothing is ever a synthetic bold; Devanagari falls back to the matching weight
    "hard": "'Helvetica Neue Condensed Black', 'Kohinoor Devanagari Bold', sans-serif",
    "thin": "'Helvetica Neue Light', 'Kohinoor Devanagari Light', sans-serif",
    "heavy": "'Avenir Next Heavy', 'Kohinoor Devanagari Bold', sans-serif",
    "bold": "'Avenir Next Bold', 'Kohinoor Devanagari Semibold', sans-serif",
    "text": "'Avenir Next Demi Bold', 'Kohinoor Devanagari Medium', sans-serif",
}

WORLDS: dict[str, dict[str, Any]] = {
    "big-type": {
        "name": "Big Type", "tagline": "Your words are the picture", "group": "motion", "speakers": 1,
        "fits": ["hooks", "opinions", "motivation"],
        "description": "Every word lands as it is spoken: stacked, stretched, turned on its side, pushed out by the next one. "
                       "Numbers fill the frame and the colour cuts on the beat.",
        "sample_prompt": "Nobody is coming to save your morning. You wake up and pick up the phone. That is 90 minutes, gone. "
                         "So try one rule. No screen before sunlight. Open the window, drink water, stand outside. "
                         "It feels slow. It feels boring. That is the point. Boring mornings build loud days. "
                         "Do it for 7 days. Then tell me you want the old morning back.",
        "bg": "#ff4a1c", "accent": "#ff4a1c", "js": ["motion.js", "bigtype.js"], "font": FACES["hard"], "cuts": ["hard", "thin"]},
    "clear-explainer": {
        "name": "Clear Explainer", "tagline": "One line draws the whole idea", "group": "motion", "speakers": 1,
        "fits": ["how-to", "facts", "money", "science"],
        "description": "A single line travels across one big canvas and becomes what you are saying: a counter, a checklist, "
                       "a diagram, a comparison, or a frame around your own photo.",
        "sample_prompt": "Why does your phone battery die so fast? About 40% of the drain is just the screen. "
                         "The rest is three things: location, background apps and weak signal. When the signal is weak, "
                         "your phone shouts to reach the tower. So use flight mode, not low power mode, on the train. "
                         "Lower the brightness. Check the apps list once a week. You can get 2 extra hours a day. "
                         "Try it before you buy a new phone.",
        "bg": "#e3ebf1", "accent": "#1f55ff", "js": ["motion.js", "explainer.js"], "font": FACES["bold"], "cuts": ["heavy", "bold", "text"]},
    "chat-story": {
        "name": "Chat Story", "tagline": "A story told in messages", "group": "motion", "speakers": 3,
        "fits": ["stories", "dialogue", "comedy"],
        "description": "A conversation unfolds on a messaging screen: someone types, a message lands as it is read out, "
                       "a reaction pops up. One speaker becomes a thread of notes to self.",
        "sample_prompt": "Maya: Are you awake?\nSam: It is 2 in the morning. Of course I am awake.\n"
                         "Maya: I found the old letter from grandma.\nSam: The one she told us never to open?\n"
                         "Maya: Yes. I opened it.\nSam: Maya! What does it say?\n"
                         "Maya: It is a recipe. For her mango pickle.\nSam: That is the big family secret?\n"
                         "Maya: There is one more line. Do not tell Sam, he will sell it.\n"
                         "Sam: Honestly, she knew me well.\nMaya: Come over on Sunday. We are making 12 jars.",
        "bg": "#0f4b4a", "accent": "#ffc83d", "js": ["motion.js", "chat.js"], "still": 0.42, "font": FACES["text"], "cuts": ["heavy", "bold", "text"]},
}

_STOP = re.compile(r"[.!?।…]+[\"'”’)]*$")
_PAUSE = re.compile(r"[,;:—–]$")
_SAD = re.compile(r"\b(sad|sorry|cry|cried|crying|died|lost|broke|broken|hurt|miss|alone|dukh|toot|kho|gir)\b|दुख|टूट|खो गय|रोया|रोई|माफ़|गिर गय", re.I)
_FUNNY = re.compile(r"\b(ha+ha\w*|lol|joke|funny|kidding|mazaak)\b|हाहा|मज़ाक", re.I)
_NOT = frozenset("no not never stop dont without cannot cant quit avoid nahi nahin mat bina नहीं मत बिना ना".split())
_UNSTRUCK = _NOT | frozenset("only just until before after be is are".split())


def _strip(word: str) -> str:
    return word.strip(".,!?;:।…\"“”()")


def _cuts(words: list[tuple[str, float, float]], most: int, longest: float, comma: int = 3) -> list[tuple[int, int]]:
    """Spans of up to `most` words and about `longest` seconds, ended where the speaker would breathe."""
    spans, a = [], 0
    for i, (word, _, end) in enumerate(words):
        n = i - a + 1
        left = len(words) - i - 1
        full = n >= most or end - words[a][1] >= longest
        breath = _STOP.search(word) or (_PAUSE.search(word) and n >= comma)
        if left == 0 or (breath and (left > 1 or _STOP.search(word))) or (full and left > 1):
            spans.append((a, i + 1))
            a = i + 1
    return spans


def type_cards(beats: list[Beat], data: dict[str, Any]) -> list[dict[str, Any]]:
    """Big Type: a card is a phrase. Every word gets a size class: 2 leads, 1 carries, 0 is a small word."""
    cards: list[dict[str, Any]] = []
    base = 0
    for n, beat in enumerate(beats):
        for a, b in _cuts(beat.words, 7, 2.3):
            part = beat.words[a:b]
            weights = [_weight(w[0]) for w in part]
            if any(w and _bare(x[0]) not in _NOT for w, x in zip(weights, part)):  # what is refused leads, not the "never"
                weights = [1.0 if _bare(x[0]) in _NOT else w for w, x in zip(weights, part)]
            if not any(weights):  # only small words: the longest leads
                weights = [len(_bare(w[0])) / 10 for w in part]
            best = max(range(len(part)), key=lambda i: weights[i])
            size = [0 if not w else 1 for w in weights]
            for i in sorted(range(len(part)), key=lambda i: -weights[i])[:max(1, len(part) // 3)]:
                size[i] = 2 if weights[i] >= 4 else size[i]
            size[best] = 2
            number = next((i for i, w in enumerate(part) if re.search(r"\d", w[0]) and len(_strip(w[0])) <= 7), -1)
            struck = -1
            no = next((i for i, w in enumerate(part) if _bare(w[0]) in _NOT), -1)
            if no >= 0 and best != no and _bare(part[best][0]) not in _UNSTRUCK and number < 0:
                struck = best
            cards.append({"w0": base + a, "w1": base + b, "beat": n, "size": size, "key": best, "num": number, "strike": struck,
                          "a": round(part[0][1], 3), "list": len(beat.items) > 1, "image": bool(beat.image), "ask": part[-1][0].endswith("?")})
        base += len(beat.words)
    return _close(cards, data["total"])


def _close(units: list[dict[str, Any]], total: float) -> list[dict[str, Any]]:
    """Every moment belongs to a unit: each one lasts until the next begins."""
    units[0]["a"] = 0.0
    for one, two in zip(units, units[1:]):
        one["b"] = two["a"]
    units[-1]["b"] = round(total, 3)
    return units


_SIDES = [  # (pattern, which side is the one to choose: 1 = second, 0 = first, -1 = neither)
    (re.compile(r"(?P<a>[^,.;:]+?),? instead of (?P<b>[^,.;:?!]+)", re.I), 0),
    (re.compile(r"(?P<a>[^,.;:]+?), not (?P<b>[^,.;:?!]+)", re.I), 0),
    (re.compile(r"(?P<a>[^,.;:]+?),? nahi?n?,? balki (?P<b>[^,.;:?!।]+)", re.I), 1),
    (re.compile(r"(?P<a>[^,.;:]+?),? नहीं,? बल्कि (?P<b>[^,.;:?!।]+)"), 1),
    (re.compile(r"\bnot (?P<a>[^,.;:]+?),? but (?P<b>[^,.;:?!]+)", re.I), 1),
    (re.compile(r"(?P<a>[^,.;:]+?) (?:vs\.?|versus) (?P<b>[^,.;:?!]+)", re.I), -1),
    (re.compile(r"\bfrom (?P<a>[^,.;:]+?) to (?P<b>[^,.;:?!]+)", re.I), -1),
]


def sides(words: list[tuple[str, float, float]]) -> dict[str, Any] | None:
    """Two things the sentence itself sets against each other ("the kitchen, not your bed"), at most four words each."""
    text = " ".join(w[0] for w in words)
    for pattern, good in _SIDES:
        found = pattern.search(text)
        if not found:
            continue
        out = []
        for name in ("a", "b"):
            said = found[name].split()
            first = len(text[:found.start(name)].split())
            if name == "a":
                while len(said) > 1 and (len(said) > 4 or not _weight(said[0])):
                    said, first = said[1:], first + 1
            else:
                while len(said) > 1 and not _weight(said[0]):
                    said, first = said[1:], first + 1
                said = said[:4]
                while len(said) > 1 and not _weight(said[-1]):
                    said = said[:-1]
            if not any(_weight(w) for w in said):
                break
            out.append({"t": _strip(" ".join(said)), "i": next((i for i in map(_icon, said) if i), ""), "at": round(words[first][1], 3)})
        if len(out) == 2 and len(" ".join(o["t"] for o in out)) < 60:
            return {"l": out[0], "r": out[1], "good": good}
    return None


def _figure(word: str) -> dict[str, Any] | None:
    """A spoken number taken apart: prefix, digits, suffix. Never rounded, never completed."""
    found = re.fullmatch(r"([^\w\s]*)(\d[\d,]*)((?:\.\d+)?)(.{0,8})", _strip(word))
    if not found:
        return None
    return {"pre": found[1], "n": int(found[2].replace(",", "")), "dec": found[3], "post": found[4], "t": _strip(word)}


def _label(words: list[str]) -> str:
    """What a figure counts, in the script's own words: "of the drain", "extra hours". Nothing across a pause."""
    after: list[str] = []
    for before, word in zip(words, words[1:]):
        if _STOP.search(before) or _PAUSE.search(before) or re.search(r"\d", word):
            break
        after.append(_strip(word))
    end = next((i for i, w in enumerate(after) if _icon(w) and _weight(w)), next((i for i, w in enumerate(after) if _weight(w)), -1))
    return " ".join(after[:end + 1])


def stations(beats: list[Beat], data: dict[str, Any]) -> list[dict[str, Any]]:
    """Clear Explainer: what each stretch of speech is drawn as."""
    units: list[dict[str, Any]] = []
    used = set(data["icons"])
    base = 0
    for n, beat in enumerate(beats):
        listed = data["beats"][n]["items"]
        whole = beat.duration < 9 and bool(len(listed) > 1 or beat.image or sides(beat.words))
        spans = [(0, len(beat.words))] if whole else _cuts(beat.words, 12, 3.4)
        for a, b in spans:
            part = beat.words[a:b]
            weights = [_weight(w[0]) for w in part]
            key = max(range(len(part)), key=lambda i: weights[i])
            seen: list[dict[str, Any]] = []
            for i, w in enumerate(part):
                name = _icon(w[0])
                if name and weights[i] and name not in [s["i"] for s in seen]:
                    seen.append({"i": name, "t": _strip(w[0]), "at": round(w[1], 3)})
            number = next((i for i, w in enumerate(part) if _figure(w[0])), None)
            pair = sides(part)
            unit: dict[str, Any] = {"w0": base + a, "w1": base + b, "beat": n, "a": round(part[0][1], 3), "icons": seen[:3],
                                    "key": _strip(part[key][0]), "at": round(part[key][1], 3), "ask": part[-1][0].endswith("?")}
            if beat.image:
                show = "photo"
            elif len(listed) > 1 and whole:
                show = "list"
                lead = beat.headline if beat.headline and _bare(beat.headline) != _bare(" ".join(beat.items)) else ""
                unit.update(items=listed, head="" if any(_bare(i) in _bare(lead) for i in beat.items) else lead)
            elif number is not None:
                show = "stat"
                unit.update(fig=_figure(part[number][0]), at=round(part[number][1], 3), label=_label([w[0] for w in part[number:number + 4]]))
                unit["unit"] = next((i for i in map(_icon, reversed(unit["label"].split())) if i), "")
                used |= {unit["unit"]} - {""}
            elif pair:
                show = "versus"
                unit.update(pair=pair)
            elif len(seen) > 1:
                show = "diagram"
            elif seen:
                show = "icon"
            else:
                show = "word"
            unit["show"] = show
            # the phrase around the key word, for stations that set type: whole words only, no small words left hanging
            lo, hi = max(0, key - 2), min(len(part), key + 2)
            while lo < key and not weights[lo]:
                lo += 1
            while hi - 1 > key and not weights[hi - 1]:
                hi -= 1
            for i in range(lo, key):
                if _STOP.search(part[i][0]) or _PAUSE.search(part[i][0]):
                    lo = i + 1
            for i in range(key, hi):
                if _STOP.search(part[i][0]) or _PAUSE.search(part[i][0]):
                    hi = i + 1
                    break
            unit["all"] = [[_strip(w[0]), round(w[1], 3), False] for w in part] if len(part) < 10 else []
            unit["phrase"] = [[_strip(w[0]), round(w[1], 3), i + lo == key] for i, w in enumerate(part[lo:hi])]
            unit["all"] = unit["all"] or unit["phrase"]
            used |= {s["i"] for s in seen} | {i["i"] for i in listed if i["i"]}
            if pair:
                used |= {p["i"] for p in (pair["l"], pair["r"]) if p["i"]}
            units.append(unit)
        base += len(beat.words)
    _more_icons(data, used)
    return _close(units, data["total"])


def _more_icons(data: dict[str, Any], used: set[str]) -> None:
    for name in sorted(used):
        data["icons"].setdefault(name, re.sub(r"^<svg[^>]*>|</svg>$", "", icons.svg(name, 24)))


def messages(beats: list[Beat], data: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    """Chat Story: one message per sentence, long ones sent in parts the way people do."""
    out: list[dict[str, Any]] = []
    names: dict[int, str] = {}
    base = 0
    last_react = -9
    for n, beat in enumerate(beats):
        who = max(0, min(beat.speaker, 2))
        names[who] = names.get(who, "") or beat.name
        for a, b in _cuts(beat.words, 14, 6.0, comma=8):
            part = beat.words[a:b]
            text = " ".join(w[0] for w in part)
            react = ""
            if re.search(r"\d", text):
                react = "wow"
            elif _SAD.search(text):
                react = "sad"
            elif _FUNNY.search(text):
                react = "laugh"
            elif _GOOD.search(text):
                react = "heart"
            elif text.endswith("!"):
                react = "wow"
            if len(out) - last_react < 3:  # now and then, never on every line
                react = ""
            if react:
                last_react = len(out)
            weights = [_weight(w[0]) for w in part]
            key = max(range(len(part)), key=lambda i: weights[i])
            out.append({"w0": base + a, "w1": base + b, "beat": n, "sp": who, "a": round(part[0][1], 3), "react": react,
                        "said": round(part[-1][2], 3), "key": base + a + key if weights[key] > 5 else -1, "photo": bool(beat.image) and a == 0})
        base += len(beat.words)
    count = max(names) + 1
    if count == 1:  # nobody else is there to react
        for m in out:
            m["react"] = ""
    return _close(out, data["total"]), [names.get(i, "") for i in range(count)]


def _with_list(beat: Beat) -> Beat:
    """Lists the cards miss because the last item is joined in Hindi or Hinglish ("chai, kitaab aur neend")."""
    from orchestrator.studio.edit import spoken_list

    if beat.items or not re.search(r"[,:]", beat.text):
        return beat
    lead, items = spoken_list(re.sub(r"\s(?:और|या|aur)\s", " and ", beat.text.rstrip("।")))
    return replace(beat, items=[i.strip("।") for i in items], headline=lead) if items and lead else beat


def build(world_id: str, beats: list[Beat], total: float, *, accent: str = "", captions: bool = True) -> Page:
    world = WORLDS[world_id]
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", accent or ""):
        accent = world["accent"]
    beats = [_with_list(b) for b in beats]
    data = plan(beats, total)
    said = [b for b in beats if b.words]
    data.update(accent=accent, captions=captions, font=world["font"], world=world_id, faces={k: FACES[k] for k in world["cuts"]})
    if world_id == "big-type":
        data["cards"] = type_cards(said, data)
    elif world_id == "clear-explainer":
        data["units"] = stations(said, data)
    else:
        data["msgs"], data["names"] = messages(said, data)
    media = _media(beats, total)
    if world_id == "chat-story":  # a picture stays in the thread after its line, so it lasts to the end on a track of its own
        for n, beat in enumerate(said):
            if beat.image and beat.image_kind != "video":
                start = 0.0 if n == 0 else beat.start
                media = re.sub(rf'(id="w2m{n}" [^>]*?data-start="[\d.]+" data-duration=")[\d.]+(" data-track-index=")\d+', rf"\g<1>{max(total - start, 0.1):.3f}\g<2>{30 + n}", media)
    names = re.findall(r"'([^']+)'", " ".join(data["faces"].values()))
    return _page(data, world["js"], world["bg"], list(dict.fromkeys(names)), media)
