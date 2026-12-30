"""Voiceover per scene and word timings.

Providers: "elevenlabs" (the creator's own account, exact word timings; see elevenlabs.py), "say" (macOS built-in speech, no downloads) and "none" (silent, timed by reading speed).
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


def engine() -> str:
    """What reads a new video aloud: ElevenLabs once it is connected, else what this computer has."""
    local = resolve_provider()
    if (config.settings.studio_voice or "auto").lower() != "auto":
        return local
    try:
        from orchestrator.studio import elevenlabs
        from orchestrator.studio.crew import studio_crew

        return "elevenlabs" if studio_crew.active("narrator") and elevenlabs.connected() else local
    except Exception:  # noqa: BLE001 - no Redis: this computer's voices still work
        return local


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


def is_hindi(text: str) -> bool:
    return len(re.findall(r"[\u0900-\u097F]", text)) > len(text) * 0.3


def installed(name: str) -> str:
    """The voice as this Mac lists it ("Rishi" may be "Rishi (English (India))"), or empty when it is not there."""
    has = available_voices()
    return name if name in has else next((v for v in sorted(has) if v.startswith(f"{name} (")), "")


def character_voices(members: list, hindi: bool, engine: str = "say") -> dict[int, tuple[str, float]]:
    """The voice and pitch of each character, by speaker number. One that is not installed falls back to another."""
    if engine == "elevenlabs":
        return {n: m.say_eleven(hindi) for n, m in enumerate(members)}
    out: dict[int, tuple[str, float]] = {}
    for n, member in enumerate(members):
        name, pitch = member.say(hindi)
        used = {v for v, _ in out.values()}
        spare = [v for v in map(installed, HINDI_VOICES if hindi else OTHER_VOICES) if v]
        out[n] = (installed(name) or next((v for v in spare if v not in used), "") or (spare[0] if spare else pick_voice()[0]), pitch)
    return out


def sample(member, out: Path) -> None:
    """One short line in a character's voice."""
    m = member.full()
    hindi = is_hindi(m.name)
    name, pitch = character_voices([m], hindi)[0]
    _say_to_wav(f"नमस्ते, मैं {m.name}. मेरी आवाज़ ऐसी है." if hindi else f"Hi, I'm {m.name}. This is how I sound.", out, name, pick_voice()[1], pitch)


def cast(board: Storyboard, first: str) -> dict[int, str]:
    """A voice for each speaker: the narrator's own for the first, clearly different ones for the rest."""
    has = available_voices()
    text = " ".join(s.voiceover for s in board.scenes)
    hindi = is_hindi(text)
    pool = [v for v in (HINDI_VOICES if hindi else (first, *OTHER_VOICES))
            for v in [v if v in has else next((x for x in sorted(has) if x.startswith(f"{v} (")), "")] if v]
    pool = list(dict.fromkeys(pool)) or [first]
    return {n: pool[k % len(pool)] for k, n in enumerate(sorted({s.speaker for s in board.scenes}))}


# Without characters: the narrator, then clearly different voices for anyone else who speaks.
ELEVEN_VOICES = ("iP95p4xoKVk53GoZ742B", "cgSgspJ2msm6clMCkdW9", "JBFqnCBsd6RMkjVDRZzb", "FGY2WhTYpPnrIDTdsKH5")
ELEVEN_HINDI = ("0GX60Gc0c2xLTa6QCDkV", "kY16hiiyqpyKMJo5kD4D", "K24eC7JpUgk8zMtQYrpV", "UjyXWA6lD39dFijK4hDa")


ELEVEN_PACE = 1.15  # its natural reading is slower than short videos are; quickened here, at the same pitch


def _eleven_cast(board: Storyboard) -> dict[int, tuple[str, float]]:
    pool = ELEVEN_HINDI if is_hindi(" ".join(s.voiceover for s in board.scenes)) else ELEVEN_VOICES
    return {n: (f"el:{pool[k % len(pool)]}", 1.0) for k, n in enumerate(sorted({s.speaker for s in board.scenes}))}


def read_aloud(board: Storyboard, project: Path, style_id: str = "", *, members: Optional[list] = None, engine: str = "say",
               **pace: float) -> tuple[str, list[SceneTiming], float, str]:
    """Record a video with `engine`. When ElevenLabs can't, all of it is read by this computer instead, so one
    video never mixes the two; the last value says why. Returns (provider, timings, seconds, note)."""
    hindi = is_hindi(" ".join(s.voiceover for s in board.scenes))
    if engine == "elevenlabs":
        from orchestrator.studio.elevenlabs import ElevenLabsError

        voices = character_voices(members, hindi, engine) if members else _eleven_cast(board)
        try:
            return (*_synthesize_eleven(board, project, voices, **pace), "")
        except ElevenLabsError as exc:
            if resolve_provider() == "none":
                raise
            note = f"{exc} This video uses the Mac's voices for now."
    else:
        note = ""
    voices = character_voices(members, hindi) if members else None
    return (*synthesize(board, project, style_id, voices=voices, **pace), note)


