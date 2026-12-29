"""Voiceover per scene and approximate word timings.

Providers: "say" (macOS built-in speech, no downloads) and "none" (silent, timed by reading speed).
Word timings are proportional to word length inside each scene's audio; Whisper alignment can replace this.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Optional

from orchestrator import config
from orchestrator.studio.schemas import SceneTiming, Storyboard

SAMPLE_RATE = 24000
SCENE_PAD_SEC = 0.35
MIN_SCENE_SEC = 1.8
WORDS_PER_SEC_SILENT = 2.7


def resolve_provider() -> str:
    from orchestrator.studio.crew import studio_crew

    try:
        if not studio_crew.active("narrator"):
            return "none"
    except Exception:  # noqa: BLE001 - crew settings unavailable (no Redis): fall back to env settings
        pass
    choice = (config.settings.studio_voice or "auto").lower()
    has_say = bool(shutil.which("say") and shutil.which("afconvert"))
    if choice == "say":
        if not has_say:
            raise RuntimeError("STUDIO_VOICE=say needs macOS `say` and `afconvert`.")
        return "say"
    if choice == "none":
        return "none"
    return "say" if has_say else "none"


def _words(text: str) -> list[str]:
    return [w for w in re.split(r"\s+", text.strip()) if w]


_VOICES: Optional[set[str]] = None


def available_voices() -> set[str]:
    global _VOICES
    if _VOICES is None:
        try:
            out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=20).stdout
            _VOICES = {m.group(1).strip() for m in re.finditer(r"^(.*?)\s+[a-z]{2,3}_[A-Z0-9]{2,3}\s+#", out, re.M)}
        except (OSError, subprocess.SubprocessError):
            _VOICES = set()
    return _VOICES


def pick_voice(style_id: str = "") -> tuple[str, int]:
    """Narrator voice: Agents page setting, else the style's voice, else STUDIO_SAY_VOICE."""
    from orchestrator.studio.crew import studio_crew
    from orchestrator.studio.styles import get_style

    s = config.settings
    rate = s.studio_say_rate
    chosen = ""
    try:
        narrator = studio_crew.get("narrator")["settings"]
        chosen = (narrator.get("voice") or "").strip()
        rate = int(narrator.get("rate") or rate)
    except Exception:  # noqa: BLE001
        pass
    candidates = [chosen, (get_style(style_id).get("voice") or {}).get("say", ""), s.studio_say_voice]
    voices = available_voices()
    rate = max(120, min(rate, 300))
    for name in candidates:
        if not name:
            continue
        if not voices or name in voices:
            return name, rate
        # macOS often lists variants such as "Rishi (English (India))"; match on the base name.
        variant = sorted(v for v in voices if v.startswith(f"{name} ("))
        if variant:
            return variant[0], rate
    return s.studio_say_voice, rate


HINDI_VOICES = ("Lekha", "Kiyara", "Aman")
OTHER_VOICES = ("Daniel", "Samantha", "Karen", "Rishi", "Moira", "Tessa")


def cast(board: Storyboard, first: str) -> dict[int, str]:
    """A voice for each speaker: the narrator's own for the first, clearly different ones for the rest."""
    has = available_voices()
    text = " ".join(s.voiceover for s in board.scenes)
    hindi = len(re.findall(r"[\u0900-\u097F]", text)) > len(text) * 0.3
    pool = [v for v in (HINDI_VOICES if hindi else (first, *OTHER_VOICES))
            for v in [v if v in has else next((x for x in sorted(has) if x.startswith(f"{v} (")), "")] if v]
    pool = list(dict.fromkeys(pool)) or [first]
    return {n: pool[k % len(pool)] for k, n in enumerate(sorted({s.speaker for s in board.scenes}))}


def _say_to_wav(text: str, out: Path, voice_name: str = "", rate: int = 0) -> None:
    aiff = out.with_suffix(".aiff")
    s = config.settings
    subprocess.run(["say", "-v", voice_name or s.studio_say_voice, "-r", str(rate or s.studio_say_rate),
                    "-o", str(aiff), text],
                   check=True, capture_output=True, timeout=120)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", f"LEI16@{SAMPLE_RATE}", "-c", "1", str(aiff), str(out)],
                   check=True, capture_output=True, timeout=120)
    aiff.unlink(missing_ok=True)


def _wav_seconds(path: Path) -> float:
    with wave.open(str(path)) as w:
        return w.getnframes() / float(w.getframerate())


def _word_times(words: list[str], start: float, speech: float) -> list[tuple[str, float, float]]:
    weights = [max(len(re.sub(r"\W", "", w)), 2) + 1 for w in words]
    total = sum(weights) or 1
    t = start
    out = []
    for word, weight in zip(words, weights):
        span = speech * weight / total
        out.append((word, round(t, 3), round(t + span, 3)))
        t += span
    return out


def synthesize(board: Storyboard, project: Path, style_id: str = "", *, pad: float = SCENE_PAD_SEC,
               shortest: float = MIN_SCENE_SEC) -> tuple[str, list[SceneTiming], float]:
    """Write audio/voice.wav (if voiced) and return (provider, timings, total seconds)."""
    provider = resolve_provider()
    voice_name, rate = pick_voice(style_id) if provider == "say" else ("", 0)
    voices = cast(board, voice_name) if provider == "say" else {}
    audio_dir = project / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    timings: list[SceneTiming] = []
    clips: list[Path] = []
    cursor = 0.0
    for index, scene in enumerate(board.scenes):
        words = _words(scene.voiceover or scene.headline)
        if provider == "say":
            clip = audio_dir / f"scene_{index:02d}.wav"
            _say_to_wav(" ".join(words), clip, voices.get(scene.speaker, voice_name), rate)
            speech = _wav_seconds(clip)
            clips.append(clip)
        else:
            speech = len(words) / WORDS_PER_SEC_SILENT
        duration = round(max(shortest, speech + pad), 3)
        timings.append(SceneTiming(start=round(cursor, 3), duration=duration,
                                   words=_word_times(words, cursor + 0.1, speech)))
        cursor += duration
    total = round(cursor, 3)
    if provider == "say":
        _concat_with_padding(clips, timings, audio_dir / "voice.wav")
        for clip in clips:
            clip.unlink(missing_ok=True)
    return provider, timings, total


def _concat_with_padding(clips: list[Path], timings: list[SceneTiming], out: Path) -> None:
    with wave.open(str(out), "wb") as dst:
        dst.setnchannels(1)
        dst.setsampwidth(2)
        dst.setframerate(SAMPLE_RATE)
        for clip, timing in zip(clips, timings):
            with wave.open(str(clip)) as src:
                frames = src.readframes(src.getnframes())
            lead = int(0.1 * SAMPLE_RATE)
            body_frames = len(frames) // 2
            tail = max(int(timing.duration * SAMPLE_RATE) - lead - body_frames, 0)
            dst.writeframes(b"\x00\x00" * lead + frames + b"\x00\x00" * tail)


def silent_timings(board: Storyboard, *, min_scene: float = MIN_SCENE_SEC) -> tuple[list[SceneTiming], float]:
    """Scene and word timings at reading speed, with no audio."""
    timings, cursor = [], 0.0
    for scene in board.scenes:
        words = _words(scene.voiceover or scene.headline)
        speech = len(words) / WORDS_PER_SEC_SILENT
        duration = round(max(min_scene, speech + SCENE_PAD_SEC), 3)
        timings.append(SceneTiming(start=round(cursor, 3), duration=duration,
                                   words=_word_times(words, cursor + 0.1, speech)))
        cursor += duration
    return timings, round(cursor, 3)
