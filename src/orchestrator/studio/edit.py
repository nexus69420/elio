"""The editor's brain: cuts, the output timeline, storyboard lines, the Director and the Editor agents.

Everything here works on the `Edit` model only, so the UI, the agents and the MCP server all change the
same thing and the composition is rebuilt from it.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional

from orchestrator.llm import client as llm_mod
from orchestrator.studio.schemas import (CAMERAS, CAPTION_PRESETS, GRADES, LAYOUTS, Asset, Edit, Line, Scene,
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

def split_lines(words: list[Word], max_words: int = 12, min_words: int = 3) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    start = 0
    for i, w in enumerate(words):
        n = i - start + 1
        pause = i + 1 < len(words) and words[i + 1].start - w.end > 0.6
        sentence = w.text.endswith(SENTENCE_END)
        comma = w.text.endswith((",", ";", ":")) and n >= 7
        if ((sentence or pause or comma) and n >= min_words) or n >= max_words:
            spans.append((start, i))
            start = i + 1
    if start < len(words):
        if spans and len(words) - start < min_words:
            spans[-1] = (spans[-1][0], len(words) - 1)
        else:
            spans.append((start, len(words) - 1))
    # a line needs time to read its card: fold lines under ~1.8 s into a neighbour
    merged: list[tuple[int, int]] = []
    for a, b in spans:
        if merged and words[b].end - words[a].start < 1.8:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    if len(merged) > 1 and words[merged[-1][1]].end - words[merged[-1][0]].start < 2.2:
        last = merged.pop()
        merged[-1] = (merged[-1][0], last[1])
    return merged


def line_text(words: list[Word], line: Line) -> str:
    return " ".join(w.text for w in words[line.first:line.last + 1])


_NUMBER = re.compile(r"(?<![\w.])(\d[\d,.]*\s?(?:%|x|k|m|lakh|crore)?)(?!\w)", re.I)


def make_card(text: str, n: int, *, hook: bool = False) -> Scene:
    clean = re.sub(r"\s+", " ", text).strip()
    words = [w.strip(",.!?;:\"'") for w in clean.split() if w.strip(",.!?;:\"'")]
    headline = " ".join(words[:7]) or "…"
    focus = max(words[:7], key=len) if words else ""
    number = _NUMBER.search(clean)
    if number and not hook:
        return Scene(kind="stat", kicker="", headline=headline, highlight=focus if focus != number[1] else "",
                     stat=number[1].strip(), voiceover=clean)
    return Scene(kind="hook" if hook else "point", kicker="" if hook else f"{n:02d}", headline=headline,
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
        if layout == "broll" and not has_broll:
            layout = "face"
    else:
        layout = shots.no_face_opener if k == 0 else shots.no_face_cycle[k % len(shots.no_face_cycle)]
        if layout == "broll" and not has_broll:
            layout = "explainer"
    return layout


def plan_lines(words: list[Word], mode: str, broll: list[Asset], recipe=None) -> list[Line]:
    """Rule-based director, used without a model (and as the fallback for any bad model output).

    It follows the style recipe: its shot order, B-roll rhythm and camera moves.
    """
    spans = split_lines(words)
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
        zoom = max(span, key=lambda i: len(_bare(words[i].text))) if camera == "punch" else -1
        asset = ""
        if layout in ("broll", "pip") and broll:
            asset = broll[b % len(broll)].id
            b += 1
        card = None if layout in ("face", "broll") else make_card(text, k, hook=k == 0)
        lines.append(Line(first=first, last=last, layout=layout, camera=camera, card=card, broll=asset,
                          zoom_word=zoom, why=WHY[layout]))
    return lines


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
- layout: face (speaker full screen) | popin (speaker + a card pops in) | split (card on top, speaker below)
  | pip (visual full screen, speaker in a corner) | broll (cut away to a B-roll asset) | explainer (full-screen animated card)
- camera: hold | push (slow push-in) | pull | punch (quick zoom on zoom_word)
- card for popin/split/pip/explainer: {"kind": "hook|point|list|stat|cta", "kicker": str, "headline": <=7 words,
  "highlight": a word from the headline, "items": [<=4 short], "stat": "e.g. 11 or 5x"}
- zoom_word: the absolute word index to punch in on, or -1
- broll: an asset id from the list, for broll/pip
- why: one short sentence
Rules: open with a strong hook card; never use the same layout three lines in a row; use broll only with an asset;
without a speaker on camera, only use broll or explainer.
Return only JSON: {"lines": [{"n": int, "layout": str, "camera": str, "card": {...}|null, "zoom_word": int,
"broll": str, "why": str}]}"""


