"""The editor's brain: cuts, the output timeline, storyboard lines, the Director and the Editor agents.

Everything here works on the `Edit` model only, so the UI, the agents and the MCP server all change the
same thing and the composition is rebuilt from it.
"""
from __future__ import annotations

import asyncio
import math
import json
import re
from difflib import SequenceMatcher
from dataclasses import dataclass, field
from typing import Optional

from orchestrator.llm import client as llm_mod
from orchestrator.studio.schemas import (CAMERAS, CAPTION_PRESETS, CLASSIC_LAYOUTS, FACELESS_LAYOUTS, GRADES, HITS, LAYOUTS, MOODS, Asset,
                                         Edit, Hit, Line, Scene,
                                         SceneTiming, Storyboard, Word)

FILLERS = {"um", "umm", "uh", "uhh", "uhm", "erm", "er", "ah", "hmm", "mm", "mhm"}
PAD_IN, PAD_OUT = 0.06, 0.14  # breathing room around kept speech (seconds)
SENTENCE_END = (".", "?", "!", "…", "।")


def _bare(text: str) -> str:
    return re.sub(r"[^\w']", "", text.lower())


def mark_fillers(words: list[Word]) -> list[Word]:
    for w in words:
        w.filler = _bare(w.text) in FILLERS
    return words


def is_kept(edit: Edit, w: Word) -> bool:
    return not w.cut and not (w.filler and edit.cut_fillers)


# ------------------------------------------------------------------ timeline

@dataclass
class Segment:
    media_start: float  # where this piece starts in the source file
    start: float  # where it starts in the edited video
    duration: float


@dataclass
class Timeline:
    segments: list[Segment] = field(default_factory=list)
    word_times: dict[int, tuple[float, float]] = field(default_factory=dict)  # kept word -> output (start, end)
    line_spans: list[Optional[tuple[float, float]]] = field(default_factory=list)  # per edit.lines
    total: float = 0.0


def turn(before: float, start: float) -> float:
    """When a filmed take goes to the next speaker: a whole frame, just ahead of their first word and never over the last one's."""
    return max(math.floor((start - PAD_IN) * 30), math.ceil(before * 30)) / 30


def meet_turns(edit: Edit, tl: Timeline) -> None:
    """Start each new speaker's line on the very frame the take goes to them, or the last speaker shows in the new framing."""
    shown = [n for n, span in enumerate(tl.line_spans) if span]
    for p, n in zip(shown, shown[1:]):
        a, b = edit.lines[p], edit.lines[n]
        if (a.card.speaker if a.card else 0) == (b.card.speaker if b.card else 0):
            continue
        start, end = tl.line_spans[n]
        seg = max((s for s in tl.segments if s.start <= start + 0.001), key=lambda s: s.start)
        if start - seg.start < 0.002:
            continue  # the footage is cut here too
        at = turn(edit.words[b.first - 1].end, edit.words[b.first].start) - seg.media_start + seg.start
        at = round(math.ceil(at * 30 - 0.02) / 30 - 0.001, 3)  # a hair early, so rounding never makes it miss its frame
        if seg.start < at < end - 0.1 and at > tl.line_spans[p][0] + 0.1:
            tl.line_spans[p], tl.line_spans[n] = (tl.line_spans[p][0], at), (at, end)


def build_timeline(edit: Edit, source_duration: float) -> Timeline:
    """Turn word cuts and pause removal into the list of source pieces to play back to back."""
    words = edit.words
    kept = [i for i, w in enumerate(words) if is_kept(edit, w)]
    tl = Timeline()
    if not kept:
        return tl
    groups: list[list[int]] = []
    for i in kept:
        if groups:
            prev = groups[-1][-1]
            contiguous = i == prev + 1
            if contiguous and words[i].start - words[prev].end <= edit.max_pause:
                groups[-1].append(i)
                continue
        groups.append([i])

    out, last_media_end = 0.0, 0.0
    seg_first: dict[int, float] = {}
    for group in groups:
        a, b = group[0], group[-1]
        lo = words[a - 1].end if a > 0 else 0.0  # never let a cut word's sound leak in
        hi = words[b + 1].start if b + 1 < len(words) else source_duration
        m0 = max(words[a].start - PAD_IN, lo, last_media_end, 0.0)
        m1 = min(words[b].end + PAD_OUT, max(hi, words[b].end), source_duration or words[b].end + PAD_OUT)
        if m1 - m0 < 0.05:
            continue
        seg = Segment(media_start=round(m0, 3), start=round(out, 3), duration=round(m1 - m0, 3))
        tl.segments.append(seg)
        seg_first[a] = seg.start
        for i in group:
            tl.word_times[i] = (round(out + words[i].start - m0, 3), round(out + min(words[i].end, m1) - m0, 3))
        out += m1 - m0
        last_media_end = m1
    tl.total = round(out, 3)

    starts: list[Optional[float]] = []
    for line in edit.lines:
        idx = [i for i in range(line.first, line.last + 1) if i in tl.word_times]
        if not idx:
            starts.append(None)
            continue
        first = idx[0]
        starts.append(seg_first.get(first, max(tl.word_times[first][0] - 0.05, 0.0)))
    real = [s for s in starts if s is not None]
    if real:
        starts[starts.index(real[0])] = 0.0  # the first visible line opens the video
    for n, s in enumerate(starts):
        if s is None:
            tl.line_spans.append(None)
            continue
        nxt = next((x for x in starts[n + 1:] if x is not None), tl.total)
        tl.line_spans.append((round(s, 3), round(max(nxt, s + 0.1), 3)) if nxt > s else None)
    return tl


