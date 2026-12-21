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

from orchestrator import config
from orchestrator.studio.schemas import SceneTiming, Storyboard

SAMPLE_RATE = 24000
SCENE_PAD_SEC = 0.35
MIN_SCENE_SEC = 1.8
WORDS_PER_SEC_SILENT = 2.7


def resolve_provider() -> str:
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


def _say_to_wav(text: str, out: Path) -> None:
    aiff = out.with_suffix(".aiff")
    s = config.settings
    subprocess.run(["say", "-v", s.studio_say_voice, "-r", str(s.studio_say_rate), "-o", str(aiff), text],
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


def synthesize(board: Storyboard, project: Path) -> tuple[str, list[SceneTiming], float]:
    """Write audio/voice.wav (if voiced) and return (provider, timings, total seconds)."""
    provider = resolve_provider()
    audio_dir = project / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    timings: list[SceneTiming] = []
    clips: list[Path] = []
    cursor = 0.0
    for index, scene in enumerate(board.scenes):
        words = _words(scene.voiceover or scene.headline)
        if provider == "say":
            clip = audio_dir / f"scene_{index:02d}.wav"
            _say_to_wav(" ".join(words), clip)
            speech = _wav_seconds(clip)
            clips.append(clip)
        else:
            speech = len(words) / WORDS_PER_SEC_SILENT
        duration = round(max(MIN_SCENE_SEC, speech + SCENE_PAD_SEC), 3)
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
