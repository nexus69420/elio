"""Style Lab: learn an editing style from a reference reel.

scan -> contact sheet -> draft recipe -> test render -> match score -> (one automatic revision) -> save.

What Elio keeps from a reference is grammar only: measurements (cuts, shot lengths, stillness, motion,
colour, where captions sit, how fast the voice talks) and a private contact sheet for the creator. The
uploaded video is deleted once it has been scanned, and the transcript is used for speaking rate only and
never stored. A draft never carries the reference's words, names, faces, logos or topic.

A learned style is a normal recipe (see recipes.py) whose id starts with "my-". Its skin is the nearest
built-in look, so the creator can swap it for their brand later.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shutil
import uuid
from pathlib import Path
from typing import Any, Literal, Optional

import yaml
from pydantic import BaseModel, Field

from orchestrator import config
from orchestrator.db import SessionLocal, init_db
from orchestrator.db_models import LabRow
from orchestrator.schemas import utc_now
from orchestrator.studio import media
from orchestrator.studio import scan as scan_mod
from orchestrator.studio.recipes import (FRAME_TRIGGERS, MY_PREFIX, SECTION_NAMES, SECTIONS, Recipe, RecipeError,
                                         pace_label, parse)
from orchestrator.studio.schemas import (CAMERAS, CAPTION_PRESETS, FACELESS_LAYOUTS, GRADES, HITS, LAYOUTS,
                                         VIDEO_MODES)

Status = Literal["scanning", "reading", "drafted", "trying", "ready", "saved", "failed"]
SHEET_COLS = 5
THUMB_W = 216
SPEECH_SAMPLE = 45  # seconds of voice used to measure the speaking rate


class LabStyle(BaseModel):
    id: str = Field(default_factory=lambda: f"lab_{uuid.uuid4().hex[:10]}")
    style_id: str = Field(default_factory=lambda: f"{MY_PREFIX}{uuid.uuid4().hex[:8]}")
    name: str = "My style"
    status: Status = "scanning"
    stage_detail: str = ""
    error: str = ""
    rights: bool = False                       # the creator said they may use the reference
    reference: dict[str, Any] = Field(default_factory=dict)   # {"seconds", "speech": {...}}; never the file name
    scan: dict[str, Any] = Field(default_factory=dict)
    look: dict[str, Any] = Field(default_factory=dict)
    moments: list[dict[str, Any]] = Field(default_factory=list)  # {"t", "kind", "frame"}
    sheet: str = ""
    recipe: str = ""                           # the draft (or saved) recipe as YAML
    reader: str = ""                           # model | rules
    evidence: list[dict[str, Any]] = Field(default_factory=list)  # {"field", "value", "source", "why"}
    tries: list[dict[str, Any]] = Field(default_factory=list)
    media_token: str = Field(default_factory=lambda: uuid.uuid4().hex)
    created_at: str = Field(default_factory=utc_now)
    updated_at: str = Field(default_factory=utc_now)

    def summary(self) -> dict[str, Any]:
        """What the UI needs about the recipe without parsing YAML."""
        try:
            recipe = parse(self.recipe, self.style_id) if self.recipe else None
        except RecipeError:
            recipe = None
        return {"info": recipe.public() | {"name": recipe.name, "skin": recipe.skin,
                                             "shots": recipe.shots.model_dump(),
                                             "pace_full": recipe.pace.model_dump(),
                                             "sound": recipe.sound.model_dump()} if recipe else None}


class LabStore:
    def __init__(self) -> None:
        init_db()

    def save(self, lab: LabStyle) -> LabStyle:
        lab.updated_at = utc_now()
        with SessionLocal() as session:
            row = session.get(LabRow, lab.id)
            if row is None:
                session.add(LabRow(id=lab.id, style_id=lab.style_id, payload_json=lab.model_dump_json(),
                                   status=lab.status))
            else:
                row.payload_json, row.status, row.style_id = lab.model_dump_json(), lab.status, lab.style_id
            session.commit()
        return lab

    def get(self, lab_id: str) -> Optional[LabStyle]:
        with SessionLocal() as session:
            row = session.get(LabRow, lab_id)
            return LabStyle.model_validate_json(row.payload_json) if row else None

    def by_style(self, style_id: str) -> Optional[LabStyle]:
        with SessionLocal() as session:
            row = session.query(LabRow).filter(LabRow.style_id == style_id).first()
            return LabStyle.model_validate_json(row.payload_json) if row else None

    def list_recent(self, limit: int = 100) -> list[LabStyle]:
        with SessionLocal() as session:
            rows = session.query(LabRow).order_by(LabRow.created_at.desc()).limit(limit).all()
            return [LabStyle.model_validate_json(r.payload_json) for r in rows]

    def saved(self) -> list[LabStyle]:
        with SessionLocal() as session:
            rows = session.query(LabRow).filter(LabRow.status == "saved").order_by(LabRow.created_at.desc()).all()
            return [LabStyle.model_validate_json(r.payload_json) for r in rows]

    def delete(self, lab_id: str) -> None:
        with SessionLocal() as session:
            row = session.get(LabRow, lab_id)
            if row is not None:
                session.delete(row)
                session.commit()
        shutil.rmtree(lab_dir(lab_id, create=False), ignore_errors=True)


def lab_dir(lab_id: str, *, create: bool = True) -> Path:
    path = (config.settings.studio_dir / "_lab" / lab_id).resolve()
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


lab_store = LabStore()


def _set(lab: LabStyle, status: Status, detail: str = "", **fields) -> LabStyle:
    lab.status, lab.stage_detail = status, detail
    for key, value in fields.items():
        setattr(lab, key, value)
    return lab_store.save(lab)


# ---------------------------------------------------------------- 1. scan + contact sheet

def speech_rate(video: Path) -> dict[str, Any]:
    """How fast and how much the reference talks. The words themselves are thrown away."""
    import subprocess
    import tempfile

    from orchestrator.studio.transcribe import TranscribeError, transcribe

    with tempfile.TemporaryDirectory() as tmp:
        clip = Path(tmp) / "voice.wav"  # the rate needs a sample, not the whole reel
        try:
            subprocess.run([media._tool("ffmpeg"), "-v", "error", "-y", "-i", str(video), "-t", str(SPEECH_SAMPLE),
                            "-vn", "-ac", "1", "-ar", "16000", str(clip)], check=True, timeout=120)
            words, language = transcribe(clip, "", timeout=600)
        except (TranscribeError, OSError, ValueError, subprocess.SubprocessError):
            return {"has_voice": False}
    if len(words) < 6:
        return {"has_voice": False}
    talk = sum(max(0.0, w.end - w.start) for w in words)
    span = words[-1].end - words[0].start
    return {"has_voice": True, "words_per_sec": round(len(words) / max(span, 0.1), 2),
            "speech_share": round(min(1.0, talk / max(span, 0.1)), 2), "language": language}


def contact_sheet(video: Path, moments: list[dict], out_dir: Path) -> tuple[list[dict], str]:
    """One frame per moment, tiled into sheet.jpg with its time and why it was picked."""
    from PIL import Image, ImageDraw

    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    kept: list[dict] = []
    for n, m in enumerate(moments):
        rel = f"frames/{n:02d}.jpg"
        try:
            media.extract_frame(video, m["t"], out_dir / rel, THUMB_W)
        except media.MediaError:
            continue
        kept.append({**m, "frame": rel})
    if not kept:
        return kept, ""
    thumbs = [Image.open(out_dir / m["frame"]).convert("RGB") for m in kept]
    tw, th = THUMB_W, max(t.height for t in thumbs)
    label = 22
    rows = (len(thumbs) + SHEET_COLS - 1) // SHEET_COLS
    sheet = Image.new("RGB", (SHEET_COLS * tw + (SHEET_COLS + 1) * 6, rows * (th + label) + (rows + 1) * 6),
                      (18, 18, 20))
    draw = ImageDraw.Draw(sheet)
    for i, (m, t) in enumerate(zip(kept, thumbs)):
        x = 6 + (i % SHEET_COLS) * (tw + 6)
        y = 6 + (i // SHEET_COLS) * (th + label + 6)
        sheet.paste(t, (x, y))
        tag = f"{m['t']:.1f}s  {'cut' if m['kind'] == 'cut' else 'move' if m['kind'] == 'move' else 'open'}"
        draw.text((x + 4, y + th + 5), tag, fill=(230, 230, 230) if m["kind"] == "cut" else (160, 170, 190))
    sheet.save(out_dir / "sheet.jpg", quality=86)
    return kept, "sheet.jpg"


# ---------------------------------------------------------------- 2. read: the draft recipe

def _hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) != 6:
        return (128, 128, 128)
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _hue(rgb: tuple[int, int, int]) -> float:
    import colorsys

    return colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[0] * 360


def nearest_skin(look: dict[str, Any]) -> str:
    """The built-in look closest to the reference: background brightness first, then accent colour."""
    from orchestrator.studio.styles import STYLES

    bright = float(look.get("brightness", 0.3))
    accent = _hex_rgb(look["accent"]) if look.get("accent") else None
    best, best_score = "kinetic", 9e9
    for sid, style in STYLES.items():
        lum = sum((0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255
                  for c in (_hex_rgb(style["colors"]["bg1"]), _hex_rgb(style["colors"]["bg2"]))) / 2
        score = abs(lum - bright) * 2.0
        if accent is not None:
            dh = abs(_hue(accent) - _hue(_hex_rgb(style["colors"]["accent"])))
            score += min(dh, 360 - dh) / 180 * 0.6
        if score < best_score:
            best, best_score = sid, score
    return best


def guess_section(s: dict[str, Any], speech: dict[str, Any]) -> tuple[str, str]:
    t, cuts, still, motion = s["typical_shot"], s["cuts_per_10s"], s["still_share"], s["motion"]
    if t >= 8:
        return "tutorial", f"shots last {t:.0f}s, like long screen or desk takes"
    if still < 0.05 and motion >= 8:
        return "talking_head", "the frame never sits still, like a handheld camera on a speaker"
    if still >= 0.5:
        return "story", f"{still:.0%} of frames are still pictures, like an illustrated story"
    if cuts >= 4.5:
        return "promo", f"{cuts:.1f} cuts every 10 s, a fast promo rhythm"
    return "faceless", "steady cuts between pictures and cards with a narrator"


SHORT = {"talking_head": "talking head", "tutorial": "tutorial", "story": "story", "promo": "promo",
         "faceless": "explainer"}
MODES = {"talking_head": ["talking_head"], "tutorial": ["talking_head", "voiceover"],
         "story": ["voiceover", "broll"], "promo": ["talking_head", "voiceover", "broll"],
         "faceless": ["voiceover", "broll"]}
FOOTAGE = {"talking_head": "you talking to camera",
           "tutorial": "a screen recording or desk take with your voice",
           "story": "a voice recording, plus photos or clips if you have them",
           "promo": "a short talking-head take or voiceover, plus product clips",
           "faceless": "a voice recording or a prompt, plus B-roll if you have it"}
RULES = {"talking_head": "the face carries it; cards and zooms only land on the words that matter",
         "tutorial": "long steady takes; the pace comes from zooms and text, not from cuts",
         "story": "a new picture for every beat of the story, moving slowly while the voice leads",
         "promo": "something new every beat; nothing holds long enough to get old",
         "faceless": "pictures and cards take turns behind one steady narrator"}


def _shots(section: str, s: dict[str, Any]) -> dict[str, Any]:
    fast = s["cuts_per_10s"] >= 4.5
    moving = s["motion"] >= 6
    cameras = ["punch", "push", "hold"] if fast or moving else ["push", "hold"]
    if section == "talking_head":
        return {"opener": "popin", "cycle": ["face", "popin", "face", "split", "face", "pip"],
                "no_face_opener": "explainer", "no_face_cycle": ["broll", "explainer"],
                "broll_every": 3 if fast else 4, "cameras": cameras, "hits_every": 2 if fast else 3}
    if section == "promo":
        return {"opener": "popin", "cycle": ["face", "popin", "split", "face", "explainer", "pip"],
                "no_face_opener": "explainer", "no_face_cycle": ["broll", "explainer"],
                "broll_every": 3, "cameras": cameras, "hits_every": 2}
    if section == "story":
        return {"opener": "popin", "cycle": ["face", "broll", "face", "explainer"],
                "no_face_opener": "broll", "no_face_cycle": ["broll", "broll", "explainer"],
                "broll_every": 2, "cameras": ["push", "hold"], "hits_every": 4}
    if section == "tutorial":
        return {"opener": "popin", "cycle": ["face", "pip", "face", "explainer"],
                "no_face_opener": "explainer", "no_face_cycle": ["explainer", "broll"],
                "broll_every": 0, "cameras": ["push", "hold"], "hits_every": 4}
    return {"opener": "popin", "cycle": ["face", "split", "face", "explainer", "popin", "pip"],
            "no_face_opener": "explainer", "no_face_cycle": ["broll", "explainer"],
            "broll_every": 4, "cameras": cameras, "hits_every": 3}


def _moves(section: str, s: dict[str, Any]) -> list[dict[str, Any]]:
    fast = s["cuts_per_10s"] >= 4.5
    ease = "power4.out" if fast else "power3.out" if s["cuts_per_10s"] >= 2 else "sine.out"
    moves: list[dict[str, Any]] = [{"when": "line_start", "do": "caption.pop" if fast else "caption.highlight",
                                    "secs": 0.18 if fast else 0.3, "ease": ease,
                                    "note": "every line lands with its caption"}]
    if section in ("promo", "talking_head") or fast:
        moves.append({"when": "word:emphasis", "do": "block.bigword", "secs": 0.25, "ease": ease,
                      "note": "the key word slams in"})
    if fast and s["cuts_per_10s"] >= 6:
        moves.append({"when": "punch", "do": "block.flash", "secs": 0.12, "ease": "none",
                      "note": "a flash on the punchline"})
    if section in ("faceless", "promo", "talking_head"):
        moves.append({"when": "word:number", "do": "block.counter", "secs": 1.2, "ease": "power2.out",
                      "note": "spoken numbers count up"})
    if section in ("faceless", "tutorial", "promo"):
        moves.append({"when": "list", "do": "block.stack", "secs": 0.4, "ease": ease,
                      "note": "spoken lists stack up point by point"})
    if section == "story":
        moves.append({"when": "last_line", "do": "block.quote", "secs": 0.6, "ease": "sine.out",
                      "note": "the story ends on its line, underlined"})
    return moves


def rules_draft(found: dict[str, Any], look: dict[str, Any], speech: dict[str, Any], *, style_id: str,
                name: str = "") -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """A recipe from measurements alone. Every value says whether it was measured, estimated or guessed."""
    ev: list[dict[str, Any]] = []

    def note(field: str, value: Any, source: str, why: str) -> None:
        ev.append({"field": field, "value": value, "source": source, "why": why})

    t = max(0.3, float(found["typical_shot"]))
    cuts = len(found.get("cuts") or [])
    section, why = guess_section(found, speech)
    note("section", SECTION_NAMES[section], "guessed", why)
    lo = round(min(18.0, max(0.4, t * 0.75)), 1)
    hi = round(min(20.0, max(lo + 0.3, t * 1.3)), 1)
    longest = round(max(hi, min(20.0, float(found.get("longest_shot") or hi))), 1)
    note("pace.shot", f"{lo:g}-{hi:g} s", "measured", f"typical shot {t:.2f}s across {cuts} cuts "
                                                         f"({found['cuts_per_10s']:g} per 10 s)")
    note("pace.longest_shot", f"{longest:g} s", "measured", "the longest single shot in the reference")
    still = round(min(20.0, max(1.0, float(found.get("longest_still") or 3.0) * 1.1)), 1)
    note("pace.longest_still", f"{still:g} s", "measured", "the longest stretch where nothing moves")
    wps = float(speech.get("words_per_sec") or 0)
    if wps:
        note("speaking rate", f"{wps:g} words/s", "measured", "from the voice track (words not kept)")
    else:
        wps = 2.6
        note("speaking rate", "2.6 words/s", "guessed", "no clear voice in the reference; a typical narrator rate")
    line_words = int(min(16, max(2, round(wps * t * 1.1))))
    min_line = round(min(4.0, max(0.5, t * 0.7)), 1)
    note("pace.line_words", line_words, "estimated",
         f"about {t:.1f}s of speech per shot at {wps:g} words/s")
    max_pause = 0.25 if t < 1.6 or wps > 3.2 else 0.35 if t < 3 else 0.5 if t < 5 else 0.6
    note("pace.max_pause", f"{max_pause:g} s", "estimated", "faster cutting keeps fewer silences")
    words = 2 if t < 1.6 else 3 if t < 3 else 4 if t < 5 else 5
    band = look.get("caption_band", "none")
    preset = "boxed" if band != "none" and look.get("brightness", 0) > 0.45 else \
        "karaoke" if section == "story" else "minimal" if t >= 5 else "bold"
    note("captions", f"{preset}, {words} words", "estimated",
         f"text sits in the {band} part of the frame" if band != "none" else "no steady caption band found")
    warmth, sat, bright = look.get("warmth", 0), look.get("saturation", 0), look.get("brightness", 0)
    grade = "warm" if warmth > 0.06 else "cool" if warmth < -0.06 else "punch" if sat > 0.4 else \
        "film" if bright < 0.25 and sat < 0.12 else "clean"
    note("grade", grade, "estimated", f"warmth {warmth:+.2f}, colour {sat:.0%}, brightness {bright:.0%}")
    skin = nearest_skin(look)
    note("skin", skin, "estimated", "the built-in look nearest its background brightness and accent colour; "
                                    "swap it for your brand")
    fast = found["cuts_per_10s"] >= 4.5
    calm = t >= 4
    sound = {"layout_change": "none" if calm else "whoosh", "card": "none" if calm and section == "tutorial" else "pop",
             "punch": "tick" if fast else "none", "music_volume": 0.12 if section == "tutorial" else 0.14}
    note("sound", "whoosh on cuts" if sound["layout_change"] == "whoosh" else "quiet cuts", "guessed",
         "sound can't be read from pictures; matched to the pace")
    shots = _shots(section, found)
    note("shot order", " > ".join([shots["opener"], *shots["cycle"]]), "guessed",
         "a starting order for this kind of reel; edit it to match what you see")
    moves = _moves(section, found)
    label = pace_label_for(lo, hi)
    rule = f"{label} cuts about every {t:.1f}s: {RULES[section]}."
    never = {"talking_head": ["text over eyes or mouth", "two cards on screen at once"],
             "tutorial": ["cuts in the middle of a step", "text smaller than the captions"],
             "story": ["fast punch-ins during an emotional line", "two pictures on screen at once"],
             "promo": [f"one framing held longer than {longest:g}s", "slow fades"],
             "faceless": ["a frozen picture longer than " + f"{still:g}s", "two cards on screen at once"]}[section]
    data = {
        "id": style_id, "name": (name or f"My {label.lower()} {SHORT[section]}")[:60],
        "section": section, "modes": MODES[section], "footage": FOOTAGE[section], "fits": [],
        "rule": rule[:160], "shots": shots, "moves": moves,
        "pace": {"shot": [lo, hi], "longest_shot": longest, "longest_still": still, "max_pause": max_pause,
                 "line_words": line_words, "min_line": min_line},
        "captions": {"preset": preset, "words": words}, "sound": sound, "grade": grade, "never": never,
        "checks": ["every move starts on its word", f"a visual change every {lo:g}-{hi:g}s",
                   "readable with the sound off"],
        "skin": skin, "credits": "Learned in Elio Style Lab from a reference reel (measurements only).",
    }
    return data, ev


def pace_label_for(lo: float, hi: float) -> str:
    from orchestrator.studio.recipes import Pace

    return pace_label(Pace(shot=(lo, hi), longest_shot=max(hi, 8.0)))


READER_SPEC = """You are the Style Lab reader. You study the EDITING GRAMMAR of a short vertical video from a contact
sheet (frames at every cut and big move, labelled with their time) and its measurements, and you improve a draft
recipe so an editor can make NEW videos with the same grammar.

