"""Editing fingerprint of a video: cuts, shot lengths, stillness and motion.

Used by the reviewer (does the render keep the style's pace?) and by Style Lab (what is the pace and look
of a reference reel, and does a test render match it?). Works on small frames, so a one-minute reel scans in
a few seconds.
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


def _frames(path: Path, start: float = 0.0, seconds: float = 0.0, *, rgb: bool = False) -> np.ndarray:
    cmd = [_tool("ffmpeg"), "-v", "error"]
    if start:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", str(path)]
    if seconds:
        cmd += ["-t", f"{seconds:.3f}"]
    cmd += ["-vf", f"fps={FPS},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24" if rgb else "gray", "-"]
    try:
        raw = subprocess.run(cmd, capture_output=True, check=True, timeout=600).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        raise MediaError(f"Could not read frames from {path.name}") from exc
    if not raw:
        raise MediaError(f"{path.name} has no video frames")
    shape = (-1, H, W, 3) if rgb else (-1, H, W)
    return np.frombuffer(raw, np.uint8).reshape(shape).astype(np.float32)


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
    # frozen = nothing has built up since the picture settled: a slow push is under STILL from one frame to
    # the next, but adds up, so it restarts the count
    run = best = 0
    for i, s in enumerate(still):
        run = run + 1 if s else 0
        if run > 1 and np.abs(gray[i + 1] - gray[i + 1 - run]).mean() >= STILL:
            run = 0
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


# ---------------------------------------------------------------- Style Lab: the look and the key moments

@dataclass
class Look:
    brightness: float = 0.0      # 0 black .. 1 white
    saturation: float = 0.0      # 0 grey .. 1 vivid
    warmth: float = 0.0          # red minus blue, -1 .. 1
    palette: list[str] = field(default_factory=list)  # most common colours, hex
    accent: str = ""             # the most vivid colour that covers a real part of the frame
    caption_band: str = "none"   # where text sits most of the time: upper | middle | lower | none (estimated)
    caption_y: float = 0.0       # centre of that band, 0 top .. 1 bottom
    text_share: float = 0.0      # share of frames that carry a line of text (estimated)


def _hex(rgb) -> str:
    return "#" + "".join(f"{int(max(0, min(255, c))):02x}" for c in rgb)


def look(frames: np.ndarray) -> Look:
    """Colour and caption placement from RGB frames (N, H, W, 3)."""
    if not len(frames):
        return Look()
    sample = frames[:: max(1, len(frames) // 60)]
    gray = sample.mean(axis=3)
    sat = sample.max(axis=3) - sample.min(axis=3)
    # palette: 4 levels per channel, the commonest bins
    q = (sample // 64).astype(np.int32)
    bins = (q[..., 0] * 16 + q[..., 1] * 4 + q[..., 2]).ravel()
    counts = np.bincount(bins, minlength=64)
    order = np.argsort(counts)[::-1]
    total = counts.sum()

    def centre(b: int) -> tuple[float, float, float]:
        return ((b // 16) * 64 + 32, ((b // 4) % 4) * 64 + 32, (b % 4) * 64 + 32)

    palette = [_hex(centre(int(b))) for b in order[:5] if counts[b] / total > 0.02]
    accent, best = "", 0.0
    for b in order[:16]:
        if counts[b] / total < 0.01:
            break
        r, g, bl = centre(int(b))
        vivid = max(r, g, bl) - min(r, g, bl)
        if vivid > best and vivid >= 150:  # skin and wood tones are not an accent
            best, accent = vivid, _hex((r, g, bl))
    # text rows have many sharp left-right edges; captions are the band where that happens most often
    edges = (np.abs(np.diff(gray, axis=2)) > 60).mean(axis=2)          # (n, H): share of edge pixels per row
    bands = edges.reshape(len(edges), 16, H // 16).mean(axis=2)        # (n, 16)
    profile = bands.mean(axis=0)
    caption_band, caption_y, text_share = "none", 0.0, 0.0
    if profile.mean() > 0:
        k = int(np.argmax(profile[1:15])) + 1                          # ignore the very top and bottom
        if profile[k] > 1.6 * np.median(profile) and profile[k] > 0.04:
            caption_y = round((k + 0.5) / 16, 2)
            caption_band = "upper" if caption_y < 0.38 else "middle" if caption_y < 0.62 else "lower"
            text_share = round(float((bands[:, k] > 0.06).mean()), 2)
    return Look(
        brightness=round(float(gray.mean() / 255), 2),
        saturation=round(float(sat.mean() / 255), 2),
        warmth=round(float((sample[..., 0] - sample[..., 2]).mean() / 255), 3),
        palette=palette, accent=accent, caption_band=caption_band, caption_y=caption_y, text_share=text_share,
    )


def moments(gray: np.ndarray, found: Scan, fps: float = FPS, most: int = 20) -> list[dict]:
    """The frames worth looking at: just after every cut, plus the biggest move inside each long shot."""
    out: list[dict] = [{"t": 0.3, "kind": "open"}]
    for c in found.cuts:
        out.append({"t": round(c + 0.25, 2), "kind": "cut"})
    if len(gray) > 2:
        diff = np.abs(np.diff(gray, axis=0)).mean(axis=(1, 2))
        bounds = [0.0, *found.cuts, found.seconds]
        for a, b in zip(bounds, bounds[1:]):
            t = a + 2.5
            while t < b - 1.0:  # one look every ~2.5 s inside a long shot, at its biggest move
                lo, hi = int((t - 1.2) * fps), int(min(b - 0.5, t + 1.2) * fps)
                if hi > lo:
                    i = lo + int(np.argmax(diff[lo:hi]))
                    out.append({"t": round((i + 1) / fps, 2), "kind": "move"})
                t += 2.5
    out = sorted({round(m["t"], 1): m for m in out if m["t"] < found.seconds - 0.1}.values(), key=lambda m: m["t"])
    if len(out) > most:  # keep the opening, then an even spread
        step = (len(out) - 1) / (most - 1)
        out = [out[round(i * step)] for i in range(most)]
    return out


def scan_reference(path: Path) -> tuple[Scan, Look, list[dict]]:
    """Everything Style Lab measures in one read of the video."""
    rgb = _frames(Path(path), rgb=True)
    gray = rgb.mean(axis=3)
    found = fingerprint(gray)
    return found, look(rgb), moments(gray, found)