# ------------------------------------------------------------------ lines (storyboard)

def split_lines(words: list[Word], max_words: int = 12, min_words: int = 3,
                min_secs: float = 1.8) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    start = 0
    for i, w in enumerate(words):
        n = i - start + 1
        pause = i + 1 < len(words) and words[i + 1].start - w.end > 0.6
        sentence = w.text.endswith(SENTENCE_END)
        comma = w.text.endswith((",", ";", ":")) and n >= min(7, max_words)
        if ((sentence or pause or comma) and n >= min_words) or n >= max_words:
            spans.append((start, i))
            start = i + 1
    if start < len(words):
        if spans and len(words) - start < min_words:
            spans[-1] = (spans[-1][0], len(words) - 1)
        else:
            spans.append((start, len(words) - 1))
    # a line needs time to read its card: a line under ~1.8 s (the style's minimum) takes in what follows.
    # Only a line that is still short grows, so a run of short sentences becomes several lines, not one.
    merged: list[tuple[int, int]] = []
    for a, b in spans:
        if merged and words[merged[-1][1]].end - words[merged[-1][0]].start < min_secs:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    if len(merged) > 1 and words[merged[-1][1]].end - words[merged[-1][0]].start < min_secs + 0.4:
        last = merged.pop()
        merged[-1] = (merged[-1][0], last[1])
    return merged


def line_text(words: list[Word], line: Line) -> str:
    return " ".join(w.text for w in words[line.first:line.last + 1])


_NUMBER = re.compile(r"(?<![\w.])(\d[\d,.]*\s?(?:%|x|k|m|lakh|crore)?)(?!\w)", re.I)


def spoken_list(text: str) -> tuple[str, list[str]]:
    """'Three things changed: hooks, pace and proof.' -> ('Three things changed', ['hooks', 'pace', 'proof']).

    Three or four short items joined by commas (and a final "and"/"or"); ("", []) when it is not a list.
    """
    lead, _, rest = text.rpartition(":") if ":" in text else ("", "", text)
    if not lead and not re.search(r",[^,]*\s(?:and|or)\s[^,]*$", rest):
        return "", []  # without a lead-in it needs the closing "..., x and y" of a real list
    parts = [p.strip(" .!?;\"'") for p in re.split(r",\s*(?:and\s+|or\s+)?|\s+(?:and|or)\s+", rest) if p.strip(" .!?;")]
    if parts and not lead and parts[0].lower() in ("first", "then", "next", "now", "so", "finally", "yes", "no"):
        return "", []  # "First, crush the ginger and the cardamom" is one step, not a list
    if 3 <= len(parts) <= 4 and all(1 <= len(p.split()) <= 4 for p in parts):
        return lead.strip(), parts
    return "", []


DANGLING = frozenset("a an and are as at be but by for from if in into is it its my no not of on or our so than that "
                     "the their then to was were when which while who with you your ek ka ke ki ko mein par se aur ne".split())


def headline_words(text: str, most: int = 9) -> list[str]:
    """The words a card shows: one whole thought, never cut in the middle of a phrase.

    It stays inside the line's first real sentence. A longer one ends at a clause break if there is one,
    otherwise after `most` words, minus any word left hanging ("before you write a" -> "before you write").
    """
    sentence = next((s for s in re.split(r"(?<=[.!?])\s+", text) if len(s.split()) >= 3), text)
    raw = [w for w in sentence.split() if w.strip(",.!?;:\"'")]
    if len(raw) > most + 2:  # a word or two over still fits; better that than half a sentence
        clause = [i + 1 for i, w in enumerate(raw[:most]) if w.endswith((",", ";", ":")) and i >= 2]
        raw = raw[:clause[-1] if clause else most]
        while len(raw) > 3 and raw[-1].lower().strip(",.;:") in DANGLING:
            raw.pop()
    return [w.strip(".!;:\"'") for w in raw[:-1]] + [raw[-1].strip(",.!;:\"'")] if raw else []


# "Day 3", "Sunday at 9", "shift 4": a number after one of these is a label, not a figure worth showing huge.
LABELS = frozenset("day at step part chapter episode level number no shift page season round room week din".split())


def _figure(text: str):
    """The number in a headline worth a big stat, as a match, or None."""
    for m in _NUMBER.finditer(text):
        before = text[:m.start()].split()
        if m[1].strip() != "1" and not (before and before[-1].lower().strip(",.") in LABELS):
            return m
    return None


def make_card(text: str, n: int, *, hook: bool = False) -> Scene:
    clean = re.sub(r"\s+", " ", text).strip()
    words = headline_words(clean)
    headline = " ".join(words) or "…"
    lead, items = spoken_list(clean)
    if not items:  # a list inside a longer line still becomes one
        lead, items = next((r for r in map(spoken_list, re.split(r"(?<=[.!?])\s+", clean)) if r[1] and r[0]), ("", []))
    if items and not hook:
        return Scene(kind="list", headline=lead or headline, items=items, voiceover=clean)
    focus = max((w.rstrip("?,") for w in words), key=_weight) if words else ""
    number = _figure(headline)  # the figure and the headline are always from the same sentence
    if number and not hook:
        return Scene(kind="stat", kicker="", headline=headline, highlight=focus if focus != number[1] else "",
                     stat=number[1].strip(), voiceover=clean)
    return Scene(kind="hook" if hook else "point", headline=headline,
                 highlight=focus if len(focus) > 3 else "", voiceover=clean)


WHY = {
    "face": "Stay on you: this line lands on delivery.",
    "popin": "A card pops in to make the point stick.",
    "split": "Show the idea on top while you keep talking.",
    "pip": "The visual leads; you stay in the corner.",
    "broll": "Cut away to the footage that proves it.",
    "explainer": "A full-screen card explains it faster than words.",
}


