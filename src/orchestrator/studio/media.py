"""Media plumbing for the editor: probe, normalise uploads, grab frames, and synthesise sound effects.

Uploads are re-encoded once so the renderer can seek them frame-accurately (HyperFrames freezes on sources
whose keyframes are far apart). Sound effects are generated here, so Elio ships no third-party audio.
"""
from __future__ import annotations

import json
import math
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import wave
from collections.abc import Callable
from pathlib import Path
from typing import Any

from orchestrator import config

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MAX_SOURCE_SEC = 600


class MediaError(RuntimeError):
    pass


def _tool(name: str) -> str:
    s = config.settings
    override = s.hyperframes_ffmpeg_path if name == "ffmpeg" else s.hyperframes_ffprobe_path
    found = override or shutil.which(name) or str(Path.home() / ".local" / "bin" / name)
    if not Path(found).exists() and not shutil.which(found):
        raise MediaError(f"{name} is not installed. Install FFmpeg (it includes ffprobe).")
    return found


def kind_for(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext in VIDEO_EXT:
        return "video"
    if ext in AUDIO_EXT:
        return "audio"
    if ext in IMAGE_EXT:
        return "image"
    raise MediaError(f"Unsupported file type {ext or '(none)'}. Use MP4/MOV, WAV/MP3/M4A or JPG/PNG/WEBP.")


def _run(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise MediaError(f"{Path(args[0]).name} timed out") from exc
    if proc.returncode != 0:
        raise MediaError(f"{Path(args[0]).name} failed: {(proc.stderr or '').strip()[-600:]}")
    return proc


def probe(path: Path) -> dict[str, Any]:
    proc = _run([_tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams",
                 str(path)], timeout=60)
    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and s.get("disposition", {}).get("attached_pic") != 1), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float(data.get("format", {}).get("duration") or (video or audio or {}).get("duration") or 0)
    width, height = int((video or {}).get("width") or 0), int((video or {}).get("height") or 0)
    rotation = 0
    for side in (video or {}).get("side_data_list", []) or []:
        rotation = int(side.get("rotation") or 0)
    if abs(rotation) in (90, 270):
        width, height = height, width
    return {"duration": round(duration, 3), "width": width, "height": height,
            "has_video": video is not None, "has_audio": audio is not None}


def _run_watched(args: list[str], duration: float, on_progress: Callable[[int], None], timeout: int = 3600) -> None:
    """Run FFmpeg and report how much of the video is done, in steps of 5%."""
    with tempfile.TemporaryFile("w+") as errors:
        proc = subprocess.Popen([args[0], "-progress", "pipe:1", "-nostats", *args[1:]], stdout=subprocess.PIPE, stderr=errors, text=True)
        timer = threading.Timer(timeout, proc.kill)
        timer.start()
        told = 0
        try:
            for line in proc.stdout:
                key, _, value = line.strip().partition("=")
                if key == "out_time_us" and value.isdigit() and duration > 0:
                    done = min(int(value) / 1e6 / duration * 100, 99) // 5 * 5
                    if done > told:
                        told = int(done)
                        on_progress(told)
            proc.wait()
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        if proc.returncode != 0:
            errors.seek(0)
            raise MediaError(f"{Path(args[0]).name} failed: {errors.read().strip()[-600:]}")


def sound_only(src: Path) -> bytes:
    """A recording as a small mp3: no picture, and none of the file's details such as where it was filmed."""
    return subprocess.run([_tool("ffmpeg"), "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "44100", "-b:a", "96k", "-map_metadata", "-1",
                           "-fflags", "+bitexact", "-f", "mp3", "-"], check=True, capture_output=True, timeout=600).stdout


def normalize_video(src: Path, dst: Path, *, max_width: int = 1080, on_progress: Callable[[int], None] | None = None) -> dict[str, Any]:
    """H.264 30 fps with a keyframe every second (seek-friendly), AAC audio.

    At most `max_width` wide, but a landscape video keeps up to 1920 px of height: it is cropped to 9:16 later,
    so shrinking it by width would leave a blurry strip. Frames over 30 a second go first: shrinking a 4K frame is
    the slow part, and a phone's 60 fps would do it twice. FFmpeg falls back by itself when the Mac can't decode a file."""
    info = probe(src)
    if not info["has_video"]:
        raise MediaError("That file has no video stream.")
    if info["duration"] > MAX_SOURCE_SEC:
        raise MediaError(f"Videos up to {MAX_SOURCE_SEC // 60} minutes for now.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    args = [_tool("ffmpeg"), "-v", "error", "-y", *(["-hwaccel", "videotoolbox"] if sys.platform == "darwin" else []), "-i", str(src),
            "-vf", f"fps=30,scale=-2:'min(ih,max(1920*{max_width}/1080,ih*{max_width}/iw))':flags=lanczos,format=yuv420p"
            if info["width"] > info["height"] else f"fps=30,scale='min({max_width},iw)':-2:flags=lanczos,format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-g", "30", "-keyint_min", "30",
            "-movflags", "+faststart"]
    args += ["-c:a", "aac", "-b:a", "160k", "-ar", "48000"] if info["has_audio"] else ["-an"]
    _run_watched(args + [str(dst)], info["duration"], on_progress or (lambda _: None))
    return probe(dst)


def normalize_audio(src: Path, dst: Path) -> dict[str, Any]:
    info = probe(src)
    if not info["has_audio"]:
        raise MediaError("That file has no audio.")
    if info["duration"] > MAX_SOURCE_SEC:
        raise MediaError(f"Recordings up to {MAX_SOURCE_SEC // 60} minutes for now.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    _run([_tool("ffmpeg"), "-v", "error", "-y", "-i", str(src), "-vn", "-c:a", "aac", "-b:a", "160k",
          "-ar", "48000", str(dst)])
    return probe(dst)


