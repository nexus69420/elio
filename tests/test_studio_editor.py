"""Editor: cuts, timeline, storyboard lines, plain-words edits, composition and the signed media route."""
from __future__ import annotations

import re

import httpx
import pytest

from tests.test_studio import _studio_env  # noqa: F401  (same isolated env and cleanup)


def _words(spec: str):
    """'hello:0-0.4 um:0.5-0.7 world:0.8-1.2' -> [Word]."""
    from orchestrator.studio.schemas import Word

    out = []
    for token in spec.split():
        text, times = token.rsplit(":", 1)
        a, b = times.split("-")
        out.append(Word(text=text, start=float(a), end=float(b)))
    return out


def _edit(words, **kw):
    from orchestrator.studio import edit as E
    from orchestrator.studio.schemas import Edit

    E.mark_fillers(words)
    return Edit(words=words, lines=E.plan_lines(words, "talking_head", []), **kw)


def test_fillers_and_pauses_are_cut():
    from orchestrator.studio.edit import build_timeline

    words = _words("So:0-0.3 um:0.4-0.6 this:0.7-1.0 is:1.05-1.2 big.:1.25-1.6 Next:3.6-3.9 part:3.95-4.3")
    ed = _edit(words, max_pause=0.35)
    tl = build_timeline(ed, 5.0)
    assert 1 not in tl.word_times  # "um" removed
    # three pieces: "So" | "this is big." | "Next part" (the 2 s pause is gone)
    assert len(tl.segments) == 3
    assert tl.total < 5.0 - 2.0
    # output is continuous and ordered
    for a, b in zip(tl.segments, tl.segments[1:]):
        assert abs(a.start + a.duration - b.start) < 1e-6
        assert b.media_start >= a.media_start + a.duration - 1e-6


def test_cut_word_never_leaks_into_neighbours():
    from orchestrator.studio.edit import build_timeline

    words = _words("keep:0-0.5 drop:0.52-0.9 this:0.92-1.3")
    ed = _edit(words, cut_fillers=False)
    ed.words[1].cut = True
    tl = build_timeline(ed, 2.0)
    first, second = tl.segments
    assert first.media_start + first.duration <= 0.52 + 1e-6
    assert second.media_start >= 0.9 - 1e-6


def test_restoring_fillers_keeps_them():
    from orchestrator.studio.edit import build_timeline

    words = _words("So:0-0.3 um:0.32-0.5 yes:0.52-0.9")
    ed = _edit(words, cut_fillers=False)
    assert 1 in build_timeline(ed, 1.0).word_times


def test_lines_cover_every_word_and_read_long_enough():
    from orchestrator.studio.edit import split_lines

    words = _words(" ".join(f"w{i}.:{i * 0.4:.2f}-{i * 0.4 + 0.3:.2f}" if i % 6 == 5 else
                            f"w{i}:{i * 0.4:.2f}-{i * 0.4 + 0.3:.2f}" for i in range(40)))
    spans = split_lines(words)
    assert spans[0][0] == 0 and spans[-1][1] == len(words) - 1
    for (a, b), (c, _) in zip(spans, spans[1:]):
        assert c == b + 1
    for a, b in spans:
        assert words[b].end - words[a].start >= 1.8 or (a, b) == spans[-1]


def test_director_without_a_speaker_only_uses_cards_and_broll():
    from orchestrator.studio import edit as E
    from orchestrator.studio.schemas import Asset

    words = _words(" ".join(f"w{i}:{i * 0.4:.2f}-{i * 0.4 + 0.3:.2f}" for i in range(60)))
    lines = E.plan_lines(words, "voiceover", [Asset(id="as_b", kind="image", role="broll", path="media/b.jpg")])
    assert {ln.layout for ln in lines} <= {"broll", "explainer"}
    assert any(ln.layout == "broll" and ln.broll == "as_b" for ln in lines)


async def test_plain_words_edits_without_a_model():
    from orchestrator.studio import edit as E

    words = _words(" ".join(f"w{i}:{i * 0.4:.2f}-{i * 0.4 + 0.3:.2f}" for i in range(30)) + " aur:12.1-12.3 haan:12.35-12.6")
    ed = _edit(words)
    changed, _ = await E.apply_note(ed, 'warm grade, 2 words per caption, no sfx, line 1 split, cut "aur haan"', [])
    assert ed.grade == "warm" and ed.caption_words == 2 and ed.sfx is False
    assert ed.lines[0].layout == "split" and ed.lines[0].card is not None
    assert ed.words[-1].cut and ed.words[-2].cut
    assert "line 1" in changed
    with pytest.raises(ValueError):
        await E.apply_note(ed, "make it feel more cinematic somehow", [])