def layout_for(k: int, *, has_face: bool, has_broll: bool, shots=None) -> str:
    """Layout of line k from a recipe's shot order (default: the Kinetic type order)."""
    if shots is None:
        from orchestrator.studio.recipes import Shots

        shots = Shots()
    if has_face:
        layout = shots.opener if k == 0 else shots.cycle[(k - 1) % len(shots.cycle)]
        if has_broll and shots.broll_every and k % shots.broll_every == shots.broll_every - 1:
            layout = "broll"
        if layout in ("broll", "wall") and not has_broll:
            layout = "face"
    else:
        layout = shots.no_face_opener if k == 0 else shots.no_face_cycle[k % len(shots.no_face_cycle)]
        if layout in ("broll", "wall") and not has_broll:
            layout = "explainer"
    return layout


def plan_lines(words: list[Word], mode: str, broll: list[Asset], recipe=None, parts: Optional[list[tuple[int, int]]] = None) -> list[Line]:
    """Rule-based director, used without a model (and as the fallback for any bad model output).

    It follows the style recipe: its shot order, B-roll rhythm and camera moves, then its block moves
    (frame blocks take over the lines their trigger picks, hit blocks land on the words theirs picks).
    No line crosses the edge of a part (first word, last word), so each keeps one speaker.
    """
    pace = recipe.pace if recipe is not None else None
    how = {"max_words": pace.line_words, "min_words": min(3, pace.line_words), "min_secs": pace.min_line} if pace is not None else {}
    spans = [(a + x, a + y) for a, b in (parts or [(0, len(words) - 1)]) for x, y in split_lines(words[a:b + 1], **how)]
    has_face = mode == "talking_head"
    shots = recipe.shots if recipe is not None else None
    cameras = shots.cameras if shots is not None else ["push", "punch", "hold"]
    lines: list[Line] = []
    b = 0
    for k, (first, last) in enumerate(spans):
        text = " ".join(w.text for w in words[first:last + 1])
        layout = layout_for(k, has_face=has_face, has_broll=bool(broll), shots=shots)
        camera = cameras[k % len(cameras)] if layout in ("face", "popin") else "hold"
        span = list(range(first, last + 1))
        zoom = max(span, key=lambda i: _weight(words[i].text)) if camera == "punch" else -1
        asset, media = "", []
        if layout in ("broll", "pip") and broll:
            asset = broll[b % len(broll)].id
            b += 1
        elif layout == "wall" and len(broll) >= 2:
            picks = [broll[(b + n) % len(broll)].id for n in range(min(4, len(broll)))]
            asset, media = picks[0], picks[1:]
            b += len(picks)
        card = None if layout in ("face", "broll") else make_card(text, k, hook=k == 0)
        lines.append(Line(first=first, last=last, layout=layout, camera=camera, card=card, broll=asset,
                          media=media, zoom_word=zoom, why=WHY.get(layout, "")))
    if recipe is not None and recipe.look:
        from orchestrator.studio.looks.stage import look_card, numbered, spoken

        points = [line for line in lines if numbered(spoken(words, line))]
        if recipe.look == "live-checklist" and has_face and len(points) > 1:  # only what is counted off goes on the list
            for line in lines:
                line.layout = "broll" if line.layout == "broll" else "popin" if line in points else "face"
                line.broll = line.broll if line.layout == "broll" else ""
                line.why = WHY[line.layout]
        for line in lines:
            line.card = None if line.layout in ("face", "broll") else look_card(words, line)
        return lines
    if recipe is not None and recipe.world:
        for line in lines:  # every line is acted out; a picture is something the world shows, not a cutaway
            line.layout, line.why = "explainer", ""
            line.card = line.card or make_card(line_text(words, line), 1)
        return lines
    if recipe is not None:
        apply_block_moves(lines, words, recipe, has_face=has_face, broll=broll)
    for line in lines:  # a frame that cannot work with what this line has falls back to a card
        if not _usable(line, words, has_face, broll):
            line.layout = "explainer" if line.card is not None or not has_face else "face"
            line.media = []
            line.why = WHY[line.layout]
    return lines


def _plan_ctx(line: Line, words: list[Word], has_face: bool, broll: list[Asset]):
    from orchestrator.studio.blocks import Ctx

    by_id = {a.id: a for a in broll}
    main = by_id.get(line.broll)
    extra = [by_id[i] for i in line.media if i in by_id]
    times = {i: (words[i].start, words[i].end) for i in range(line.first, line.last + 1)}
    return Ctx(oid="plan", ls=words[line.first].start, le=words[line.last].end, line=line, card=line.card, inner="",
               has_face=has_face, broll=main, media=([main] if main else []) + extra, motion="", words=words,
               word_times=times)


def _usable(line: Line, words: list[Word], has_face: bool, broll: list[Asset]) -> bool:
    from orchestrator.studio.blocks import REGISTRY

    block = REGISTRY.get(line.layout)
    if block is None or (not has_face and not block.faceless):
        return False
    return block.usable(_plan_ctx(line, words, has_face, broll))


# Long but empty: a big word or punch-in never lands on one of these while the line has a better word.
FILLER = frozenset("about actually most much many after again always another anything basically because before being could does "
                   "every everything exactly from have into itself just maybe never really should something that "
                   "their them then there these they thing things this those through what whatever when where which "
                   "while with without would your".split())


def _weight(text: str) -> tuple[bool, int]:
    bare = _bare(text)
    return bare not in FILLER, len(bare)


