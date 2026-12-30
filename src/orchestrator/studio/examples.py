"""The catalogue's example videos: each style, cut by its own recipe, rendered by Elio on drawn footage.

    python -m orchestrator.studio.examples            # every style without an up-to-date example
    python -m orchestrator.studio.examples kinetic    # just these (always re-rendered)

The Director's rules, the blocks, the captions and the renderer are the ones a creator's video goes through;
only the footage is ours (see samples.py). A manifest records the pace each example came out at.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from orchestrator.studio import media, render, samples
from orchestrator.studio.recipes import CATALOG_DIR, Recipe, load_all
from orchestrator.studio.transcribe import TranscribeError

EXAMPLES_DIR = CATALOG_DIR / "examples"
MANIFEST = EXAMPLES_DIR / "manifest.json"
JOBS = 3  # styles rendered at once


def say_rate(recipe: Recipe) -> int:
    """Words a minute: calm styles are read slower."""
    mid = sum(recipe.pace.shot) / 2
    return 190 if mid < 1.8 else 172 if mid < 2.9 else 158 if mid < 3.4 else 145


def _bare(text: str) -> str:
    return re.sub(r"\W", "", text).lower()


def align(said: list[str], heard: list, start: float, end: float) -> list:
    """One sentence's exact words, with the times the transcriber heard them at (`heard`, inside start-end).

    Words it heard differently ("2" for "two", Hinglish) share the gap between the ones it got right.
    """
    from orchestrator.studio.schemas import Word

    times: list = [None] * len(said)
    match = difflib.SequenceMatcher(None, [_bare(w) for w in said], [_bare(w.text) for w in heard], autojunk=False)
    for a, b, size in match.get_matching_blocks():
        for k in range(size):
            times[a + k] = (max(start, heard[b + k].start), min(end, heard[b + k].end))
    i = 0
    while i < len(said):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(said) and times[j] is None:
            j += 1
        lo = times[i - 1][1] if i else start
        hi = max(times[j][0] if j < len(said) else end, lo + 0.04 * (j - i))
        weights = [len(_bare(w)) + 2 for w in said[i:j]]
        t = lo
        for k, weight in zip(range(i, j), weights):
            step = (hi - lo) * weight / sum(weights)
            times[k] = (t, t + step)
            t += step
        i = j
    return [Word(text=w, start=round(s, 3), end=round(max(e, s + 0.02), 3)) for w, (s, e) in zip(said, times)]


def _voice(recipe: Recipe, folder: Path) -> tuple[Path, list, float]:
    """The script read aloud a sentence at a time, so every sentence's start and end is known exactly."""
    import wave

    import numpy as np

    from orchestrator.studio import voice
    from orchestrator.studio.transcribe import transcribe

    ex = recipe.example
    if voice.resolve_provider() != "say":
        raise media.MediaError("Example voices need macOS speech.")
    names = voice.available_voices()
    name = ex.voice if ex.voice in names else next((v for v in sorted(names) if v.startswith(f"{ex.voice} (")), "")
    rate, gap = voice.SAMPLE_RATE, min(0.45, max(0.08, recipe.pace.max_pause * 0.7))
    parts, spans, t = [np.zeros(int(0.08 * rate), np.int16)], [], 0.08
    sentences = re.split(r"(?<=[.!?])\s+", ex.script.strip())
    for n, sentence in enumerate(sentences):
        clip = folder / f"s{n}.wav"
        voice._say_to_wav(sentence, clip, name, say_rate(recipe))
        with wave.open(str(clip)) as f:
            pcm = np.frombuffer(f.readframes(f.getnframes()), np.int16)
        loud = np.flatnonzero(np.abs(pcm) > 300)
        pcm = pcm[max(loud[0] - 200, 0):loud[-1] + 1200]
        spans.append((t, t + len(pcm) / rate))
        parts += [pcm, np.zeros(int(gap * rate), np.int16)]
        t += len(pcm) / rate + int(gap * rate) / rate
    parts.append(np.zeros(int(0.3 * rate), np.int16))
    wav, audio = folder / "voice.wav", folder / "voice.m4a"
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(np.concatenate(parts).tobytes())
    media.normalize_audio(wav, audio)
    heard, _ = transcribe(audio, "en", timeout=600)
    words: list = []
    for sentence, (start, end) in zip(sentences, spans):
        words += align(sentence.split(), [w for w in heard if start - 0.1 <= (w.start + w.end) / 2 <= end + 0.1], start, end)
    return audio, words, media.probe(audio)["duration"]


def _presenter(recipe: Recipe, words: list, audio: Path, total: float, folder: Path) -> Path:
    from orchestrator.studio.composition import GSAP_SRC

    folder.mkdir(parents=True)
    page = samples.presenter_html(recipe.example.look, [(w.start, w.end) for w in words], total, GSAP_SRC)
    (folder / "index.html").write_text(page)
    (folder / "meta.json").write_text(json.dumps({"id": "presenter", "name": "Sample presenter"}))
    silent = render.render(folder, folder / "silent.mp4", "draft")
    out = folder / "speaker.mp4"
    media._run([media._tool("ffmpeg"), "-v", "error", "-y", "-i", str(silent), "-i", str(audio), "-map", "0:v", "-map", "1:a",
                "-c:v", "copy", "-c:a", "copy", "-shortest", str(out)])
    return out


