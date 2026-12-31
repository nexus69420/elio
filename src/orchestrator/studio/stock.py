"""The "Edit my video" previews: one stock clip of a person talking, cut in every one of those styles.

The clip (Pexels 7261920, "A Man Talking" by MART PRODUCTION, Pexels licence) has no sound, so a preview has music and
no voice. Its captions describe the style. They must never read as something he said, as praise for Elio or as a story
about him: the licence forbids suggesting that he endorses a product.

The original stays out of git (the licence does not allow passing it on by itself). To render these previews, put it at
CLIP; the finished previews are in catalog/examples like every other.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple

from orchestrator import config
from orchestrator.studio import media

LABEL = "Stock footage"
CLIP = Path(config.settings.studio_dir).parent / "stock/pexels-7261920/7261920-hd_1080_1920_25fps.mp4"
LIGHTER = "eq=gamma=1.28:contrast=1.06:saturation=1.08"  # it was filmed dark; the person is not retouched


class Preview(NamedTuple):
    start: float  # where in the clip it begins
    music: str
    script: str
    then: float = 0.0  # where the third sentence picks it up. He leans on a dark hat on the wall at 5-6, 21-22 and 31 s, which spoils a cut-out


PREVIEWS = {
    "clean-cut": Preview(0.5, "late-lofi", "Clean cuts keep the story moving. The long pauses are gone. A small label names each point. Every word lights up on time."),
    "behind-you": Preview(12.0, "steady-drive", "The big word stands behind the speaker. It never covers the face. Every new point gets one strong word. The message stays in front.", 25.0),
    "top-stage": Preview(8.0, "sunny-pluck", "Every idea gets a small stage. Simple shapes act out the money. A clock marks the time. The speaker keeps talking below."),
    "paper-cut": Preview(23.0, "tabla-walk", "This style works like a scrapbook. Torn paper lands around the speaker. Each photo gets a letter and a date. The story builds one page at a time.", 32.2),
    "say-it-loud": Preview(12.0, "steady-drive", "Make the words the design. The strong word fills the width. Small words wait in line. Nobody can miss the point."),
    "live-checklist": Preview(14.0, "sunny-pluck", "Three things this style does for a list. First, every point waits in a blur. Second, it clears on the right word. Third, the whole list stays on screen.", 32.2),
    "glass-cards": Preview(14.0, "slow-wonder", "Dark room, soft light, clear ideas. Glass cards float in behind the speaker. Each card holds one idea. It suits tech, AI and product videos.", 23.0),
    "marker-notes": Preview(26.0, "sunny-pluck", "This style draws on the video. A circle marks the key idea. An arrow points at the next step. The page fills up like a school book."),
    "one-colour": Preview(6.0, "soft-keys", "Everything turns black and white. Only one colour stays. Full pages of type take turns with the speaker. The design stays quiet and clear."),
    "podcast-film": Preview(14.0, "soft-keys", "Warm film grain sets the mood. The camera moves slowly and stays close. A quote panel waits for the line that deserves it. Long stories get room to breathe."),
}


def words(script: str, gap: float = 0.32) -> tuple[list, float]:
    """The captions, timed at an easy talking pace: (words, length of the video)."""
    from orchestrator.studio.schemas import Word

    out, t = [], 0.1
    for sentence in re.split(r"(?<=[.!?])\s+", script):
        for text in sentence.split():
            secs = 0.17 + 0.042 * len(re.sub(r"\W", "", text))
            out.append(Word(text=text, start=round(t, 3), end=round(t + secs, 3)))
            t += secs + (0.1 if text.endswith(",") else 0.0)
        t += gap
    return out, round(t + 0.3, 3)


def turn(preview: Preview) -> float:
    """When the third sentence starts, on a whole frame of the clip."""
    third = len(" ".join(re.split(r"(?<=[.!?])\s+", preview.script)[:2]).split())
    return round(words(preview.script)[0][third].start * 25) / 25


def take(preview: Preview, total: float, dst: Path) -> None:
    """The part of the clip a preview uses, brightened, with the silent sound track Elio's editor expects."""
    if not CLIP.is_file():
        raise media.MediaError(f"The stock clip is missing: put it at {CLIP} (see catalog/CREDITS.md).")
    cut = turn(preview)
    parts = [(preview.start, cut), (preview.then, total - cut)] if preview.then else [(preview.start, total)]
    inputs = [x for at, long in parts for x in ("-ss", f"{at}", "-t", f"{long:.3f}", "-i", str(CLIP))]
    join = "".join(f"[{n}:v]" for n in range(len(parts))) + f"concat=n={len(parts)}:v=1,{LIGHTER},fps=30[v]"
    media._run([media._tool("ffmpeg"), "-v", "error", "-y", *inputs, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", f"{total}",
                "-filter_complex", join, "-map", "[v]", "-map", f"{len(parts)}:a", "-c:v", "libx264",
                "-crf", "17", "-g", "15", "-pix_fmt", "yuv420p", "-c:a", "aac", str(dst)], timeout=300)
