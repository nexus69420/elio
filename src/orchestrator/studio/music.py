"""Elio's own background music, played by code: no samples and nobody else's recordings, so it is free to use anywhere.

Every track is a loop that joins onto itself without a gap, quiet in the middle where a voice sits.
"""
from __future__ import annotations

import math
import shutil
import threading
import wave
from pathlib import Path

from orchestrator import config
from orchestrator.studio.blocks.base import esc
from orchestrator.studio.schemas import Asset

RATE = 44100
VERSION = 1  # raise it when a track changes, so old copies are made again
_making = threading.Lock()

# bpm, chords (one a bar, semitones from the root), and who plays. Steps are sixteenths of a bar.
TRACKS: dict[str, dict] = {
    "soft-keys": {"name": "Soft keys", "mood": "Calm, for stories and advice", "bpm": 76, "root": 48, "swing": 0.0,
                  "chords": [(0, 4, 7, 11), (9, 12, 16, 19), (5, 9, 12, 16), (7, 11, 14, 17)], "keys": "electric",
                  "comp": [0, 6, 10], "bass": [0, 10], "melody": [(0, 2), (3, 6), (6, 12), (2, 14)], "kick": [], "snare": [], "hat": [], "pad": 0.5},
    "late-lofi": {"name": "Late lo-fi", "mood": "Relaxed beat, for everyday talk", "bpm": 82, "root": 45, "swing": 0.32,
                  "chords": [(0, 3, 7, 10), (5, 8, 12, 15), (10, 14, 17, 20), (3, 7, 10, 14)], "keys": "electric",
                  "comp": [0, 7], "bass": [0, 7, 10], "melody": [(2, 4), (1, 7), (3, 11)], "kick": [0, 7, 10], "snare": [4, 12], "hat": range(0, 16, 2), "pad": 0.25},
    "sunny-pluck": {"name": "Sunny pluck", "mood": "Bright and light, for tips and how-tos", "bpm": 108, "root": 48, "swing": 0.0,
                    "chords": [(0, 4, 7, 12), (7, 11, 14, 19), (9, 12, 16, 21), (5, 9, 12, 17)], "keys": "pluck",
                    "comp": [0, 3, 6, 8, 11, 14], "bass": [0, 6, 8], "melody": [(3, 0), (2, 4), (1, 8), (2, 12)], "kick": [0, 8], "snare": [4, 12], "hat": range(2, 16, 4), "pad": 0.15},
    "steady-drive": {"name": "Steady drive", "mood": "Focused and modern, for tech and money", "bpm": 112, "root": 45, "swing": 0.0,
                     "chords": [(0, 3, 7, 12), (0, 3, 7, 12), (8, 12, 15, 20), (10, 14, 17, 22)], "keys": "pulse",
                     "comp": range(0, 16, 2), "bass": range(0, 16, 2), "melody": [], "kick": [0, 4, 8, 12], "snare": [4, 12], "hat": range(2, 16, 4), "pad": 0.35},
    "slow-wonder": {"name": "Slow wonder", "mood": "Wide and curious, for facts and history", "bpm": 66, "root": 50, "swing": 0.0,
                    "chords": [(0, 7, 12, 16), (9, 16, 19, 24), (5, 12, 16, 21), (7, 14, 19, 23)], "keys": "bell",
                    "comp": [0, 4, 8, 12], "bass": [0], "melody": [(3, 2), (2, 10)], "kick": [], "snare": [], "hat": [], "pad": 1.0},
    "tabla-walk": {"name": "Tabla walk", "mood": "Playful Indian groove, for comedy and food", "bpm": 96, "root": 50, "swing": 0.0,
                   "chords": [(0, 7, 12, 16), (0, 7, 12, 17), (5, 12, 17, 21), (0, 7, 12, 16)], "keys": "pluck",
                   "comp": [0, 3, 6, 10, 12], "bass": [0, 8], "melody": [(2, 2), (3, 5), (1, 9), (2, 14)], "kick": [], "snare": [], "hat": [], "tabla": True, "pad": 0.3},
}
BARS = 8


def public() -> list[dict[str, str]]:
    return [{"id": k, "name": t["name"], "mood": t["mood"]} for k, t in TRACKS.items()]


