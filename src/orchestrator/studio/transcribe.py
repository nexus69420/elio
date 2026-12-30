"""Transcriber agent: word-level timestamps for uploaded footage or voice (local faster-whisper)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path

from orchestrator import config
from orchestrator.studio.media import extract_audio_f32, sound_only
from orchestrator.studio.schemas import Word

_models: dict[str, object] = {}
_lock = threading.Lock()


class TranscribeError(RuntimeError):
    pass


def _model(name: str):
    with _lock:
        if name not in _models:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:  # pragma: no cover - optional dependency
                raise TranscribeError("Transcription needs faster-whisper: pip install faster-whisper") from exc
            _models[name] = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=4)
        return _models[name]


def transcribe(path: Path, language: str = "", *, timeout: float = 1800) -> tuple[list[Word], str]:
    """Return (words, detected language). Hinglish speakers can pass language="en" to get Latin script.

    Runs in a fresh interpreter: CTranslate2's thread pool spins forever inside a forked Celery
    worker, and a separate process also frees the model's memory when it is done.
    """
    env = dict(os.environ)
    src = str(Path(__file__).resolve().parents[2])
    env["PYTHONPATH"] = src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "orchestrator.studio.transcribe", str(path), language],
            capture_output=True, text=True, timeout=timeout, env=env,
        )
    except subprocess.TimeoutExpired as exc:
        raise TranscribeError("Transcription took too long. Try a shorter clip.") from exc
    lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")]
    if not lines:
        tail = (proc.stderr or "").strip().splitlines()[-3:]
        raise TranscribeError("Transcription failed: " + (" ".join(tail) or f"exit code {proc.returncode}"))
    data = json.loads(lines[-1])
    if data.get("error"):
        raise TranscribeError(data["error"])
    return [Word(**w) for w in data["words"]], data.get("language", language)


def write_down(path: Path, language: str = "", seconds: float = 0) -> tuple[list[Word], str, str]:
    """An uploaded recording as words, by ElevenLabs when it is connected and allowed, else on this computer. Only the
    sound is sent. Returns (words, language, note); the note says why ElevenLabs did not do it."""
    import asyncio

    from orchestrator.studio import elevenlabs

    note = ""
    try:
        wanted = config.settings.studio_whisper_model in ("", "auto") and elevenlabs.connected() and elevenlabs.subtitles_wanted()
    except Exception:  # noqa: BLE001 - no Redis: this computer can still listen
        wanted = False
    if wanted:
        try:
            heard, spoken = asyncio.run(elevenlabs.listen(sound_only(path), seconds=seconds))
            words = _tidy(heard)
            if language == "en" and any("\u0900" <= c <= "\u097f" for w in words for c in w.text):
                note = "You asked for English letters, and ElevenLabs writes Hindi in Hindi script."
            elif words:
                return words, spoken or language, ""
            else:
                note = "ElevenLabs heard no speech."
        except elevenlabs.ElevenLabsError as exc:
            note = str(exc)
        note += " The subtitles were made on this computer instead."
    return (*transcribe(path, language), note)


def _tidy(heard: list[dict]) -> list[Word]:
    """Words in order, none overlapping the one before."""
    words: list[Word] = []
    for w in sorted(heard, key=lambda w: w["start"]):
        start = max(w["start"], words[-1].end if words else 0.0)
        words.append(Word(text=w["text"].strip(), start=round(start, 3), end=round(max(w["end"], start + 0.04), 3)))
    return words


def _on_disk(name: str) -> bool:
    """The model was downloaded before. Elio never starts a 1.5 GB download in the middle of an edit."""
    from faster_whisper.utils import download_model

    try:
        return (Path(download_model(name, local_files_only=True)) / "model.bin").exists()
    except Exception:  # noqa: BLE001 - not there
        return False


def _pick_model(audio, language: str):
    """The model for this recording, and its language."""
    choice = config.settings.studio_whisper_model or "auto"
    if choice != "auto":
        return _model(choice), language
    small = _model("small")
    if not language:
        language, _, _ = small.detect_language(audio, vad_filter=True)
    if language == "en" or not _on_disk("medium"):
        return small, language
    _models.pop("small", None)
    return _model("medium"), language


def _number_tail(prev: str, text: str) -> bool:
    """Whisper sometimes splits a number at its thousands separator or decimal point."""
    return bool(prev) and prev[-1].isdigit() and len(text) > 1 and text[0] in ",." and text[1].isdigit()


def transcribe_here(path: Path, language: str = "") -> tuple[list[Word], str]:
    """In-process transcription (used by the subprocess entry point below)."""
    audio = extract_audio_f32(path)
    if audio.size < 1600:
        raise TranscribeError("The recording is too short to transcribe.")
    model, language = _pick_model(audio, language)
    segments, info = model.transcribe(audio, word_timestamps=True, language=language or None,
                                      vad_filter=True, vad_parameters={"min_silence_duration_ms": 300, "speech_pad_ms": 120},
                                      condition_on_previous_text=False)
    words: list[Word] = []
    for segment in segments:
        for w in segment.words or []:
            text = (w.word or "").strip()
            if not text:
                continue
            start, end = float(w.start), float(max(w.end, w.start + 0.04))
            if words and _number_tail(words[-1].text, text):  # "2" ",000" -> "2,000"
                words[-1] = Word(text=words[-1].text + text, start=words[-1].start, end=round(end, 3))
                continue
            if words and start < words[-1].end:  # whisper occasionally overlaps neighbours
                start = words[-1].end
                end = max(end, start + 0.04)
            words.append(Word(text=text, start=round(start, 3), end=round(end, 3)))
    if not words:
        raise TranscribeError("No speech was found in that file.")
    return words, info.language or language


def _main(argv: list[str]) -> int:
    path, language = Path(argv[0]), (argv[1] if len(argv) > 1 else "")
    try:
        words, lang = transcribe_here(path, language)
        print(json.dumps({"words": [w.model_dump(include={"text", "start", "end"}) for w in words], "language": lang}))
    except Exception as exc:  # reported to the parent as data, never a traceback on stdout
        print(json.dumps({"error": str(exc) or exc.__class__.__name__}))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