def _pick_word(when: str, k: int, n_lines: int, line: Line, words: list[Word], room: float) -> int:
    """The word a hit lands on for a trigger, or -1. It leaves `room` seconds before the line ends."""
    span = [i for i in range(line.first, line.last + 1) if words[line.last].end - words[i].start >= room]
    if not span:
        return -1
    if when in ("word:number", "number"):
        # a year is a date, not an amount: it never counts up
        return next((i for i in span if re.search(r"\d", words[i].text)
                     and not re.fullmatch(r"(1[5-9]|20)\d\d", _bare(words[i].text))), -1)
    if when in ("word:emphasis", "word:longest", "word:keyword"):
        return max(span, key=lambda i: _weight(words[i].text))
    if when == "punch":
        return line.zoom_word if line.zoom_word in span else -1
    if when == "line_start" or (when == "first_line" and k == 0) or (when == "last_line" and k == n_lines - 1):
        return span[0]
    return -1


def apply_block_moves(lines: list[Line], words: list[Word], recipe, *, has_face: bool, broll: list[Asset]) -> None:
    """Carry out a recipe's `block.*` moves on a planned storyboard."""
    from orchestrator.studio.blocks import REGISTRY

    moves = [m for m in recipe.moves if m.block]
    n = len(lines)
    card_frames = {"popin", "split", "pip", "explainer"}
    for move in (m for m in moves if REGISTRY[m.block].kind == "frame"):
        block = REGISTRY[move.block]
        if not has_face and not block.faceless:
            continue
        for k, line in enumerate(lines):
            if line.layout not in card_frames:  # only lines that were going to show a card change frame
                continue
            if k == 0 and move.when != "first_line":  # the opener is the hook and the thumbnail: it stays
                continue
            text = line_text(words, line)
            hit = {"first_line": k == 0, "last_line": k == n - 1, "card": line.card is not None,
                   "list": line.card is not None and line.card.kind == "list",
                   "number": len(re.findall(r"\d+", text)) >= (2 if move.block == "bars" else 1)}[move.when]
            if not hit:
                continue
            before = line.layout
            line.layout = move.block
            if not _usable(line, words, has_face, broll):
                line.layout = before
                continue
            line.why = move.note or WHY.get(move.block, line.why)
    last = -recipe.shots.hits_every
    for k, line in enumerate(lines):
        if k - last < recipe.shots.hits_every:
            continue
        for move in (m for m in moves if REGISTRY[m.block].kind == "hit"):
            block = REGISTRY[move.block]
            if move.block == "lowerthird" or line.layout not in block.on_frames:
                continue  # a lower third needs the creator's name, so it is only placed by hand
            word = _pick_word(move.when, k, n, line, words, room=0.35 if move.block == "flash" else 0.7)
            if word < 0 or (move.block == "counter" and not re.search(r"\d", words[word].text)):
                continue
            line.hits = [Hit(block=move.block, word=word)]
            last = k
            break


def lines_from_storyboard(board: Storyboard, timings: list[SceneTiming]) -> tuple[list[Word], list[Line]]:
    """A generated voiceover (B-roll story) becomes words + one line per scene, keeping the scene's text."""
    words: list[Word] = []
    lines: list[Line] = []
    for k, (scene, timing) in enumerate(zip(board.scenes, timings)):
        first = len(words)
        for text, s, e in timing.words:
            words.append(Word(text=text, start=s, end=e))
        if len(words) == first:
            continue
        lines.append(Line(first=first, last=len(words) - 1, layout="explainer", card=scene, why=WHY["explainer"]))
    return words, lines


# ------------------------------------------------------------------ Director agent

DIRECTOR_SPEC = """You are the director of a vertical short video. For each numbered line choose:
- layout (a frame block): {frames}
- camera: hold | push (slow push-in) | pull | punch (quick zoom on zoom_word); camera moves apply to face and popin
- card for any layout that shows text: {{"kind": "hook|point|list|stat|cta", "kicker": str, "headline": <=7 words,
  "highlight": a word from the headline, "items": [<=4 short], "stat": "e.g. 11 or 5x"}}
  (chat: items are the messages; bars: items like "Before: 300"; typer: headline is the command, items the output)
- zoom_word: the absolute word index to punch in on, or -1
- broll: an asset id from the list, for broll/pip/wall; media: up to 3 more asset ids for wall
- hits (optional, at most one per line and rarely): [{{"block": one of {hits}, "word": absolute word index}}]
  {hit_list}
- why: one short sentence
Rules: open with a strong hook; never use the same layout three lines in a row; use broll and wall only with assets;
without a speaker on camera, only use {faceless}.
Return only JSON: {{"lines": [{{"n": int, "layout": str, "camera": str, "card": {{...}}|null, "zoom_word": int,
"broll": str, "media": [str], "hits": [...], "why": str}}]}}"""


def director_spec() -> str:
    from orchestrator.studio.blocks import REGISTRY

    frames = " | ".join(f"{b.id} ({b.hint[:70].rstrip('.')})" for b in REGISTRY.values() if b.kind == "frame")
    hit_list = "; ".join(f"{b.id}: {b.hint.rstrip('.')}" for b in REGISTRY.values() if b.kind == "hit")
    return DIRECTOR_SPEC.format(frames=frames, hits=", ".join(HITS), hit_list=hit_list,
                                faceless=", ".join(FACELESS_LAYOUTS))