def _reel(mode="talking_head"):
    from orchestrator.studio.schemas import Asset, Reel

    words = _words(" ".join(f"word{i}:{i * 0.45:.2f}-{i * 0.45 + 0.35:.2f}" for i in range(30)))
    src = Asset(id="as_src", kind="video" if mode == "talking_head" else "audio", role="source",
                path="media/as_src.mp4" if mode == "talking_head" else "media/as_src.m4a", duration=14.0)
    return Reel(prompt="test", style="kinetic", mode=mode, assets=[src], edit=_edit(words, source="as_src"))


def test_footage_composition_follows_the_contract():
    from orchestrator.studio.footage import build_footage_html

    reel = _reel()
    reel.edit.lines[0].layout = "split"
    page, tl = build_footage_html(reel, source_duration=14.0)
    assert 'data-composition-id="main"' in page and 'window.__timelines["main"]' in page
    videos = re.findall(r"<video [^>]*>", page)
    assert len(videos) == len(tl.segments) >= 1
    for v in videos:
        assert 'class="clip"' in v and "data-media-start" in v and 'data-has-audio="true"' in v
    # the wrapper is never timed (HyperFrames times the <video> itself)
    assert re.search(r'<div id="cam">', page) and not re.search(r'<div id="cam"[^>]*data-start', page)
    # every tween that starts after 0 and sets a "from" state must not paint it at load
    for line in page.splitlines():
        m = re.search(r'tl\.fromTo\(.*\}, ([0-9.]+)\);', line)
        if m and float(m[1]) > 0:
            assert "immediateRender: false" in line, line
    assert f'data-duration="{tl.total:.3f}"' in page


def test_voiceover_composition_has_no_speaker():
    from orchestrator.studio.footage import build_footage_html

    page, _ = build_footage_html(_reel("voiceover"), source_duration=14.0)
    assert "<video" not in page and 'id="cam"' not in page
    assert re.search(r'<audio id="seg0" class="clip"', page)


def test_everything_cut_is_a_clear_error():
    from orchestrator.studio.footage import build_footage_html

    reel = _reel()
    for w in reel.edit.words:
        w.cut = True
    with pytest.raises(ValueError, match="Everything is cut"):
        build_footage_html(reel, source_duration=14.0)


def test_sfx_are_generated_once(tmp_path):
    from orchestrator.studio.media import ensure_sfx

    names = ensure_sfx(tmp_path / "sfx")
    assert set(names) == {"whoosh", "pop", "tick", "riser"}
    first = (tmp_path / "sfx" / "whoosh.wav").stat().st_mtime_ns
    ensure_sfx(tmp_path / "sfx")
    assert (tmp_path / "sfx" / "whoosh.wav").stat().st_mtime_ns == first


async def test_edit_api_and_signed_media(monkeypatch):
    from orchestrator.main import app
    from orchestrator.studio import store as store_mod

    reel = _reel()
    from orchestrator.studio.schemas import ReelStatus

    reel.status = ReelStatus.editing
    store_mod.reel_store.save(reel)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        base = (await client.get(f"/v1/studio/reels/{reel.id}/media")).json()["base"]
        assert reel.media_token in base
        page = await client.get(f"{base}preview.html")
        assert page.status_code == 200 and "elio-time" in page.text
        assert (await client.get(f"/studio-media/{reel.id}/wrong/preview.html")).status_code == 404
        assert (await client.get(f"{base}..%2F..%2Fsettings.json")).status_code == 404
        assert (await client.get(f"{base}../../etc/passwd")).status_code != 200
        assert (await client.get(f"{base}edit.json")).status_code == 404

        body = reel.edit.model_dump()
        body["grade"] = "mono"
        body["words"][0]["cut"] = True
        saved = await client.put(f"/v1/studio/reels/{reel.id}/edit", json={"edit": body, "style": "desi"})
        assert saved.status_code == 200, saved.text
        assert saved.json()["edit"]["grade"] == "mono" and saved.json()["style"] == "desi"
        bad = dict(body, words=body["words"][:-1])
        assert (await client.put(f"/v1/studio/reels/{reel.id}/edit", json={"edit": bad})).status_code == 422

        asked = await client.post(f"/v1/studio/reels/{reel.id}/edit/ask", json={"note": "no captions"})
        assert asked.status_code == 200 and asked.json()["reel"]["edit"]["caption"] == "none"
        tl = (await client.get(f"/v1/studio/reels/{reel.id}/timeline")).json()
        assert tl["total"] > 0 and tl["lines"]


async def test_create_project_validates_inputs():
    from orchestrator.main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        r = await client.post("/v1/studio/projects", data={"mode": "talking_head"})
        assert r.status_code == 422
        r = await client.post("/v1/studio/projects", data={"mode": "talking_head"},
                              files={"file": ("notes.txt", b"hi", "text/plain")})
        assert r.status_code == 422
        r = await client.post("/v1/studio/projects", data={"mode": "nope"})
        assert r.status_code == 422