def _make(track: dict):
    import numpy as np

    beat = 60 / track["bpm"]
    step = beat / 4
    size = int(round(BARS * 4 * beat * RATE))
    dry, wet = np.zeros((2, size)), np.zeros((2, size))
    rng = np.random.default_rng(5)
    hz = lambda note: 440 * 2 ** ((note - 69) / 12)  # noqa: E731

    def put(sound, at: float, gain: float, pan: float = 0.0, room: float = 0.2) -> None:
        idx = (int(at * RATE) + np.arange(len(sound))) % size  # what rings past the end comes round to the start
        for side, level in ((0, math.cos((pan + 1) * math.pi / 4)), (1, math.sin((pan + 1) * math.pi / 4))):
            np.add.at(dry[side], idx, sound * gain * level)
            np.add.at(wet[side], idx, sound * gain * level * room)

    def tone(note: float, secs: float, kind: str):
        t = np.arange(int(secs * RATE)) / RATE
        f, tail = hz(note), np.minimum(1, (secs - t) / 0.03)
        p = 2 * np.pi * f * t
        if kind == "electric":
            s = np.sin(p + 1.1 * np.exp(-t * 5) * np.sin(2 * p)) * np.exp(-t * 1.7) + 0.12 * np.sin(4 * p) * np.exp(-t * 9)
        elif kind == "pluck":
            s = sum(np.sin(k * p) / k ** 1.3 * np.exp(-t * (3 + 2.2 * k)) for k in range(1, 7))
        elif kind == "bell":
            s = np.sin(p) * np.exp(-t * 1.3) + 0.35 * np.sin(2.76 * p) * np.exp(-t * 3) + 0.15 * np.sin(5.4 * p) * np.exp(-t * 6)
        elif kind == "pulse":
            s = sum(np.sin(k * p) / k for k in (1, 3, 5)) * np.exp(-t * 9)
        elif kind == "bass":
            s = (np.sin(p) + 0.25 * np.sin(2 * p)) * np.exp(-t * 2.2)
        else:  # pad
            s = sum(np.sin(p * d + d) for d in (0.997, 1.0, 1.003)) / 3 * np.sin(np.pi * np.minimum(t / secs, 1)) ** 0.7
        return s * np.minimum(1, t / (0.004 if kind != "pad" else 0.4)) * tail

    def drum(kind: str):
        secs = {"kick": 0.32, "snare": 0.2, "hat": 0.05, "ge": 0.4, "na": 0.22, "ti": 0.08}[kind]
        t = np.arange(int(secs * RATE)) / RATE
        noise = rng.uniform(-1, 1, len(t))
        if kind == "kick":
            return np.sin(2 * np.pi * (48 * t + 5.5 * (1 - np.exp(-t * 28)))) * np.exp(-t * 11)
        if kind == "snare":
            return (0.55 * np.diff(noise, prepend=0) * np.exp(-t * 24) + 0.4 * np.sin(2 * np.pi * 185 * t) * np.exp(-t * 26))
        if kind == "hat":
            return np.diff(np.diff(noise, prepend=0), prepend=0) * np.exp(-t * 90) * 0.4
        if kind == "ge":  # the low drum, its pitch bending under the palm
            return np.sin(2 * np.pi * (78 * t + 3.2 * np.sin(np.minimum(t * 5, 1.57)))) * np.exp(-t * 7)
        f = 392 if kind == "na" else 520
        return sum(np.sin(2 * np.pi * f * k * t) / k for k in (1, 2.01, 3.02)) * np.exp(-t * (15 if kind == "na" else 55)) * 0.6

    for bar in range(BARS):
        chord = track["chords"][(bar if len(track["chords"]) > 4 else bar) % len(track["chords"])]
        root = track["root"]
        start = bar * 4 * beat

        def when(s: int) -> float:
            return start + s * step + (track["swing"] * step if s % 4 == 2 else 0)  # noqa: B023

        for n, s in enumerate(track["comp"]):
            if track["keys"] in ("pulse", "bell"):
                put(tone(root + 12 + chord[(n + bar) % len(chord)], 2.4 if track["keys"] == "bell" else 0.4, track["keys"]), when(s), 0.13, 0.35 * (-1) ** n, 0.5)
            else:
                for v, note in enumerate(chord if n == 0 or track["keys"] == "electric" else [chord[(n + bar) % len(chord)]]):
                    put(tone(root + 12 + note, 2.2 if track["keys"] == "electric" else 1.1, track["keys"]), when(s) + 0.012 * v,
                        0.12 if n == 0 else 0.075, 0.25 * (v - 1.5) / 1.5, 0.35)
        for s in track["bass"]:
            put(tone(root - 12 + chord[0], 0.28 if len(list(track["bass"])) > 4 else 0.9, "bass"), when(s), 0.24, 0, 0.02)
        if bar % 2 or track["keys"] == "bell":  # the tune answers every second bar
            for degree, s in track["melody"]:
                put(tone(root + 24 + chord[degree % len(chord)], 1.6, "bell" if track["keys"] != "pluck" else "pluck"), when(s), 0.06, 0.3, 0.7)
        if track["pad"]:
            for v, note in enumerate(chord[:3]):
                put(tone(root + 12 + note, 4 * beat * 1.25, "pad"), start, 0.055 * track["pad"], 0.6 * (v - 1), 0.6)
        for s in track["kick"]:
            put(drum("kick"), when(s), 0.42, 0, 0.0)
        for s in track["snare"]:
            put(drum("snare"), when(s), 0.17, 0.05, 0.25)
        for n, s in enumerate(track["hat"]):
            put(drum("hat"), when(s), 0.1 if n % 2 else 0.065, 0.3, 0.05)
        if track.get("tabla"):  # keherwa, the eight-beat cycle: dha ge na ti na ke dhi na
            for s, hits in ((0, "ge na"), (2, "ge"), (4, "na"), (6, "ti"), (8, "na"), (10, "ti"), (12, "ge"), (14, "na"), *(((15, "ti"),) if bar % 2 else ())):
                for hit in hits.split():
                    put(drum(hit), when(s), 0.3 if hit == "ge" else 0.13, -0.15 if hit == "ge" else 0.2, 0.18)

    secs = int(1.6 * RATE)  # the room: multiplying in frequency wraps the echo round the loop as well
    out = []
    for side in range(2):
        echo = rng.normal(0, 1, secs) * np.exp(-np.arange(secs) / RATE * 3.6)
        echo = np.convolve(echo, np.ones(12) / 12, mode="same")
        echo = np.pad(echo / math.sqrt(float((echo ** 2).sum())), (0, max(size - secs, 0)))[:size]
        out.append(dry[side] + np.fft.irfft(np.fft.rfft(wet[side]) * np.fft.rfft(echo), size))
    mix = np.tanh(np.stack(out) / max(float(np.abs(np.stack(out)).max()), 1e-6) * 1.25)
    loud = math.sqrt(float((mix ** 2).mean()))
    return np.clip(mix * min(0.15 / loud, 0.95 / float(np.abs(mix).max())), -1, 1)  # every track equally loud


