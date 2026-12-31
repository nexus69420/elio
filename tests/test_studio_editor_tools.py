"""The editor's own tools: writing the script, splitting lines, clip starts, music, captions, copies and downloads."""
import re

import pytest

from orchestrator.studio import edit as edit_mod
from orchestrator.studio.schemas import Asset, Edit, Hit, Line, Reel, Scene, Word
from tests.test_studio_cast import TALK, _made, client  # noqa: F401


def _edit():
    texts = "Save money today. | Cook two dinners. | Then sleep well.".split(" | ")
    words, lines = [], []
    for n, text in enumerate(texts):
        first = len(words)
        for t in text.split():
            words.append(Word(text=t, start=len(words) * 0.4, end=len(words) * 0.4 + 0.3))
        lines.append(Line(first=first, last=len(words) - 1, layout="explainer", card=Scene(headline=text, speaker=n % 2, name=["Asha", "Dev"][n % 2])))
    return Edit(words=words, lines=lines)


def _said(edit):
    return [edit_mod.line_text(edit.words, ln) for ln in edit.lines]


def test_the_script_can_be_reordered_changed_repeated_and_added_to():
    edit = _edit()
    a, b, c = edit.lines
    b.hits, b.zoom_word, b.mood = [Hit(block="flash", word=b.first + 1)], b.first + 1, "happy"
    assert edit_mod.set_script(edit, [{"id": c.id, "say": "Then sleep well."}, {"id": b.id, "say": "Cook two dinners."},
                                      {"id": "", "say": "Or  order in.", "speaker": 1}, {"id": b.id, "say": "Cook two dinners."}])
    assert _said(edit) == ["Then sleep well.", "Cook two dinners.", "Or order in.", "Cook two dinners."]
    edit_mod.check_lines(edit)
    moved = edit.lines[1]
    assert edit.words[moved.hits[0].word].text == "two" and edit.words[moved.zoom_word].text == "two" and moved.mood == "happy"
    assert edit.lines[2].card.name == "Dev" and edit.lines[2].card.headline == "Or order in"
    starts = [w.start for w in edit.words]
    assert starts == sorted(starts)


def test_a_small_fix_keeps_the_words_on_screen_and_a_new_line_does_not():
    edit = _edit()
    edit.lines[1].card.headline = "MY OWN TITLE"
    ids = [ln.id for ln in edit.lines]
    edit_mod.set_script(edit, [{"id": ids[1], "say": "Cook three dinners."}])
    assert edit.lines[0].card.headline == "MY OWN TITLE"
    edit_mod.set_script(edit, [{"id": ids[1], "say": "Walk the dog every evening instead."}])
    assert "dog" in edit.lines[0].card.headline


def test_the_same_script_changes_nothing_and_an_empty_one_is_refused():
    edit = _edit()
    assert not edit_mod.set_script(edit, [{"id": ln.id, "say": t} for ln, t in zip(edit.lines, _said(edit))])
    with pytest.raises(ValueError):
        edit_mod.set_script(edit, [{"id": "", "say": "  "}])


def test_saving_a_script_records_it_and_a_recording_cannot_be_rewritten(client):  # noqa: F811
    reel = _made(client)
    if reel.voice not in ("say", "elevenlabs"):
        pytest.skip("no voice here")
    client.calls["voices"].clear()
    url = f"/v1/studio/reels/{reel.id}/script"
    lines = [{"id": ln.id, "say": edit_mod.line_text(reel.edit.words, ln)} for ln in reel.edit.lines]
    assert client.put(url, json={"lines": lines}).json()["status"] == "editing" and not client.calls["voices"]
    assert client.put(url, json={"lines": lines[:2], "base": "older"}).status_code == 412
    got = client.put(url, json={"lines": lines[:2]}).json()
    assert got["status"] == "ingesting" and client.calls["voices"] == [reel.id] and len(got["edit"]["lines"]) == 2


def test_lines_must_cover_the_words(client):  # noqa: F811
    reel = _made(client)
    url = f"/v1/studio/reels/{reel.id}/edit"
    body = client.get(f"/v1/studio/reels/{reel.id}").json()["edit"]
    first = body["lines"][0]
    split = {**first, "id": "ln_half", "first": first["first"] + 1}
    good = {**body, "lines": [{**first, "last": first["first"]}, split, *body["lines"][1:]]}
    assert client.put(url, json={"edit": good}).status_code == 200
    assert client.put(url, json={"edit": {**body, "lines": body["lines"][1:]}}).status_code == 422