async def direct(words: list[Word], mode: str, broll: list[Asset], recipe=None,
                 instructions: str = "", model: str = "") -> list[Line]:
    base = plan_lines(words, mode, broll, recipe)
    client = llm_mod.llm_client
    if client.stub or not base:
        return base
    listing = "\n".join(f"{n}. [words {ln.first}-{ln.last}] {line_text(words, ln)}" for n, ln in enumerate(base))
    assets = ", ".join(f"{a.id} ({a.kind}: {a.name})" for a in broll) or "none"
    style = recipe.brief() if recipe is not None else "Style: Kinetic type."
    user = (f"Speaker on camera: {'yes' if mode == 'talking_head' else 'no'}\n{style}\n"
            f"B-roll assets: {assets}\n\nLines (the draft already follows the style; improve it, keep its rhythm):\n"
            f"{listing}")
    try:
        parsed, _ = await client.chat_json(system=(instructions + "\n\n" if instructions else "") + DIRECTOR_SPEC,
                                           user=user, model=model or None, temperature=0.5, role="supervisor",
                                           required_keys=("lines",))
    except Exception:  # noqa: BLE001 - the rule-based plan is always usable
        return base
    ids = {a.id for a in broll}
    for item in parsed.get("lines", []) if isinstance(parsed, dict) else []:
        try:
            line = base[int(item.get("n"))]
        except (TypeError, ValueError, IndexError):
            continue
        layout = item.get("layout") if item.get("layout") in LAYOUTS else line.layout
        if mode != "talking_head" and layout not in ("broll", "explainer"):
            layout = "explainer"
        asset = item.get("broll") if item.get("broll") in ids else ""
        if layout == "broll" and not asset:
            layout = "explainer" if mode != "talking_head" else "face"
        line.layout, line.broll = layout, asset
        line.camera = item.get("camera") if item.get("camera") in CAMERAS else line.camera
        zoom = item.get("zoom_word", -1)
        line.zoom_word = zoom if isinstance(zoom, int) and line.first <= zoom <= line.last else -1
        line.why = str(item.get("why") or line.why)[:200]
        card = item.get("card")
        if layout in ("face", "broll"):
            line.card = None
        elif isinstance(card, dict) and card.get("headline"):
            try:
                line.card = Scene.model_validate({**card, "voiceover": line_text(words, line)})
            except Exception:  # noqa: BLE001
                line.card = line.card or make_card(line_text(words, line), 0)
        elif line.card is None:
            line.card = make_card(line_text(words, line), 0)
    return base


# ------------------------------------------------------------------ Editor agent (plain-words changes)

EDITOR_SPEC = """You edit a short video by changing its edit settings. Apply the creator's request and return only JSON:
{"summary": "what you changed, one sentence",
 "settings": {"grade"?: str, "caption"?: str, "caption_words"?: int, "accent"?: "#rrggbb", "music_volume"?: float,
              "sfx"?: bool, "max_pause"?: float, "cut_fillers"?: bool, "music"?: "" to remove},
 "lines": [{"id": str, "layout"?: str, "camera"?: str, "card"?: {...}, "zoom_word"?: int, "broll"?: str}],
 "cut_words": [int], "restore_words": [int]}
Grades: %s. Captions: %s. Layouts: %s. Cameras: %s. Only include what changes.""" % (
    ", ".join(GRADES), ", ".join(CAPTION_PRESETS), ", ".join(LAYOUTS), ", ".join(CAMERAS))


def _compact(edit: Edit) -> str:
    lines = [{"id": ln.id, "n": n, "words": [ln.first, ln.last], "text": line_text(edit.words, ln),
              "layout": ln.layout, "camera": ln.camera, "card": ln.card.headline if ln.card else None,
              "broll": ln.broll} for n, ln in enumerate(edit.lines)]
    settings = edit.model_dump(include={"grade", "caption", "caption_words", "accent", "music", "music_volume",
                                        "sfx", "max_pause", "cut_fillers"})
    return json.dumps({"settings": settings, "lines": lines}, ensure_ascii=False)


def apply_patch(edit: Edit, patch: dict, assets: list[Asset]) -> list[str]:
    changed: list[str] = []
    settings = patch.get("settings") or {}
    data = edit.model_dump()
    for key in ("grade", "caption", "caption_words", "accent", "music_volume", "sfx", "max_pause", "cut_fillers"):
        if key in settings:
            data[key] = settings[key]
            changed.append(key)
    if settings.get("music") == "":
        data["music"] = ""
        changed.append("music")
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
        if item.get("broll") in ids:
            line.broll = item["broll"]
        if isinstance(item.get("zoom_word"), int):
            line.zoom_word = item["zoom_word"]
        if isinstance(item.get("card"), dict) and item["card"].get("headline"):
            try:
                line.card = Scene.model_validate({"voiceover": "", **item["card"]})
            except Exception:  # noqa: BLE001
                pass
        if line.layout in ("broll", "pip") and not line.broll:
            pool = [a.id for a in assets if a.role == "broll"]
            if pool:
                line.broll = pool[sum(1 for ln in new.lines if ln.broll) % len(pool)]
        if line.layout in ("popin", "split", "pip", "explainer") and line.card is None:
            line.card = make_card(line_text(new.words, line), 0)
        changed.append(f"line {new.lines.index(line) + 1}")
    for i in patch.get("cut_words") or []:
        if isinstance(i, int) and 0 <= i < len(new.words):
            new.words[i].cut = True
            changed.append("cuts")
    for i in patch.get("restore_words") or []:
        if isinstance(i, int) and 0 <= i < len(new.words):
            new.words[i].cut = False
            changed.append("cuts")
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
                     model: str = "") -> tuple[list[str], str]:
    """Apply a plain-words change. Returns (what changed, summary)."""
    client = llm_mod.llm_client
    summary = ""
    if client.stub:
        patch = _rule_patch(edit, note)
    else:
        user = f"Edit:\n{_compact(edit)}\n\nAssets: {[a.model_dump(include={'id', 'kind', 'name'}) for a in assets]}" \
               f"\n\nRequest: {note}"
        parsed, _ = await client.chat_json(system=(instructions + "\n\n" if instructions else "") + EDITOR_SPEC,
                                           user=user, model=model or None, temperature=0.2, role="supervisor",
                                           required_keys=("summary",))
        patch = parsed if isinstance(parsed, dict) else {}
        summary = str(patch.get("summary") or "")[:300]
    changed = apply_patch(edit, patch, assets)
    if not changed:
        raise ValueError("I couldn't turn that into a change. Try e.g. \"line 3 split\", \"warm grade\", "
                         "\"no music\", \"2 words per caption\", or set up an AI model in Settings for free-form edits.")
    edit.notes = [*edit.notes, note.strip()][-30:]
    return changed, summary or f"Changed: {', '.join(changed)}"