Describe grammar only: shot order, which frames and effects appear, how text and captions behave, camera moves,
pace. NEVER copy content: no names, handles, words or phrases from the video, no topics, faces, logos or brands.
Name the style with your own plain words (2-4 words).

Keep `pace` exactly as given: it was measured. Use only these values:
- sections: %(sections)s; modes: %(modes)s
- layouts (shots.cycle/opener): %(layouts)s; without a speaker only: %(faceless)s
- cameras: %(cameras)s; captions.preset: %(captions)s; grade: %(grades)s; skin: %(skins)s
- move.when: line_start, line_end, first_line, last_line, layout_change, card, list, punch, number,
  word:emphasis, word:number, word:keyword, word:longest, beat
- move.do: layout.<layout>, camera.<camera>, card.(pop|slide|drop|type|fade), caption.(highlight|pop|swap),
  sfx.(whoosh|pop|tick|riser), block.<layout or hit>. Hits: %(hits)s. A block.<layout> move needs when in
  %(frame_triggers)s.
- ease: none, hard, steps, or power1-4/back/expo/sine/circ/elastic with .in/.out/.inOut

Return only JSON: {"recipe": {the full recipe with the same keys as the draft}, "evidence": [{"field": str,
"source": "seen" | "guessed", "why": "what in the frames shows it (no content)"}]}"""


def reader_spec() -> str:
    from orchestrator.studio.styles import STYLES

    return READER_SPEC % {"sections": ", ".join(SECTIONS[:-1]), "modes": ", ".join(VIDEO_MODES[1:]),
                          "layouts": ", ".join(LAYOUTS), "faceless": ", ".join(FACELESS_LAYOUTS),
                          "cameras": ", ".join(CAMERAS), "captions": ", ".join(CAPTION_PRESETS),
                          "grades": ", ".join(GRADES), "skins": ", ".join(STYLES), "hits": ", ".join(HITS),
                          "frame_triggers": ", ".join(FRAME_TRIGGERS)}


async def model_draft(draft: dict[str, Any], found: dict, look: dict, speech: dict, sheet: Path,
                      model: str = "") -> tuple[Optional[dict[str, Any]], list[dict[str, Any]]]:
    """Ask a vision model to improve the rules draft from the contact sheet. None when it can't."""
    from orchestrator.llm import client as llm_mod

    client = llm_mod.llm_client
    if client.stub or not sheet.is_file():
        return None, []
    image = base64.b64encode(sheet.read_bytes()).decode()
    user = (f"Measurements: {json.dumps(found)}\nLook: {json.dumps(look)}\nVoice: {json.dumps(speech)}\n\n"
            f"Draft recipe (improve it; keep pace):\n{json.dumps(draft)}")
    try:
        parsed, _ = await client.chat_json(system=reader_spec(), user=user, model=model or None, temperature=0.3,
                                           role="specialist", required_keys=("recipe",), images=[image])
    except Exception:  # noqa: BLE001 - the rules draft is always usable
        return None, []
    recipe = parsed.get("recipe") if isinstance(parsed, dict) else None
    if not isinstance(recipe, dict):
        return None, []
    merged = {**draft, **{k: v for k, v in recipe.items() if k in draft}}
    merged["id"], merged["pace"], merged["credits"] = draft["id"], draft["pace"], draft["credits"]
    try:
        Recipe.model_validate(merged)
    except Exception:  # noqa: BLE001
        # keep the model's valid parts one section at a time
        merged = dict(draft)
        for key in ("name", "rule", "section", "modes", "footage", "fits", "shots", "moves", "captions", "sound",
                    "grade", "never", "checks", "skin"):
            if key in recipe:
                trial = {**merged, key: recipe[key]}
                try:
                    Recipe.model_validate(trial)
                    merged = trial
                except Exception:  # noqa: BLE001
                    continue
    ev = []
    for item in parsed.get("evidence") or []:
        if isinstance(item, dict) and item.get("field"):
            ev.append({"field": str(item["field"])[:40], "value": "", "why": str(item.get("why") or "")[:200],
                       "source": "seen" if item.get("source") == "seen" else "guessed"})
    return merged, ev[:16]