async def direct(words: list[Word], mode: str, broll: list[Asset], recipe=None,
                 instructions: str = "", model: str = "", parts: Optional[list[tuple[int, int]]] = None, patience: float = 90) -> list[Line]:
    base = plan_lines(words, mode, broll, recipe, parts)
    client = llm_mod.llm_client
    if client.stub or not base or (recipe is not None and recipe.world):
        return base
    listing = "\n".join(f"{n}. [words {ln.first}-{ln.last}] {line_text(words, ln)}" for n, ln in enumerate(base))
    assets = ", ".join(f"{a.id} ({a.kind}: {a.name})" for a in broll) or "none"
    style = recipe.brief() if recipe is not None else "Style: Kinetic type."
    user = (f"Speaker on camera: {'yes' if mode == 'talking_head' else 'no'}\n{style}\n"
            f"B-roll assets: {assets}\n\nLines (the draft already follows the style; improve it, keep its rhythm):\n"
            f"{listing}")
    try:
        ask = client.chat_json(system=(instructions + "\n\n" if instructions else "") + director_spec(),
                               user=user, model=model or None, temperature=0.5, role="supervisor", required_keys=("lines",))
        parsed, _ = await asyncio.wait_for(ask, patience)  # a free model can take minutes; nobody should wait that long for a small gain
    except Exception:  # noqa: BLE001 - the rule-based plan is always usable
        return base
    ids = {a.id for a in broll}
    for item in parsed.get("lines", []) if isinstance(parsed, dict) else []:
        try:
            line = base[int(item.get("n"))]
        except (TypeError, ValueError, IndexError):
            continue
        layout = item.get("layout") if item.get("layout") in LAYOUTS else line.layout
        if recipe is not None and recipe.look and layout not in CLASSIC_LAYOUTS:
            layout = line.layout
        if mode != "talking_head" and layout not in FACELESS_LAYOUTS:
            layout = "explainer"
        asset = item.get("broll") if item.get("broll") in ids else ""
        if layout in ("broll", "wall") and not asset:
            layout = "explainer" if mode != "talking_head" else "face"
        line.layout, line.broll = layout, asset
        media = item.get("media") if isinstance(item.get("media"), list) else []
        line.media = [m for m in media if m in ids and m != asset][:3] if layout == "wall" else []
        hits = []
        for h in item.get("hits") or [] if isinstance(item.get("hits"), list) else []:
            if isinstance(h, dict) and h.get("block") in HITS and isinstance(h.get("word"), int) \
                    and line.first <= h["word"] <= line.last:
                hits.append(Hit(block=h["block"], word=h["word"], text=str(h.get("text") or "")[:60]))
        line.hits = [] if recipe is not None and recipe.look else hits[:1]
        line.camera = item.get("camera") if item.get("camera") in CAMERAS else line.camera
        zoom = item.get("zoom_word", -1)
        line.zoom_word = zoom if isinstance(zoom, int) and line.first <= zoom <= line.last else -1
        line.why = str(item.get("why") or line.why)[:200]
        card = item.get("card")
        if layout in ("face", "broll", "wall"):
            line.card = None
        elif isinstance(card, dict) and card.get("headline"):
            try:
                line.card = Scene.model_validate({**card, "voiceover": line_text(words, line)})
            except Exception:  # noqa: BLE001
                line.card = line.card or make_card(line_text(words, line), 0)
        elif line.card is None:
            line.card = make_card(line_text(words, line), 0)
    if recipe is not None and recipe.look:
        from orchestrator.studio.looks.stage import look_card

        for line in base:  # a look draws a few words, not a sentence
            if line.card is not None and len(line.card.headline.split()) > 4:
                line.card = look_card(words, line)
        return base
    for line in base:  # the model may pick a frame this line cannot fill
        if not _usable(line, words, mode == "talking_head", broll):
            line.layout = "explainer" if line.card is not None or mode != "talking_head" else "face"
            line.media = []
    return base


# ------------------------------------------------------------------ Editor agent (plain-words changes)

EDITOR_SPEC = """You edit a short video by changing its edit settings. Apply the creator's request and return only JSON:
{"summary": "what you changed, one sentence",
 "settings": {"grade"?: str, "caption"?: str, "caption_words"?: int, "caption_place"?: "top|middle|bottom", "caption_size"?: 0.7-1.4, "accent"?: "#rrggbb", "music_volume"?: float,
              "sfx"?: bool, "max_pause"?: float, "cut_fillers"?: bool, "music"?: "" to remove},
 "lines": [{"id": str, "layout"?: str, "camera"?: str, "card"?: {...}, "zoom_word"?: int, "broll"?: str, "mood"?: "happy|excited|curious|worried|wow"}],
 "cut_words": [int], "restore_words": [int]}
Grades: %s. Captions: %s. Layouts: %s. Cameras: %s. Only include what changes.""" % (
    ", ".join(GRADES), ", ".join(CAPTION_PRESETS), ", ".join(LAYOUTS), ", ".join(CAMERAS))


REWRITE_SPEC = """
Elio reads this script out itself, so you can also change what is said:
- "say" on a line: its new spoken words, in full. Use it whenever the request is about the words, the joke, the hook, the ending or the story.
- "new_lines": [{"after": line id, "say": str, "headline": str, "speaker"?: int}] adds spoken lines after that line, in order.
- To remove a line, put its id in "remove_lines": [str].
When you change what a line says, also give its card a new "headline" that fits. Changing only the headline does not change what is said.
Keep the language, the character's voice and the lines the request is not about."""

FIXED_SPEC = """
The spoken words come from a real recording. You can cut them but never change or add any, so say so in "summary" if that was the request."""