def example_reel(recipe: Recipe, words: list, total: float):
    """The reel an example renders: the script's words laid out by the style's recipe."""
    from orchestrator.studio.edit import plan_lines
    from orchestrator.studio.editor_pipeline import apply_recipe_defaults
    from orchestrator.studio.schemas import Asset, Edit, Reel

    ex = recipe.example
    kind = "video" if ex.speaker else "audio"
    source = Asset(id="as_voice", kind=kind, role="source", name="Sample", has_audio=True, duration=total,
                   path=f"media/voice.{'mp4' if ex.speaker else 'm4a'}", width=1080, height=1920)
    broll = [Asset(id=f"as_{n}", kind="image", role="broll", name=n, path=f"media/{n}.svg", width=1080, height=1920)
             for n in ex.scenes]
    reel = Reel(prompt=recipe.name, style=recipe.id, mode="talking_head" if ex.speaker else "voiceover", assets=[source, *broll])
    reel.edit = Edit(source=source.id, language="en", words=words)
    reel.edit.lines = plan_lines(words, reel.mode, broll, recipe)
    apply_recipe_defaults(reel.edit, recipe, generated_voice=False)
    reel.edit.sfx = True
    return reel


def fingerprint(recipe: Recipe) -> str:
    """Changes when the recipe or its skin does, so a stale example is noticed."""
    from orchestrator.studio.styles import STYLES

    if recipe.world:
        from orchestrator.studio.worlds import WORLDS

        world = WORLDS[recipe.world]
        cast = json.dumps(world["cast"]) if "cast" in world else ""
        return hashlib.sha256((recipe.world + world["sample_prompt"] + cast).encode()).hexdigest()[:16]
    text = recipe.fingerprint_json() + json.dumps(STYLES[recipe.skin], sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def manifest() -> dict[str, Any]:
    try:
        return json.loads(MANIFEST.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def _drawn_presenter(recipe: Recipe, words: list, audio: Path, total: float, folder: Path) -> tuple[Path, Path, list[float]]:
    """A drawn person saying the script to camera, with the same take on a clear background: (video, cut-out, face box)."""
    from orchestrator.studio import worlds2d
    from orchestrator.studio.worlds import wrap_page

    who = worlds2d.PRESENTERS[recipe.example.look % len(worlds2d.PRESENTERS)]
    said = [(w.text, w.start, w.end) for w in words]
    takes = []
    for name, screen in (("room", ""), ("key", "#00ff00")):
        take = folder / name
        take.mkdir(parents=True)
        page = worlds2d.presenter(who, said, total, screen=screen)
        (take / "index.html").write_text(wrap_page(page, total, title="Sample presenter"))
        (take / "meta.json").write_text(json.dumps({"id": "presenter", "name": "Sample presenter"}))
        takes.append(render.render(take, take / "out.mp4", "draft"))
    video, cut = folder / "speaker.mp4", folder / "cut.webm"
    media._run([media._tool("ffmpeg"), "-v", "error", "-y", "-i", str(takes[0]), "-i", str(audio), "-map", "0:v", "-map", "1:a",
                "-c:v", "libx264", "-crf", "18", "-g", "15", "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest", str(video)])
    media._run([media._tool("ffmpeg"), "-v", "error", "-y", "-i", str(takes[1]), "-vf", "chromakey=0x00ff00:0.16:0.06,despill=green,format=yuva420p",
                "-an", "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "24", "-deadline", "realtime", "-cpu-used", "8", "-g", "15", "-auto-alt-ref", "0", str(cut)])
    return video, cut, worlds2d.presenter_face(who)


def _new_style(recipe: Recipe, root: Path, project: Path):
    """The video behind a look's or a world's example, made the way a creator's own would be."""
    from orchestrator.studio import voice, worlds
    from orchestrator.studio.edit import lines_from_storyboard
    from orchestrator.studio.editor_pipeline import seat
    from orchestrator.studio.schemas import Edit, Reel

    if recipe.world:
        board = worlds.script_board(worlds.WORLDS[recipe.world]["sample_prompt"])
        reel = Reel(prompt=recipe.name, style=recipe.id, mode="faceless")
        cast = seat(reel, board.scenes)
        provider, timings, total = voice.synthesize(board, project, "", pad=0.25, shortest=0.6, voices=voice.character_voices(cast, False) if cast else None)
        words, lines = lines_from_storyboard(board, timings)
        from orchestrator.studio.schemas import Asset

        reel.assets = [Asset(id="as_voice", kind="audio", role="source", path="audio/voice.wav", duration=total, has_audio=True)]
        reel.cast = cast
        reel.edit = Edit(source="as_voice" if provider != "none" else "", words=words, lines=lines, max_pause=3.0, cut_fillers=False, caption="style")
        return reel, total
    audio, words, total = _voice(recipe, root)
    video, cut, face = _drawn_presenter(recipe, words, audio, total, root / "presenter")
    shutil.copy2(video, project / "media/voice.mp4")
    shutil.copy2(cut, project / "media/cut.webm")
    reel = example_reel(recipe, words, total)
    reel.assets[0].face, reel.assets[0].cutout = face, "media/cut.webm"
    return reel, total


def build(recipe: Recipe, keep: Path | None = None) -> dict[str, Any]:
    from orchestrator.studio import footage
    from orchestrator.studio.editor_pipeline import pace_review, planned_shots

    with tempfile.TemporaryDirectory(prefix="elio-example-") as tmp:
        root = Path(tmp)
        project = root / "project"
        (project / "media").mkdir(parents=True)
        new = bool(recipe.look or recipe.world)
        if new:
            reel, total = _new_style(recipe, root, project)
        else:
            audio, words, total = _voice(recipe, root)
        if new:
            pass
        elif recipe.example.speaker:
            shutil.copy2(_presenter(recipe, words, audio, total, root / "presenter"), project / "media/voice.mp4")
        else:
            shutil.copy2(audio, project / "media/voice.m4a")
        for name in recipe.example.scenes if recipe.example else []:
            (project / f"media/{name}.svg").write_text(samples.SCENES[name]())
        if not new:
            reel = example_reel(recipe, words, total)
        _, tl = footage.write_footage_project(project, reel, source_duration=total)
        full = render.render(project, root / "full.mp4", "draft")
        shots = planned_shots(reel.edit, tl)
        notes, _ = pace_review(reel, full, shots, has_speaker=bool(recipe.look or (recipe.example and recipe.example.speaker)))
        EXAMPLES_DIR.mkdir(exist_ok=True)
        out, poster = EXAMPLES_DIR / f"{recipe.id}.mp4", EXAMPLES_DIR / f"{recipe.id}.jpg"
        media._run([media._tool("ffmpeg"), "-v", "error", "-y", "-i", str(full), "-vf", "scale=540:-2:flags=lanczos", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "28", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k", "-ac", "1",
                    "-map_metadata", "-1", "-movflags", "+faststart", str(out)])
        spans = [s for s in tl.line_spans if s]
        # a still that shows the style: for the new ones, the end of the first line that has something on screen
        first = next((sp for ln, sp in zip(reel.edit.lines, tl.line_spans) if sp and new and (recipe.world or ln.layout != "face")), spans[0])
        at = max(first[0] + 0.3, first[1] - 0.4) if new else min(first[0] + 1.0, first[1] - 0.35)
        if recipe.world:  # a conversation needs a few messages before it looks like one
            from orchestrator.studio.worlds import WORLDS

            at = tl.total * WORLDS[recipe.world]["still"] if "still" in WORLDS[recipe.world] else at
        media.extract_frame(full, at, poster, 360)
        if keep:
            shutil.copytree(project, keep / recipe.id, dirs_exist_ok=True)
        ordered = sorted(shots)
        return {"seconds": round(tl.total, 1), "typical_shot": round(ordered[len(ordered) // 2], 2),
                "layouts": [ln.layout for ln in reel.edit.lines], "hits": [h.block for ln in reel.edit.lines for h in ln.hits],
                "notes": notes, "made_from": fingerprint(recipe)}


def info(style_id: str) -> dict[str, Any] | None:
    """What the catalogue needs to play a style's example (None when it has not been rendered)."""
    made = manifest().get(style_id)
    if made is None or not (EXAMPLES_DIR / f"{style_id}.mp4").is_file():
        return None
    v = made["made_from"][:8]
    return {"video": f"/studio-media/examples/{style_id}.mp4?v={v}", "poster": f"/studio-media/examples/{style_id}.jpg?v={v}",
            "seconds": made["seconds"], "typical_shot": made["typical_shot"]}


def main(ids: list[str]) -> int:
    recipes = load_all()
    unknown = [i for i in ids if i not in recipes]
    if unknown:
        print(f"Unknown style: {', '.join(unknown)}")
        return 2
    done = manifest()
    todo = ids or [i for i, r in recipes.items() if (r.example or r.world) and done.get(i, {}).get("made_from") != fingerprint(r)]
    failed = 0
    pool = ThreadPoolExecutor(JOBS)
    jobs = {pool.submit(build, recipes[i]): i for i in todo}
    for job in as_completed(jobs):
        style_id = jobs[job]
        try:
            made = job.result()
        except (render.RenderError, media.MediaError, TranscribeError, subprocess.SubprocessError, ValueError) as exc:
            failed += 1
            print(f"{style_id}: FAILED {exc}", flush=True)
            continue
        done = {**manifest(), style_id: made}
        MANIFEST.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n")
        print(f"{style_id}: {made['seconds']}s, typical shot {made['typical_shot']}s, {' '.join(made['layouts'])}"
              + (f" | {'; '.join(made['notes'])}" if made["notes"] else ""), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
