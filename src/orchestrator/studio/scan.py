"""Editing fingerprint of a video: cuts, shot lengths, stillness and motion.

Used by the reviewer (does the render keep the style's pace?) and, later, by Style Lab (what is the pace
of a reference reel?). Works on small greyscale frames, so a one-minute reel scans in a few seconds.
"""
from __future__ import annotations

import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from orchestrator.studio.media import MediaError, _tool

W, H, FPS = 72, 128, 12
CUT_HIST = 0.45   # histogram distance that means a new shot
CUT_DIFF = 38.0   # mean pixel change that means a new shot
STILL = 1.5       # mean pixel change under which a frame counts as still


@dataclass
class Scan:
    seconds: float
    cuts: list[float] = field(default_factory=list)
    shots: list[float] = field(default_factory=list)
    cuts_per_10s: float = 0.0
    typical_shot: float = 0.0
    longest_shot: float = 0.0
    still_share: float = 0.0
    longest_still: float = 0.0
    motion: float = 0.0

    def summary(self) -> dict:
        data = asdict(self)
        data.pop("shots")
        data["cuts"] = [round(c, 2) for c in self.cuts]
        return data


def _frames(path: Path, start: float = 0.0, seconds: float = 0.0) -> np.ndarray:
    cmd = [_tool("ffmpeg"), "-v", "error"]
    if start:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", str(path)]
    if seconds:
        cmd += ["-t", f"{seconds:.3f}"]
    cmd += ["-vf", f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    try:
        raw = subprocess.run(cmd, capture_output=True, check=True, timeout=600).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        raise MediaError(f"Could not read frames from {path.name}") from exc
    if not raw:
        raise MediaError(f"{path.name} has no video frames")
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)


def fingerprint(gray: np.ndarray, fps: float = FPS) -> Scan:
    n = len(gray)
    seconds = n / fps
    if n < 2:
        return Scan(seconds=seconds, shots=[seconds], typical_shot=seconds, longest_shot=seconds)
    diff = np.abs(np.diff(gray, axis=0)).mean(axis=(1, 2))
    hist = np.stack([np.histogram(g, bins=32, range=(0, 255))[0] for g in gray]).astype(np.float32)
    hist /= np.maximum(hist.sum(axis=1, keepdims=True), 1)
    hd = np.abs(np.diff(hist, axis=0)).sum(axis=1)
    is_cut = (hd > CUT_HIST) | (diff > CUT_DIFF)
    cut_frames: list[int] = []
    for i in np.where(is_cut)[0]:
        if not cut_frames or i + 1 - cut_frames[-1] > 2:  # a dissolve over 2 frames is one cut
            cut_frames.append(int(i) + 1)
    bounds = [0] + cut_frames + [n]
    shots = [(b - a) / fps for a, b in zip(bounds, bounds[1:]) if b > a]
    still = diff < STILL
    run = best = 0
    for s in still:
        run = run + 1 if s else 0
        best = max(best, run)
    moving = diff[~is_cut]
    return Scan(
        seconds=round(seconds, 2),
        cuts=[f / fps for f in cut_frames],
        shots=shots,
        cuts_per_10s=round(len(cut_frames) / seconds * 10, 2) if seconds else 0.0,
        typical_shot=round(float(np.median(shots)), 2),
        longest_shot=round(max(shots), 2),
        still_share=round(float(still.mean()), 2),
        longest_still=round(best / fps, 2),
        motion=round(float(moving.mean()) if len(moving) else 0.0, 2),
    )


def scan(path: Path, start: float = 0.0, seconds: float = 0.0) -> Scan:
    return fingerprint(_frames(Path(path), start, seconds))