def test_music_loops_to_the_end_and_joins_without_a_click(client):  # noqa: F811
    import wave

    import numpy as np

    from orchestrator.studio import music

    reel = _made(client)
    assert client.post(f"/v1/studio/reels/{reel.id}/music", json={"track": "nope"}).status_code == 404
    for _ in range(2):
        got = client.post(f"/v1/studio/reels/{reel.id}/music", json={"track": "sunny-pluck"}).json()
    assert got["edit"]["music"] == "as_music_sunny-pluck" and sum(a["role"] == "music" for a in got["assets"]) == 1
    track = Asset(**next(a for a in got["assets"] if a["role"] == "music"))
    tags = music.tags(track, 60, 0.14, 9)
    spans = [(float(a), float(b)) for a, b in re.findall(r'data-start="([\d.]+)" data-duration="([\d.]+)"', tags)]
    assert spans[0][0] == 0 and abs(sum(spans[-1]) - 60) < 0.01 and all(abs(a[0] + a[1] - b[0]) < 0.01 for a, b in zip(spans, spans[1:]))
    assert tags.count("data-fade-out") == 1
    with wave.open(str(music.file_for("sunny-pluck"))) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2).astype(float)
    steps = np.abs(np.diff(data, axis=0)).max()
    assert np.abs(data[0] - data[-1]).max() <= steps  # the seam is no bigger a jump than the music itself
    assert client.get("/studio-media/music/sunny-pluck.wav").status_code == 200


def test_a_clip_starts_where_it_is_told_and_repeats_when_too_short():
    from orchestrator.studio.blocks.base import media_el, plays

    clip = Asset(kind="video", path="a.mp4", duration=5, begin=3)
    assert plays(clip, 10, 5) == [(10, 2.0, 3), (12.0, 2.0, 3), (14.0, 1.0, 3)]
    assert plays(Asset(kind="video", path="a.mp4", duration=20), 1, 4) == [(1, 4, 0.0)]
    html = media_el(clip, 10, 5, "pic", "k1")
    assert html.count("<video") == 3 and 'data-media-start="3"' in html and 'id="k1"' in html


def test_captions_move_and_grow_in_every_kind_of_video(client):  # noqa: F811
    from orchestrator.studio import footage

    for style in ("kitchen-table", "desk-pet", "stick-fable"):
        reel = _made(client, style=style, script=TALK)
        plain, _ = footage.build_footage_html(reel, source_duration=60)
        reel.edit.caption_place, reel.edit.caption_size = "bottom", 1.2
        moved, _ = footage.build_footage_html(reel, source_duration=60)
        assert "window.__cap = {" not in plain and "y: 1450, k: 1.2" in moved


def test_a_copy_is_its_own_video_and_a_download_has_a_name(client):  # noqa: F811
    from orchestrator.studio import store

    reel = _made(client)
    copy = client.post(f"/v1/studio/reels/{reel.id}/copy").json()
    assert copy["id"] != reel.id and copy["name"].endswith("(copy)") and copy["media_token"] != reel.media_token
    assert (store.project_dir(copy["id"]) / "index.html").is_file()
    base = client.get(f"/v1/studio/reels/{copy['id']}/media").json()["base"]
    if copy["voice"] != "none":
        res = client.get(f"{base}audio/voice.wav?save=My: video/1")
        assert res.status_code == 200 and 'filename="My video1.wav"' in res.headers["content-disposition"].replace("%20", " ") or "My%20video1" in res.headers["content-disposition"]
    assert Reel.model_validate(client.get(f"/v1/studio/reels/{reel.id}").json()).name != copy["name"]


def test_an_idea_becomes_a_script_to_read_first(client, monkeypatch):  # noqa: F811
    from orchestrator.studio import storyboard
    from orchestrator.studio.schemas import Storyboard

    asked = {}

    async def write(brief, style, **kw):
        asked.update(kw, brief=brief)
        return Storyboard(title="T", scenes=[Scene(headline="a", voiceover="Hi  there.", speaker=0), Scene(headline="b", voiceover="Hello.", speaker=1)])

    monkeypatch.setattr(storyboard, "write_storyboard", write)
    from orchestrator.llm import client as llm

    body = {"idea": "why we never save", "style": "kitchen-table", "seconds": 45, "language": "hinglish", "names": ["Asha", "Dev"]}
    monkeypatch.setattr(type(llm.llm_client), "stub", property(lambda self: False), raising=False)
    res = client.post("/v1/studio/script", json=body)
    assert res.status_code == 200, res.text
    assert res.json()["script"] == "Asha: Hi there.\nDev: Hello."
    assert asked["seconds"] == 45 and "Hinglish" in asked["brief"] and asked["names"] == ["Asha", "Dev"]
