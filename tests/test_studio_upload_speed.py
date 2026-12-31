"""Uploads: quick conversion with progress, and a cut-out only the styles that use it wait for."""
from __future__ import annotations

import subprocess

import pytest

from orchestrator.studio import media
from orchestrator.studio import store as store_mod
from orchestrator.studio import editor_pipeline as pipe
from orchestrator.studio.schemas import Asset, Edit, Reel, Word
from tests.test_studio import _studio_env  # noqa: F401  (isolated env and cleanup)


def _clip(path, size="720x1280", rate=60, seconds=2):
    subprocess.run([media._tool("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={size}:r={rate}:d={seconds}",
                    "-f", "lavfi", "-i", f"sine=d={seconds}", "-c:v", "libx264", "-preset", "ultrafast", "-shortest", str(path)], check=True)
    return path


@pytest.fixture
def talking(monkeypatch):
    """A saved talking-head video, and a stand-in for the slow cut-out."""
    cuts = []

    def cut_out(video, dst):
        cuts.append(dst)
        dst.write_bytes(b"cut")
        return True

    monkeypatch.setattr(pipe.speaker, "find_face", lambda video: [0.5, 0.4, 0.3])
    monkeypatch.setattr(pipe.speaker, "cut_out", cut_out)
    reel = Reel(prompt="me", mode="talking_head", style="clean-cut",
                assets=[Asset(id="as_me", kind="video", role="source", path="media/as_me.mp4", duration=2, has_audio=True)],
                edit=Edit(source="as_me", words=[Word(text="hi", start=0, end=1)]))
    (store_mod.project_dir(reel.id) / "media").mkdir(parents=True, exist_ok=True)
    return store_mod.reel_store.save(reel), cuts


def test_a_60_fps_video_becomes_30_with_the_same_length_and_says_how_far_it_is(tmp_path):
    told = []
    info = media.normalize_video(_clip(tmp_path / "in.mp4", "1440x2560"), tmp_path / "out.mp4", on_progress=told.append)
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    assert abs(info["duration"] - 2) < 0.1
    frames = subprocess.run([media._tool("ffprobe"), "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries",
                             "stream=nb_read_packets", "-of", "csv=p=0", str(tmp_path / "out.mp4")], capture_output=True, text=True).stdout
    assert 58 <= int(frames) <= 62
    assert told == sorted(set(told)) and all(0 < n < 100 for n in told)


def test_a_file_that_cannot_be_converted_says_why(tmp_path):
    clip = _clip(tmp_path / "in.mp4", seconds=1)
    with pytest.raises(media.MediaError, match="ffmpeg failed: .+"):
        media.normalize_video(clip, tmp_path)  # a folder is no output file


def test_only_styles_that_use_the_cut_out_wait_for_it(talking):
    reel, cuts = talking
    project, src = store_mod.project_dir(reel.id), pipe.source_asset(reel)
    assert pipe.wants_cutout("behind-you") and not pipe.wants_cutout("clean-cut") and not pipe.wants_cutout("desk-pet")
    pipe.study_speaker(project, src, pipe.wants_cutout("clean-cut"))
    assert src.face and not src.cutout and not cuts
    pipe.study_speaker(project, src, pipe.wants_cutout("behind-you"))
    assert src.cutout == "media/as_me_cut.webm" and len(cuts) == 1


def test_the_late_cut_out_keeps_what_was_edited_meanwhile(talking, monkeypatch):
    reel, cuts = talking
    make = pipe.speaker.cut_out

    def slow(video, dst):
        mine = store_mod.reel_store.get(reel.id)
        mine.edit.grade = "warm"
        store_mod.reel_store.save(mine)
        store_mod.reel_store.rename(reel.id, "Renamed while it ran")
        return make(video, dst)

    monkeypatch.setattr(pipe.speaker, "cut_out", slow)
    pipe.cut_out_later(reel.id)
    after = store_mod.reel_store.get(reel.id)
    assert pipe.source_asset(after).cutout and after.edit.grade == "warm" and after.name == "Renamed while it ran"
    pipe.cut_out_later(reel.id)
    assert len(cuts) == 1