def _compact(edit: Edit) -> str:
    lines = [{"id": ln.id, "n": n + 1, "words": [ln.first, ln.last], "text": line_text(edit.words, ln),
              "layout": ln.layout, "camera": ln.camera, "card": ln.card.headline if ln.card else None,
              "broll": ln.broll, **({"speaker": ln.card.speaker, "name": ln.card.name} if ln.card and ln.card.name else {})}
             for n, ln in enumerate(edit.lines)]
    settings = edit.model_dump(include={"grade", "caption", "caption_words", "caption_place", "caption_size", "accent", "music", "music_volume",
                                        "sfx", "max_pause", "cut_fillers"})
    return json.dumps({"settings": settings, "lines": lines}, ensure_ascii=False)


def _new_card(old: Optional[Scene], new: dict) -> Scene:
    """The model's changes on top of the card that is there: who speaks stays, and a new headline drops the old details."""
    base = old.model_dump() if old is not None else {}
    new = {k: v for k, v in new.items() if v is not None and k in Scene.model_fields and k not in ("voiceover", "speaker", "name")}
    if new.get("headline") and new["headline"] != base.get("headline"):
        base = {k: base[k] for k in ("kind", "voiceover", "speaker", "name") if k in base}
    card = Scene.model_validate({**base, **new})
    if (card.kind == "stat" and not card.stat) or (card.kind == "list" and not card.items):
        card.kind = "point"
    if card.highlight.lower() not in card.headline.lower():
        card.highlight = ""
    return card


def rewrite_lines(edit: Edit, says: dict[str, str], new_lines: list[dict], removed: set[str]) -> bool:
    """Change what is said. The times are placeholders until the voice is recorded again."""
    old_words, words, lines = edit.words, [], []
    changed = False

    def speak(text: str, start: float, length: float) -> tuple[int, int]:
        tokens = text.split()
        first = len(words)
        step = length / len(tokens)
        words.extend(Word(text=t, start=start + step * i, end=start + step * (i + 1)) for i, t in enumerate(tokens))
        return first, len(words) - 1

    clock = 0.0
    for line in edit.lines:
        spoken = old_words[line.first:line.last + 1]
        text = " ".join(w.text for w in spoken)
        say = re.sub(r"\s+", " ", says.get(line.id, "")).strip()[:600]
        if line.id in removed:
            changed = True
        elif say and say != text:
            line.first, line.last = speak(say, clock, len(say.split()) * 0.3)
            line.zoom_word, line.hits, changed = -1, [], True
            if line.card is not None:
                line.card.voiceover = say
            clock = words[-1].end + 0.25
            lines.append(line)
        else:
            shift, by = len(words) - line.first, clock - spoken[0].start
            words.extend(w.model_copy(update={"start": w.start + by, "end": w.end + by}) for w in spoken)
            line.first, line.last = line.first + shift, line.last + shift
            line.zoom_word = line.zoom_word + shift if line.zoom_word >= 0 else -1
            for hit in line.hits:
                hit.word += shift
            clock = words[-1].end + 0.25
            lines.append(line)
        for item in new_lines:
            said = re.sub(r"\s+", " ", str(item.get("say") or "")).strip()[:600]
            if item.get("after") != line.id or not said:
                continue
            first, last = speak(said, clock, len(said.split()) * 0.3)
            clock = words[-1].end + 0.25
            card = make_card(said, 0)
            if item.get("headline"):
                card = _new_card(card, {"headline": str(item["headline"]), "kind": "point"})
            before = line.card
            speaker = item.get("speaker")
            card.speaker = speaker if isinstance(speaker, int) and speaker >= 0 else (before.speaker if before else 0)
            card.name = next((ln.card.name for ln in edit.lines if ln.card and ln.card.speaker == card.speaker), "")
            if not card.name and before:  # nobody by that number is in the video
                card.speaker, card.name = before.speaker, before.name
            lines.append(Line(first=first, last=last, layout=line.layout, card=card))
            changed = True
    if changed and lines:
        edit.words, edit.lines = words, lines
    return changed and bool(lines)


def _same_words(a: str, b: str) -> float:
    """How much of a line is still the same, 0 to 1."""
    return SequenceMatcher(None, [_bare(w) for w in a.split()], [_bare(w) for w in b.split()]).ratio()


def set_script(edit: Edit, items: list[dict]) -> bool:
    """The whole script as the creator wrote it: [{"id", "say", "speaker"}] in order. Lines may be new (no id), changed, moved,
    repeated or left out. Times are placeholders until the voice is recorded again. True when what is said, or by whom, changed."""
    old = {ln.id: ln for ln in edit.lines}
    names = {ln.card.speaker: ln.card.name for ln in reversed(edit.lines) if ln.card}
    before = [(line_text(edit.words, ln), ln.card.speaker if ln.card else 0) for ln in edit.lines]
    words: list[Word] = []
    lines: list[Line] = []
    clock = 0.0
    layout = edit.lines[0].layout if edit.lines else "explainer"
    for item in items:
        say = re.sub(r"\s+", " ", str(item.get("say") or "")).strip()[:600]
        if not say:
            continue
        was = old.get(str(item.get("id") or ""))
        text = line_text(edit.words, was) if was else ""
        first = len(words)
        line = was.model_copy(deep=True) if was else Line(first=0, last=0, layout=layout)
        if was and any(ln.id == was.id for ln in lines):  # the same line said twice
            line.id = Line(first=0, last=0).id
        if was and say == text:
            shift, by = first - was.first, clock - edit.words[was.first].start
            words += [w.model_copy(update={"start": w.start + by, "end": w.end + by}) for w in edit.words[was.first:was.last + 1]]
            line.zoom_word = was.zoom_word + shift if was.zoom_word >= 0 else -1
            for hit in line.hits:
                hit.word = hit.word + shift if hit.word >= 0 else -1
        else:
            words += [Word(text=t, start=clock + 0.3 * i, end=clock + 0.3 * (i + 1)) for i, t in enumerate(say.split())]
            line.zoom_word, line.hits = -1, []
            if line.card is None or _same_words(text, say) < 0.6:  # other words need other words on screen; a small fix keeps them
                kind = line.card.kind if line.card else "point"
                line.card = make_card(say, 1, hook=kind == "hook")
                if kind == "cta" and line.card.kind == "point":
                    line.card.kind = "cta"
            line.card.voiceover = say
        line.first, line.last = first, len(words) - 1
        speaker = item.get("speaker")
        speaker = speaker if isinstance(speaker, int) and speaker >= 0 else was.card.speaker if was and was.card else 0
        if line.card is None:
            line.card = make_card(say, 1)
        line.card.speaker, line.card.name = speaker, names.get(speaker, "")
        clock = words[-1].end + 0.25
        lines.append(line)
    if not lines:
        raise ValueError("The script needs at least one line")
    edit.words, edit.lines = words, lines
    return before != [(line_text(words, ln), ln.card.speaker) for ln in lines]