def to_yaml(data: dict[str, Any]) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=110)


async def learn(lab_id: str, video: Path) -> LabStyle:
    """Scan the reference, build its contact sheet, write the draft recipe. Deletes the video when done."""
    lab = lab_store.get(lab_id)
    if lab is None:
        raise KeyError(lab_id)
    folder = lab_dir(lab.id)
    try:
        lab = _set(lab, "scanning", "Measuring cuts, pace, motion and colour")
        found, look, moments = await asyncio.to_thread(scan_mod.scan_reference, video)
        if found.seconds < 3:
            raise media.MediaError("The reel is under 3 seconds; use a full reel.")
        lab = _set(lab, "scanning", "Making the contact sheet")
        kept, sheet = await asyncio.to_thread(contact_sheet, video, moments, folder)
        lab = _set(lab, "scanning", "Listening for the speaking rate")
        speech = await asyncio.to_thread(speech_rate, video)
        summary = found.summary()
        lab = _set(lab, "reading", "Writing the draft recipe", scan=summary, look=scan_mod.asdict(look),
                   moments=kept, sheet=sheet,
                   reference={"seconds": found.seconds, "speech": speech, "thirds": _thirds(found.shots)})
        data, ev = rules_draft(summary, lab.look, speech, style_id=lab.style_id,
                               name="" if lab.name == "My style" else lab.name)
        reader = "rules"
        from orchestrator.studio.crew import studio_crew

        director = studio_crew.get("director")
        better, seen = await model_draft(data, summary, lab.look, speech, folder / sheet, director.get("model", ""))
        if better is not None:
            data, reader = better, "model"
            ev = [e for e in ev if e["source"] == "measured"] + seen
        parse(to_yaml(data), lab.style_id)  # must be valid before it is shown
        return _set(lab, "drafted", "Draft ready: try it on footage", recipe=to_yaml(data), reader=reader,
                    evidence=ev, name=data["name"], error="")
    except Exception as exc:  # noqa: BLE001
        return _set(lab, "failed", "", error=str(exc)[:1000])
    finally:
        video.unlink(missing_ok=True)