def normalize_image(src: Path, dst: Path) -> dict[str, Any]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    _run([_tool("ffmpeg"), "-v", "error", "-y", "-i", str(src), "-vf",
          "scale='min(1440,iw)':-2:flags=lanczos", "-q:v", "3", str(dst)], timeout=120)
    info = probe(dst)
    info["duration"] = 0.0
    return info


def extract_audio_f32(src: Path, rate: int = 16000):
    """Mono float32 PCM for the transcriber (decoded by FFmpeg, no extra Python codecs)."""
    import numpy as np

    proc = subprocess.run([_tool("ffmpeg"), "-v", "error", "-i", str(src), "-ac", "1", "-ar", str(rate),
                           "-f", "f32le", "-"], capture_output=True, timeout=600)
    if proc.returncode != 0:
        raise MediaError("Could not read the audio: " + proc.stderr.decode(errors="ignore")[-400:])
    return np.frombuffer(proc.stdout, dtype=np.float32)


def extract_frame(video: Path, at: float, dst: Path, width: int = 540) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    _run([_tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{max(at, 0):.3f}", "-i", str(video), "-frames:v", "1",
          "-vf", f"scale={width}:-2", "-q:v", "3", str(dst)], timeout=60)
    return dst


# ------------------------------------------------------------------ sound effects (generated, royalty-free)

SFX_RATE = 44100


def _write_wav(path: Path, samples: list[float]) -> None:
    peak = max((abs(s) for s in samples), default=1.0) or 1.0
    gain = 0.85 / peak  # about -1.4 dBFS peak
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SFX_RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s * gain)) * 32767)) for s in samples))


def _whoosh(seconds: float = 0.45) -> list[float]:
    rng = random.Random(7)
    n = int(SFX_RATE * seconds)
    out, lp = [], 0.0
    for i in range(n):
        t = i / n
        env = math.sin(math.pi * t) ** 2
        cutoff = 0.02 + 0.25 * math.sin(math.pi * t)  # a filter sweep reads as air moving past
        lp += cutoff * (rng.uniform(-1, 1) - lp)
        out.append(lp * env)
    return out


def _pop(seconds: float = 0.16) -> list[float]:
    n = int(SFX_RATE * seconds)
    out, phase = [], 0.0
    for i in range(n):
        t = i / SFX_RATE
        freq = 900 * math.exp(-t * 28) + 180
        phase += 2 * math.pi * freq / SFX_RATE
        out.append(math.sin(phase) * math.exp(-t * 30))
    return out


def _tick(seconds: float = 0.05) -> list[float]:
    rng = random.Random(3)
    n = int(SFX_RATE * seconds)
    return [rng.uniform(-1, 1) * math.exp(-i / n * 9) for i in range(n)]


def _riser(seconds: float = 0.9) -> list[float]:
    rng = random.Random(11)
    n = int(SFX_RATE * seconds)
    out, phase, lp = [], 0.0, 0.0
    for i in range(n):
        t = i / n
        phase += 2 * math.pi * (220 + 660 * t * t) / SFX_RATE
        lp += 0.2 * (rng.uniform(-1, 1) - lp)
        out.append((0.6 * math.sin(phase) + 0.4 * lp) * t * t * (1 - t) ** 0.3)
    return out


SFX = {"whoosh": (_whoosh, 0.45), "pop": (_pop, 0.16), "tick": (_tick, 0.05), "riser": (_riser, 0.9)}


def ensure_sfx(folder: Path) -> dict[str, float]:
    """Write the sound-effect set into a project folder (idempotent). Returns name -> seconds."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, (make, _) in SFX.items():
        path = folder / f"{name}.wav"
        if not path.exists():
            _write_wav(path, make())
    return {name: secs for name, (_, secs) in SFX.items()}