def check_lines(edit: Edit) -> None:
    """Lines cover the words in order, without gaps or overlaps."""
    at = 0
    for line in edit.lines:
        if line.first != at or line.last < line.first:
            raise ValueError("The lines no longer match the words. Reload the video and try again.")
        at = line.last + 1
    if at != len(edit.words):
        raise ValueError("The lines no longer match the words. Reload the video and try again.")
    if len({ln.id for ln in edit.lines}) != len(edit.lines):
        raise ValueError("Two lines have the same id")


def apply_patch(edit: Edit, patch: dict, assets: list[Asset], *, rewrite: bool = False) -> list[str]:
    """Apply a model's (or a rule's) changes and return what is really different afterwards."""
    settings = patch.get("settings") or {}
    data = edit.model_dump()
    for key in ("grade", "caption", "caption_words", "caption_place", "caption_size", "accent", "music_volume", "sfx", "max_pause", "cut_fillers"):
        if key in settings:
            data[key] = settings[key]
    if settings.get("music") == "":
        data["music"] = ""
    new = Edit.model_validate(data)
    by_id = {ln.id: ln for ln in new.lines}
    ids = {a.id for a in assets}
    for item in patch.get("lines") or []:
        line = by_id.get(item.get("id"))
        if line is None:
            continue
        if item.get("layout") in LAYOUTS:
            line.layout = item["layout"]
        if item.get("camera") in CAMERAS:
            line.camera = item["camera"]
        if item.get("mood") in MOODS:
            line.mood = item["mood"]
        if item.get("broll") in ids:
            line.broll = item["broll"]
        if isinstance(item.get("zoom_word"), int):
            line.zoom_word = item["zoom_word"]
        if isinstance(item.get("card"), dict) and item["card"].get("headline"):
            try:
                line.card = _new_card(line.card, item["card"])
            except Exception:  # noqa: BLE001
                pass
        if line.layout in ("broll", "pip") and not line.broll:
            pool = [a.id for a in assets if a.role == "broll"]
            if pool:
                line.broll = pool[sum(1 for ln in new.lines if ln.broll) % len(pool)]
        if line.layout in ("popin", "split", "pip", "explainer") and line.card is None:
            line.card = make_card(line_text(new.words, line), 0)
    for i in patch.get("cut_words") or []:
        if isinstance(i, int) and 0 <= i < len(new.words):
            new.words[i].cut = True
    for i in patch.get("restore_words") or []:
        if isinstance(i, int) and 0 <= i < len(new.words):
            new.words[i].cut = False
    if rewrite:  # after the cuts, whose numbers are the old words'
        items = [i for i in patch.get("lines") or [] if isinstance(i, dict)]
        rewrite_lines(new, {str(i.get("id")): str(i["say"]) for i in items if i.get("say")},
                      [i for i in patch.get("new_lines") or [] if isinstance(i, dict)],
                      {str(i) for i in patch.get("remove_lines") or []})
    before = {ln.id: (ln.model_dump(exclude={"first", "last", "zoom_word", "hits", "card"}), ln.zoom_word - ln.first if ln.zoom_word >= 0 else -1,
                      ln.card.model_dump(exclude={"voiceover"}) if ln.card else None, line_text(edit.words, ln)) for ln in edit.lines}
    changed = [f"line {n}" for n, ln in enumerate(new.lines, 1)
               if before.get(ln.id) != (ln.model_dump(exclude={"first", "last", "zoom_word", "hits", "card"}), ln.zoom_word - ln.first if ln.zoom_word >= 0 else -1,
                                        ln.card.model_dump(exclude={"voiceover"}) if ln.card else None, line_text(new.words, ln))]
    changed += [f"line {n} removed" for n, ln in enumerate(edit.lines, 1) if ln.id not in {x.id for x in new.lines}]
    if [w.text for w in new.words] == [w.text for w in edit.words] and [w.cut for w in new.words] != [w.cut for w in edit.words]:
        changed.append("cuts")
    changed += [k for k in ("grade", "caption", "caption_words", "caption_place", "caption_size", "accent", "music", "music_volume", "sfx", "max_pause", "cut_fillers")
                if getattr(new, k) != getattr(edit, k)]
    for field_name in Edit.model_fields:
        setattr(edit, field_name, getattr(new, field_name))
    return sorted(set(changed), key=lambda c: (c.startswith("line"), len(c), c))