# ---------------------------------------------------------------- 3. try: render the draft on footage

SAMPLE_SCRIPT = (
    "Most videos lose people in the first two seconds. Here is the fix. Start with the result, not the setup. "
    "Then show three things: the problem, the turn and the payoff. Keep every line short. Cut on the word, not "
    "on a timer. One channel went from 2,000 to 48,000 views in a month doing just this. The trick is not more "
    "effects. It is better timing. Try it on your next video, and watch the numbers move."
)
SAMPLE_BROLL = [  # generated in code (slow colour fields), no stock footage
    "gradients=s=720x1280:c0=0x14213d:c1=0xfca311:speed=0.03:type=linear:rate=30",
    "gradients=s=720x1280:c0=0x0b3d2e:c1=0x2ec4b6:c2=0xcbf3f0:nb_colors=3:speed=0.025:type=radial:rate=30",
    "gradients=s=720x1280:c0=0x3a0ca3:c1=0xf72585:speed=0.035:type=circular:rate=30",
    "gradients=s=720x1280:c0=0x1b263b:c1=0xe0e1dd:c2=0x778da9:nb_colors=3:speed=0.03:type=spiral:rate=30",
]


def sample_dir() -> Path:
    path = (config.settings.studio_dir / "_lab" / "_sample").resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_sample() -> tuple[Path, list, list[Path]]:
    """Our own sample: a generated voiceover (macOS speech) with its word timings, and 4 generated clips."""
    import subprocess

    from orchestrator.studio import voice
    from orchestrator.studio.schemas import Word
    from orchestrator.studio.transcribe import transcribe

    root = sample_dir()
    audio, words_file = root / "voice.m4a", root / "words.json"
    if not audio.is_file() or not words_file.is_file():
        if voice.resolve_provider() != "say":
            raise media.MediaError("The sample voice needs macOS speech. Try the style on one of your own videos.")
        wav = root / "voice.wav"
        voice._say_to_wav(SAMPLE_SCRIPT, wav)
        media.normalize_audio(wav, audio)
        wav.unlink(missing_ok=True)
        words, _ = transcribe(audio, "en", timeout=600)
        words_file.write_text(json.dumps([w.model_dump() for w in words]))
    clips: list[Path] = []
    for n, source in enumerate(SAMPLE_BROLL):
        out = root / f"broll{n}.mp4"
        if not out.is_file():
            subprocess.run([media._tool("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", source, "-t", "6",
                            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", str(out)],
                           check=True, timeout=300)
        clips.append(out)
    words = [Word(**w) for w in json.loads(words_file.read_text())]
    return audio, words, clips


def _link(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def footage_choices() -> list[dict[str, Any]]:
    """What a style can be tried on: our sample, or any of the creator's edited videos."""
    from orchestrator.studio import store as store_mod

    out = [{"id": "sample", "title": "Elio sample voiceover (30 s, generated clips)", "mode": "voiceover"}]
    for reel in store_mod.reel_store.list_recent(100):
        if reel.lab or reel.edit is None or not reel.edit.words or reel.mode == "faceless":
            continue
        out.append({"id": reel.id, "title": reel.prompt[:80], "mode": reel.mode,
                    "seconds": round(reel.duration_sec or 0, 1)})
    return out


def _try_reel(lab: LabStyle, recipe: Recipe, footage: str):
    """A hidden reel that carries the draft style: the sample, or a copy of one of the creator's videos."""
    from orchestrator.studio import store as store_mod
    from orchestrator.studio.schemas import Asset, Edit, Reel, ReelStatus

    reel = Reel(prompt=f"Style Lab: {recipe.name}", style=lab.style_id, lab=lab.id, status=ReelStatus.editing)
    project = store_mod.project_dir(reel.id)
    if footage == "sample":
        audio, words, clips = ensure_sample()
        reel.mode = "voiceover"
        _link(audio, project / "media/as_sample.m4a")
        reel.assets.append(Asset(id="as_sample", kind="audio", role="source", name="Sample voice",
                                 path="media/as_sample.m4a", duration=words[-1].end + 0.6, has_audio=True))
        for n, clip in enumerate(clips):
            aid = f"as_gen{n}"
            _link(clip, project / f"media/{aid}.mp4")
            reel.assets.append(Asset(id=aid, kind="video", role="broll", name=f"Generated clip {n + 1}",
                                     path=f"media/{aid}.mp4", duration=6.0, width=720, height=1280))
        reel.edit = Edit(source="as_sample", language="en", words=words)
    else:
        src = store_mod.reel_store.get(footage)
        if src is None or src.edit is None or not src.edit.words or src.lab:
            raise media.MediaError("Pick one of your edited videos (or the sample).")
        reel.mode = src.mode
        src_root = store_mod.project_dir(src.id)
        for a in src.assets:
            if a.path and (src_root / a.path).is_file():
                _link(src_root / a.path, project / a.path)
        reel.assets = [a.model_copy() for a in src.assets]
        reel.edit = Edit(source=src.edit.source, language=src.edit.language,
                         words=[w.model_copy() for w in src.edit.words], music=src.edit.music,
                         cut_fillers=src.edit.cut_fillers)
    return reel


async def _plan(reel, recipe: Recipe) -> None:
    """Lay the lines out with the draft style (rule-based, or the Director model when one is set)."""
    from orchestrator.studio import edit as edit_mod
    from orchestrator.studio.crew import studio_crew
    from orchestrator.studio.editor_pipeline import apply_recipe_defaults

    broll = [a for a in reel.assets if a.role == "broll"]
    director = studio_crew.get("director")
    reel.edit.lines = await edit_mod.direct(reel.edit.words, reel.mode, broll, recipe,
                                            director["instructions"], director["model"])
    apply_recipe_defaults(reel.edit, recipe, generated_voice=False)
    reel.edit.sfx = True


METRICS = [  # what a match compares: (key, label, unit, weight, how, group)
    # pace is the style's grammar; motion and stillness also depend on the footage; the look on the skin
    ("typical_shot", "Typical shot", "s", 0.35, "ratio", "pace"),
    ("cuts_per_10s", "Cuts per 10 s", "", 0.35, "ratio", "pace"),
    ("still_share", "Still frames", "%", 0.10, "diff", "footage"),
    ("motion", "Motion", "", 0.05, "ratio", "footage"),
    ("brightness", "Brightness", "%", 0.075, "diff", "look"),
    ("saturation", "Colour", "%", 0.075, "diff", "look"),
]


def _thirds(shots: list[float]) -> list[float]:
    """Median shot length in the first, middle and last third of a video."""
    total = sum(shots)
    if not shots or total <= 0:
        return [0, 0, 0]
    out, t, parts = [], 0.0, [[], [], []]
    for s in shots:
        mid = t + s / 2
        parts[min(2, int(mid / total * 3))].append(s)
        t += s
    for p in parts:
        p = sorted(p)
        out.append(round(p[len(p) // 2], 2) if p else 0.0)
    return out


def match(ref: dict[str, Any], ref_look: dict[str, Any], got: dict[str, Any], got_look: dict[str, Any],
          recipe: Recipe, ref_thirds: Optional[list[float]] = None, got_thirds: Optional[list[float]] = None) -> dict:
    """How close a test render is to the reference, metric by metric, with plain notes."""
    both = {**ref, **ref_look}, {**got, **got_look}
    parts, total = [], 0.0
    for key, label, unit, weight, how, group in METRICS:
        a, b = float(both[0].get(key) or 0), float(both[1].get(key) or 0)
        if how == "ratio":
            score = 1.0 if a == b == 0 else min(a, b) / max(a, b) if max(a, b) > 0 else 0.0
        else:
            score = max(0.0, 1 - abs(a - b) * 2.5)
        total += weight * score
        parts.append({"key": key, "label": label, "unit": unit, "ref": round(a, 2), "got": round(b, 2),
                      "score": round(score * 100), "group": group})
    notes: list[str] = []
    rt, gt = float(ref["typical_shot"]), float(got["typical_shot"])
    if gt > rt * 1.2:
        notes.append(f"Shots run long: {gt:.1f}s against {rt:.1f}s in the reference.")
    elif gt < rt * 0.8:
        notes.append(f"Shots run short: {gt:.1f}s against {rt:.1f}s in the reference.")
    if ref_thirds and got_thirds and gt and rt:
        names = ("opening", "middle", "ending")
        worst = max(range(3), key=lambda i: (got_thirds[i] / ref_thirds[i]) if ref_thirds[i] else 0)
        if ref_thirds[worst] and got_thirds[worst] / ref_thirds[worst] > 1.35:
            notes.append(f"Shots are a bit long in the {names[worst]} ({got_thirds[worst]:.1f}s against "
                         f"{ref_thirds[worst]:.1f}s).")
    if float(got.get("still_share", 0)) > float(ref.get("still_share", 0)) + 0.2:
        notes.append("The picture sits still more often than the reference. That is partly the footage: "
                     "moving clips or a talking head will close the gap.")
    lo, hi = recipe.pace.shot
    within = lo * 0.9 <= gt <= hi * 1.1
    if not within:
        notes.append(f"Outside the style's pace range of {lo:g}-{hi:g}s per shot.")
    pace_score = round(sum(p["score"] for p in parts if p["group"] == "pace") / 2)
    return {"score": round(total * 100), "pace_score": pace_score, "parts": parts, "notes": notes,
            "within_pace": within, "pace": [lo, hi], "shot": gt}


MAX_STEP = 1.6


def revise(recipe: Recipe, result: dict, ref: dict[str, Any], got: dict[str, Any]) -> tuple[Recipe, list[str]]:
    """One automatic pass on the numbers that set the pace. Returns the new recipe and what changed."""
    data = recipe.model_dump(mode="json")
    changes: list[str] = []
    ratio = float(got["typical_shot"]) / max(float(ref["typical_shot"]), 0.1)
    step = min(max(ratio, 1 / MAX_STEP), MAX_STEP)  # one pass moves the numbers at most this far
    pace, shots = data["pace"], data["shots"]
    if ratio > 1.15:  # too slow: shorter lines, more hits, punchier camera
        new_words = max(2, min(pace["line_words"] - 1, round(pace["line_words"] / step)))
        new_min = round(max(0.5, min(pace["min_line"] - 0.1, pace["min_line"] / step)), 1)
        changes.append(f"lines end after {new_words} words (was {pace['line_words']}) and can be "
                       f"{new_min:g}s short (was {pace['min_line']:g}s)")
        pace["line_words"], pace["min_line"] = new_words, new_min
        if shots["hits_every"] > 1:
            shots["hits_every"] -= 1
            changes.append(f"an effect every {shots['hits_every']} lines" if shots["hits_every"] > 1 else "an effect on every line")
        if "punch" not in shots["cameras"]:
            shots["cameras"] = ["punch", *shots["cameras"]]
            changes.append("punch-ins added")
    elif ratio < 0.85:  # too fast: longer lines, fewer hits
        new_words = min(16, max(pace["line_words"] + 1, round(pace["line_words"] / step)))
        new_min = round(min(4.0, max(pace["min_line"] + 0.1, pace["min_line"] / step)), 1)
        changes.append(f"lines run to {new_words} words (was {pace['line_words']}) and at least {new_min:g}s")
        pace["line_words"], pace["min_line"] = new_words, new_min
        if shots["hits_every"] < 12:
            shots["hits_every"] += 1
            changes.append(f"an effect every {shots['hits_every']} lines" if shots["hits_every"] > 1 else "an effect on every line")
    if float(got.get("still_share", 0)) > float(ref.get("still_share", 0)) + 0.2 and "push" not in shots["cameras"]:
        shots["cameras"] = [*shots["cameras"], "push"]
        changes.append("slow push-ins so the picture keeps moving")
    if not changes:
        return recipe, []
    return Recipe.model_validate(data), changes


async def _render_and_scan(reel, lab: LabStyle, recipe: Recipe, label: str) -> tuple[Any, dict, dict]:
    from orchestrator.studio import store as store_mod
    from orchestrator.studio.editor_pipeline import render_edit
    from orchestrator.studio.schemas import ReelStatus

    store_mod.reel_store.save(reel)
    lab = _set(lab, "trying", f"Rendering {label}")
    reel = await render_edit(reel.id, "prototype")
    if reel.status == ReelStatus.failed or not reel.video_path:
        raise media.MediaError(f"The test render failed: {reel.error[:300]}")
    lab = _set(lab, "trying", f"Scanning {label}")
    rgb = await asyncio.to_thread(scan_mod._frames, Path(reel.video_path), rgb=True)
    gray = rgb.mean(axis=3)
    found = scan_mod.fingerprint(gray)
    return reel, found, scan_mod.asdict(scan_mod.look(rgb))


async def try_style(lab_id: str, footage: str = "sample", *, auto_revise: bool = True) -> LabStyle:
    """Render the draft on footage, scan it, score it against the reference, and revise once if it's off."""
    lab = lab_store.get(lab_id)
    if lab is None:
        raise KeyError(lab_id)
    try:
        recipe = parse(lab.recipe, lab.style_id)
        lab = _set(lab, "trying", "Laying out the test cut")
        reel = await asyncio.to_thread(_try_reel, lab, recipe, footage)
        await _plan(reel, recipe)
        ref = lab.scan
        ref_thirds = lab.reference.get("thirds")
        reel, found, look = await _render_and_scan(reel, lab, recipe, "the test")
        got = found.summary()
        result = match(ref, lab.look, got, look, recipe, ref_thirds, _thirds(found.shots))
        n = len(lab.tries) + 1
        attempt = {"n": n, "reel_id": reel.id, "media_token": reel.media_token,
                   "video": _keep_video(reel, n),
                   "footage": footage, "scan": got, "look": look, "match": result, "revision": [],
                   "at": utc_now()}
        lab = lab_store.get(lab.id) or lab
        lab.tries.append(attempt)
        lab = lab_store.save(lab)
        if auto_revise and (not result["within_pace"] or result["pace_score"] < 85):
            better, changes = revise(recipe, result, ref, got)
            if changes:
                lab = _set(lab, "trying", "Revising the pace and trying again", recipe=to_yaml(
                    better.model_dump(mode="json", exclude_defaults=False)))
                await _plan(reel, better)  # the same footage, laid out again with the revised numbers
                reel, found2, look2 = await _render_and_scan(reel, lab, better, "the revision")
                got2 = found2.summary()
                result2 = match(ref, lab.look, got2, look2, better, ref_thirds, _thirds(found2.shots))
                lab = lab_store.get(lab.id) or lab
                lab.tries.append({**attempt, "n": len(lab.tries) + 1, "scan": got2, "look": look2,
                                  "match": result2, "revision": changes, "at": utc_now(),
                                  "video": _keep_video(reel, len(lab.tries) + 1)})
                lab = lab_store.save(lab)
        lab = lab_store.get(lab.id) or lab
        best = lab.tries[-1]["match"]
        detail = (f"{best['score']}% match" + (", within its pace range" if best["within_pace"] else
                                               ", outside its pace range"))
        return _set(lab, "saved" if lab.reference.get("was_saved") else "ready", detail, error="")
    except Exception as exc:  # noqa: BLE001
        lab = lab_store.get(lab_id) or lab
        return _set(lab, "drafted" if lab.recipe else "failed", "", error=str(exc)[:1000])


def _keep_video(reel, n: int) -> str:
    """Copy the render to its own name, so a revision doesn't replace the try before it."""
    src = Path(reel.video_path)
    dst = src.with_name(f"lab_try{n}.mp4")
    shutil.copy2(src, dst)
    return dst.relative_to(src.parents[1]).as_posix()


# ---------------------------------------------------------------- 4. edit and save

def set_recipe(lab: LabStyle, text: str) -> LabStyle:
    """Save a hand-edited recipe. The id stays the lab's own; anything invalid raises RecipeError."""
    data = yaml.safe_load(text) if text.strip() else None
    if not isinstance(data, dict):
        raise RecipeError("The recipe must be a YAML mapping")
    data["id"] = lab.style_id
    recipe = parse(to_yaml(data), lab.style_id)
    lab.recipe, lab.name = to_yaml(data), recipe.name
    return lab_store.save(lab)


def save_style(lab: LabStyle, name: str = "") -> LabStyle:
    if not lab.recipe:
        raise RecipeError("There is no draft to save yet")
    if name.strip():
        data = yaml.safe_load(lab.recipe)
        data["name"] = re.sub(r"\s+", " ", name.strip())[:60]
        lab.recipe, lab.name = to_yaml(data), data["name"]
    parse(lab.recipe, lab.style_id)
    lab.reference["was_saved"] = True
    lab.status, lab.stage_detail = "saved", "In My styles"
    return lab_store.save(lab)


def public(lab: LabStyle) -> dict[str, Any]:
    return lab.model_dump() | lab.summary()