def file_for(track_id: str) -> Path:
    """The finished loop, made the first time somebody wants it."""
    if track_id not in TRACKS:
        raise KeyError(track_id)
    path = config.settings.studio_dir.resolve().parent / "music-cache" / f"{track_id}-v{VERSION}.wav"
    with _making:
        if not path.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            mix = _make(TRACKS[track_id])
            part = path.with_suffix(".part")
            with wave.open(str(part), "wb") as w:
                w.setnchannels(2)
                w.setsampwidth(2)
                w.setframerate(RATE)
                w.writeframes((mix.T * 32767).astype("<i2").tobytes())
            part.replace(path)
    return path


def add_track(assets: list[Asset], project: Path, track_id: str) -> Asset:
    """Put one of Elio's tracks into a video's own folder (once)."""
    source = file_for(track_id)
    known = next((a for a in assets if a.id == f"as_music_{track_id}"), None)
    rel = f"media/music-{track_id}.wav"
    if not (project / rel).is_file():
        (project / "media").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, project / rel)
    if known is None:
        with wave.open(str(source)) as w:
            secs = w.getnframes() / w.getframerate()
        known = Asset(id=f"as_music_{track_id}", kind="audio", role="music", name=TRACKS[track_id]["name"], path=rel, duration=round(secs, 4), has_audio=True)
        assets.append(known)
    return known


def tags(music: Asset | None, total: float, volume: float, track: int) -> str:
    """The music under a whole video: a track shorter than the video starts again until it ends."""
    if music is None or volume <= 0:
        return ""
    once = music.duration or total
    count = max(1, math.ceil(total / once - 0.02)) if once > 1 else 1
    out = []
    for n in range(count):
        start = n * once
        length = min(total - start, once)
        fade = f' data-fade-out="{min(1.0, length / 4):.2f}"' if n == count - 1 else ""
        out.append(f'<audio id="music{n or ""}" src="{esc(music.path)}" data-start="{start:.3f}" data-duration="{length:.3f}" '
                   f'data-volume="{volume:.2f}"{fade} data-track-index="{track + (n % 2) * 40}"></audio>')
    return "".join(out)