def _rule_patch(edit: Edit, note: str) -> dict:
    """Understands common requests without a model."""
    text = note.lower()
    patch: dict = {"settings": {}, "lines": [], "cut_words": [], "restore_words": []}
    s = patch["settings"]
    if re.search(r"\bno (background )?music\b|remove (the )?music", text):
        s["music"] = ""
    if re.search(r"\bno (sfx|sound effects)\b|remove (the )?(sfx|sound effects)", text):
        s["sfx"] = False
    elif re.search(r"\b(add|more) (sfx|sound effects)\b", text):
        s["sfx"] = True
    if re.search(r"\bno captions\b|remove (the )?captions", text):
        s["caption"] = "none"
    for preset in CAPTION_PRESETS:
        if re.search(rf"\b{preset} captions?\b|captions? {preset}\b", text):
            s["caption"] = preset
    if m := re.search(r"(\d)\s*words?\s*(per|a|at a time|caption)", text):
        s["caption_words"] = int(m[1])
    for grade in GRADES:
        if re.search(rf"\b{grade}\b.*\b(grade|look|colou?r)\b|\b(grade|look|colou?r)\b.*\b{grade}\b", text):
            s["grade"] = grade
    if m := re.search(r"#([0-9a-f]{6})\b", text):
        s["accent"] = f"#{m[1]}"
    if m := re.search(r"captions? (?:at|to|on|in)?\s*(?:the )?(top|middle|bottom)", text):
        s["caption_place"] = m[1]
    if re.search(r"(bigger|larger) captions?|captions? (bigger|larger)", text):
        s["caption_size"] = min(round(edit.caption_size + 0.15, 2), 1.4)
    if re.search(r"smaller captions?|captions? smaller", text):
        s["caption_size"] = max(round(edit.caption_size - 0.15, 2), 0.7)
    if re.search(r"music (louder|up)", text):
        s["music_volume"] = min(edit.music_volume + 0.08, 0.5)
    if re.search(r"music (quieter|softer|down|lower)", text):
        s["music_volume"] = max(edit.music_volume - 0.06, 0.02)
    if re.search(r"(remove|cut|tighter|shorter) (the )?pauses|tighter", text):
        s["max_pause"] = 0.2
    if re.search(r"more zooms?|zoom (in )?more|punchier", text):
        patch["lines"] += [{"id": ln.id, "camera": "punch"} for ln in edit.lines if ln.layout in ("face", "popin")]
    for m in re.finditer(r"line (\d+)\D{0,12}?(face|popin|pop-in|split|pip|picture in picture|broll|b-roll|explainer)", text):
        n = int(m[1]) - 1
        name = {"pop-in": "popin", "picture in picture": "pip", "b-roll": "broll"}.get(m[2], m[2])
        if 0 <= n < len(edit.lines):
            patch["lines"].append({"id": edit.lines[n].id, "layout": name})
    for m in re.finditer(r"\bcut (?:the (?:part|bit) where i say )?[\"“']([^\"”']+)[\"”']", note, re.I):
        target = [_bare(t) for t in m[1].split()]
        bare = [_bare(w.text) for w in edit.words]
        for i in range(len(bare) - len(target) + 1):
            if bare[i:i + len(target)] == target:
                patch["cut_words"] += list(range(i, i + len(target)))
    return patch


async def apply_note(edit: Edit, note: str, assets: list[Asset], instructions: str = "",
                     model: str = "", *, rewrite: bool = False, characters: bool = False) -> tuple[list[str], str]:
    """Apply a plain-words change. Returns (what changed, summary). `rewrite`: Elio voices the script, so its words can change."""
    client = llm_mod.llm_client
    summary = ""
    if client.stub:
        patch = _rule_patch(edit, note)
    else:
        from orchestrator.studio.storyboard import CHARACTER_RULES

        user = f"Edit:\n{_compact(edit)}\n\nAssets: {[a.model_dump(include={'id', 'kind', 'name'}) for a in assets]}" \
               f"\n\nRequest: {note}"
        parsed, _ = await client.chat_json(system=(instructions + "\n\n" if instructions else "") + EDITOR_SPEC
                                           + (REWRITE_SPEC + (f"\n\n{CHARACTER_RULES}" if characters else "") if rewrite else FIXED_SPEC),
                                           user=user, model=model or None, temperature=0.5 if rewrite else 0.2, role="supervisor",
                                           required_keys=("summary",))
        patch = parsed if isinstance(parsed, dict) else {}
        summary = str(patch.get("summary") or "")[:300]
    said = {ln.id: line_text(edit.words, ln) for ln in edit.lines}
    changed = apply_patch(edit, patch, assets, rewrite=rewrite)
    if not changed and not client.stub:
        raise ValueError("Nothing changed. " + ("Try naming the line, e.g. \"rewrite line 4 so it ends on a joke\"." if rewrite else
                         "The words you recorded can be cut but not rewritten. Try e.g. \"line 3 split\" or \"warm grade\"."))
    new_words = [(n, line_text(edit.words, ln)) for n, ln in enumerate(edit.lines, 1) if said.get(ln.id) != line_text(edit.words, ln)]
    if new_words:  # say what is really there now, not what the model says it did
        summary = "; ".join(f"Line {n} now says \u201c{text}\u201d" for n, text in new_words[:3]) + (f"; and {len(new_words) - 3} more" if len(new_words) > 3 else "")
    if not changed:
        raise ValueError("I couldn't turn that into a change. Try e.g. \"line 3 split\", \"warm grade\", "
                         "\"no music\", \"2 words per caption\", or set up an AI model in Settings for free-form edits.")
    edit.notes = [*edit.notes, note.strip()][-30:]
    return changed, summary or f"Changed: {', '.join(changed)}"
