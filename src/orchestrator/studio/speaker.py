"""Where the speaker is, and the speaker without their background.

Both come from Apple's Vision framework through a small Swift tool (cutout.swift), so nothing leaves the Mac and
no model is downloaded. On other systems both are simply missing: styles then keep the speaker in a frame.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import statistics
import subprocess
import tempfile
from pathlib import Path

from orchestrator import config
from orchestrator.studio import media

SOURCE = Path(__file__).with_name("cutout.swift")
MAX_CUTOUT_SEC = 240  # longer videos skip the cut-out: it takes about as long as the video plays
CUT_HEIGHT = 1440


def tool() -> Path | None:
    """The compiled tool, built once per version of its source; None where it can't be."""
    if platform.system() != "Darwin" or not shutil.which("swiftc"):
        return None
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:12]
    built = Path(config.settings.studio_dir) / "_tools" / f"cutout-{digest}"
    if built.exists():
        return built
    built.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=built.parent) as folder:
        made = Path(folder) / "cutout"
        done = subprocess.run(["swiftc", "-O", "-suppress-warnings", str(SOURCE), "-o", str(made)],
                              capture_output=True, text=True, timeout=300)
        if done.returncode != 0:
            return None
        os.replace(made, built)  # two workers building at once both end with a whole file
    return built


def find_face(video: Path) -> list[float]:
    """The speaker's usual face box as fractions of the frame: centre x, centre y, height. [] if none."""
    exe = tool()
    if exe is None:
        return []
    done = subprocess.run([str(exe), "faces", str(video)], capture_output=True, text=True, timeout=600)
    boxes = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    if not boxes:
        return []
    middle = statistics.median
    return [round(middle(b["x"] + b["w"] / 2 for b in boxes), 4), round(middle(b["y"] + b["h"] / 2 for b in boxes), 4),
            round(middle(b["h"] for b in boxes), 4)]


def cut_out(video: Path, dst: Path) -> bool:
    """Write the speaker on a transparent background (VP9 with alpha). False when it can't be done here."""
    exe = tool()
    if exe is None or media.probe(video)["duration"] > MAX_CUTOUT_SEC:
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent) as folder:
        mask, made = Path(folder) / "mask.mp4", Path(folder) / "cut.webm"
        done = subprocess.run([str(exe), "mask", str(video), str(mask)], capture_output=True, text=True, timeout=1800)
        if done.returncode != 0 or not mask.exists():
            return False
        merge(video, mask, made)
        os.replace(made, dst)
    return True


def merge(video: Path, mask: Path, dst: Path) -> None:
    """The video where the mask is white, see-through where it is black."""
    # the mask is pulled in a touch so no light rim of the old background shows
    media._run([media._tool("ffmpeg"), "-v", "error", "-y", "-i", str(video), "-i", str(mask), "-filter_complex",
                "[1]format=gray,curves=all='0/0 0.35/0 0.8/1 1/1'[m];[0][m]alphamerge,"
                f"scale=-2:'min({CUT_HEIGHT},ih)',format=yuva420p", "-an", "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "30",
                "-deadline", "realtime", "-cpu-used", "8", "-row-mt", "1", "-g", "30", "-auto-alt-ref", "0", str(dst)],
               timeout=3600)