def _synthesize_eleven(board: Storyboard, project: Path, voices: dict[int, tuple[str, float]], *, pad: float = SCENE_PAD_SEC,
                       shortest: float = MIN_SCENE_SEC) -> tuple[str, list[SceneTiming], float]:
    import asyncio
    from concurrent.futures import ThreadPoolExecutor

    from orchestrator.studio import elevenlabs

    said = [_words(s.voiceover or s.headline) for s in board.scenes]
    who = [voices.get(s.speaker) or next(iter(voices.values())) for s in board.scenes]
    lines = [(" ".join(w), v.removeprefix("el:")) for w, (v, _) in zip(said, who)]
    with ThreadPoolExecutor(1) as pool:  # callers may already be inside an event loop
        takes = pool.submit(asyncio.run, elevenlabs.read(lines, board.title)).result()
    audio_dir = project / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    clips, timings, cursor = [], [], 0.0
    for index, (words, (_, pitch), (sound, times)) in enumerate(zip(said, who, takes)):
        clip = audio_dir / f"scene_{index:02d}.wav"
        speech = 0.0
        if sound is None:
            with wave.open(str(clip), "wb") as f:
                f.setnchannels(1), f.setsampwidth(2), f.setframerate(SAMPLE_RATE)
        else:
            _convert(sound, clip, pitch, ELEVEN_PACE)
            times = [{**t, "start": t["start"] / ELEVEN_PACE, "end": t["end"] / ELEVEN_PACE} for t in times]
            speech = _wav_seconds(clip)
        duration = round(max(shortest, speech + pad), 3)
        timings.append(SceneTiming(start=round(cursor, 3), duration=duration, words=_match(words, times, cursor + 0.1, speech)))
        clips.append(clip)
        cursor += duration
    joined = audio_dir / "voice.joined.wav"
    _concat_with_padding(clips, timings, joined)
    _ffmpeg(joined, audio_dir / "voice.wav", f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample={SAMPLE_RATE}")  # as loud as other short videos
    for clip in (*clips, joined):
        clip.unlink(missing_ok=True)
    return "elevenlabs", timings, round(cursor, 3)


def _match(words: list[str], times: list[dict], start: float, speech: float) -> list[tuple[str, float, float]]:
    """Give the script's words the times they were really said. Words split differently share the time between their
    neighbours."""
    from difflib import SequenceMatcher

    def norm(w: str) -> str:
        return re.sub(r"[^\w\u0900-\u097F]", "", w).lower()

    if not times or not words:
        return _word_times(words, start, speech)
    if len(times) == len(words):
        return [(w, round(start + t["start"], 3), round(start + t["end"], 3)) for w, t in zip(words, times)]
    out: list[tuple[str, float, float]] = []
    for tag, a, b, c, d in SequenceMatcher(None, [norm(w) for w in words], [norm(t["text"]) for t in times], autojunk=False).get_opcodes():
        if tag == "equal":
            out += [(w, round(start + t["start"], 3), round(start + t["end"], 3)) for w, t in zip(words[a:b], times[c:d])]
        elif b > a:
            begin = times[c]["start"] if d > c else (times[c - 1]["end"] if c else 0.0)
            end = times[d - 1]["end"] if d > c else (times[c]["start"] if c < len(times) else max(speech, begin))
            out += _word_times(words[a:b], start + begin, max(end - begin, 0.01))
    return out


def _convert(src: Path, out: Path, pitch: float = 1.0, pace: float = 1.0) -> None:
    """Any sound file to the format scenes are joined in, higher or lower and quicker or slower."""
    tune = f"aresample={SAMPLE_RATE}" + (f",asetrate={round(SAMPLE_RATE * pitch)},aresample={SAMPLE_RATE},atempo={1 / pitch:.4f}" if abs(pitch - 1) > 0.005 else "") + f",atempo={pace}"
    _ffmpeg(src, out, tune)


def _ffmpeg(src: Path, out: Path, tune: str) -> None:
    subprocess.run([config.settings.hyperframes_ffmpeg_path or "ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", tune, "-ac", "1",
                    "-c:a", "pcm_s16le", str(out)], check=True, capture_output=True, timeout=120)


def _say_to_wav(text: str, out: Path, voice_name: str = "", rate: int = 0, pitch: float = 1.0) -> None:
    aiff = out.with_suffix(".aiff")
    s = config.settings
    subprocess.run(["say", "-v", voice_name or s.studio_say_voice, "-r", str(rate or s.studio_say_rate),
                    "-o", str(aiff), text],
                   check=True, capture_output=True, timeout=120)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", f"LEI16@{SAMPLE_RATE}", "-c", "1", str(aiff), str(out)],
                   check=True, capture_output=True, timeout=120)
    aiff.unlink(missing_ok=True)
    if abs(pitch - 1) > 0.005 and shutil.which("ffmpeg"):
        plain = out.with_suffix(".plain.wav")
        out.replace(plain)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(plain), "-af", f"asetrate={round(SAMPLE_RATE * pitch)},aresample={SAMPLE_RATE},atempo={1 / pitch:.4f}",
                        "-ac", "1", "-c:a", "pcm_s16le", str(out)], check=True, capture_output=True, timeout=120)
        plain.unlink(missing_ok=True)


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
               shortest: float = MIN_SCENE_SEC, voices: dict[int, tuple[str, float]] | None = None) -> tuple[str, list[SceneTiming], float]:
    """Write audio/voice.wav (if voiced) and return (provider, timings, total seconds)."""
    provider = resolve_provider()
    voice_name, rate = pick_voice(style_id) if provider == "say" else ("", 0)
    if voices is None:
        voices = {n: (v, 1.0) for n, v in cast(board, voice_name).items()} if provider == "say" else {}
    audio_dir = project / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    timings: list[SceneTiming] = []
    clips: list[Path] = []
    cursor = 0.0
    for index, scene in enumerate(board.scenes):
        words = _words(scene.voiceover or scene.headline)
        if provider == "say":
            clip = audio_dir / f"scene_{index:02d}.wav"
            name, pitch = voices.get(scene.speaker) or next(iter(voices.values()), (voice_name, 1.0))
            _say_to_wav(" ".join(words), clip, name, rate, pitch)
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
