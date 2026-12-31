"""Characters in an editing style: filmed in a place, then cut like anyone's own video."""
from __future__ import annotations

import asyncio
import json

import pytest

from tests.test_studio import _studio_env  # noqa: F401
from tests.test_studio_cast import TALK, _made, _member, client  # noqa: F401


@pytest.fixture
def set_(monkeypatch, client):  # noqa: F811
    """No browser: each filming is noted and leaves empty files behind."""
    from orchestrator import worker
    from orchestrator.studio import media, render, speaker

    client.calls["film"], client.shots = [], []
    monkeypatch.setattr(worker.film_job, "delay", lambda rid: client.calls["film"].append(rid))

    def shoot(folder, out, quality=""):
        client.shots.append(folder.name)
        out.write_bytes(b"v")
        return out

    def run(cmd, timeout=0):
        open(cmd[-1], "wb").write(b"v")
    monkeypatch.setattr(render, "render", shoot)
    monkeypatch.setattr(media, "_run", run)
    monkeypatch.setattr(media, "extract_frame", lambda *a: None)
    monkeypatch.setattr(speaker, "merge", lambda video, mask, dst: dst.write_bytes(b"c"))
    return client


def _film(client, look="behind-you", place="kitchen-table", script=TALK, cast=(), mode="faceless"):  # noqa: F811
    from orchestrator.studio.editor_pipeline import ingest

    res = client.post("/v1/studio/projects", data={"mode": mode, "style": look, "place": place, "script": script,
                                                    "cast": json.dumps([m.model_dump() for m in cast])})
    assert res.status_code == 200, res.text
    reel = asyncio.run(ingest(res.json()["id"]))
    assert reel.status.value == "editing", reel.error
    return reel


def _html(reel):
    from orchestrator.studio.footage import build_footage_html

    return build_footage_html(reel, source_duration=reel.take.duration)[0]


@pytest.mark.parametrize("look", ["clean-cut", "behind-you", "say-it-loud", "one-colour", "marker-notes", "top-stage", "paper-cut", "live-checklist", "glass-cards", "podcast-film"])
def test_every_editing_style_cuts_a_character(set_, look):
    from orchestrator.studio.editor_pipeline import wants_cutout

    reel = _film(set_, look, script="Three small habits save money.\nFirst, write down what you spend.\nThen wait one day before you buy.")
    assert reel.take.path in _html(reel) and reel.take.face and "audio/voice.wav" not in _html(reel)
    assert sorted(set_.shots) == (["matte", "take"] if wants_cutout(look) else ["take"])
    assert bool(reel.take.cutout) == wants_cutout(look)


def test_every_line_keeps_its_speaker(set_):
    from orchestrator.studio import filming

    reel = _film(set_, "clean-cut", cast=[_member("nora"), _member("dev", name="Grandpa")])
    said = [(b.speaker, b.text) for b in filming.beats(reel)]
    assert [who for who, _ in said] == [0, 1, 0]
    assert all(ln.card for ln in reel.edit.lines)


def test_a_style_change_keeps_the_voice_and_the_footage(set_):
    reel = _spoken(set_, "clean-cut")
    voice, name = list(reel.recorded), reel.take.name

    def wear(style, place=""):
        now = set_.get(f"/v1/studio/reels/{reel.id}").json()
        res = set_.put(f"/v1/studio/reels/{reel.id}/edit", json={"edit": now["edit"], "style": style, "place": place})
        assert res.status_code == 200, res.text
        res = set_.post(f"/v1/studio/reels/{reel.id}/edit/redirect?style_too=true")
        assert res.status_code == 200, res.text
        return res.json()

    from orchestrator.studio.editor_pipeline import film

    got = wear("marker-notes")
    assert got["status"] == "editing" and got["take"]["name"] == name and not set_.calls["film"]
    got = wear("glass-cards")  # the same footage, now also cut out
    assert got["status"] == "ingesting" and set_.calls["film"] == [reel.id]
    set_.shots.clear()
    assert asyncio.run(film(reel.id)).take.name == name and set_.shots == ["matte"]
    got = wear("kitchen-table")  # back to the scene, in whole sentences
    assert got["status"] == "editing" and [ln["card"]["speaker"] for ln in got["edit"]["lines"]] == [0, 1, 0]
    got = wear("clean-cut", "park-bench")  # somewhere else
    assert got["place"] == "park-bench" and got["status"] == "ingesting" and len(set_.calls["film"]) == 2
    assert not set_.calls["voices"] and got["recorded"] == voice
    after = asyncio.run(film(reel.id))
    assert after.take.name != name and len(list((_dir(reel) / "media").glob("take_*"))) == 1


def _spoken(client, *args, **kw):  # noqa: F811
    """A video whose voice Elio could record again (tests have no voice, so it is only noted)."""
    from orchestrator.studio import store

    reel = _film(client, *args, **kw)
    reel.voice = "say"
    return store.reel_store.save(reel)


def test_drawn_characters_come_back_from_3d(set_):
    from orchestrator.studio import editor_pipeline as ep, filming

    reel = _spoken(set_, "clean-cut", script="One line to say.", cast=[_member("mei", name="Priya")])
    before = ep.spoken_by(reel)
    filming.restyle(reel, "clean-cut", "desk-pet")
    ep.recast(reel)
    assert ep.seat(reel)[0].art == "3d"
    filming.restyle(reel, "clean-cut", "kitchen-table")
    ep.recast(reel)
    assert ep.seat(reel)[0].name == "Priya" and ep.spoken_by(reel) == before


def test_a_slow_model_is_not_waited_for(set_, monkeypatch):
    from orchestrator.llm import client as llm
    from orchestrator.studio import edit

    class Slow:
        stub = False

        async def chat_json(self, **kw):
            await asyncio.sleep(30)
    words = [edit.Word(text=t, start=n * 0.4, end=n * 0.4 + 0.3) for n, t in enumerate("Move the charger out of the bedroom tonight.".split())]
    monkeypatch.setattr(llm, "llm_client", Slow())
    assert asyncio.run(edit.direct(words, "talking_head", [], patience=0.05))


def test_the_style_changes_on_the_frame_the_take_does():
    from orchestrator.studio import edit as em, worlds2d, worlds3d
    from orchestrator.studio.acting import Beat
    from orchestrator.studio.schemas import Edit, Line, Scene, Word

    text = ["Move", "the", "phone.", "Why", "does", "it", "matter?", "You", "will", "sleep."]
    words = [Word(text=t, start=round(0.1 + n * 0.413, 3), end=round(0.4 + n * 0.413, 3)) for n, t in enumerate(text)]
    lines = [Line(first=a, last=b, card=Scene(headline="x", speaker=who)) for a, b, who in ((0, 2, 0), (3, 6, 1), (7, 9, 0))]
    edit = Edit(source="as_take", words=words, lines=lines, max_pause=0.35)
    tl = em.build_timeline(edit, 4.4)
    em.meet_turns(edit, tl)
    said = [Beat(words[ln.first].start, words[ln.last].end, [(w.text, w.start, w.end) for w in words[ln.first:ln.last + 1]], speaker=ln.card.speaker) for ln in lines]
    for a, b in zip(said, said[1:]):
        a.end = b.start
        a.headline = b.headline = "x"
    pages = (worlds2d.film("kitchen-table", said, 4.4, []).script, worlds3d.film("night-desk", said, 4.4, []).script)
    offset = tl.segments[0].media_start  # nothing is cut in between
    assert len(tl.segments) == 1
    for before, line, span in zip(lines, lines[1:], tl.line_spans[1:]):
        switch = em.turn(words[before.last].end, words[line.first].start)
        shown = next(n for n in range(200) if n / 30 >= span[0])  # the first frame in the new framing
        frame = lambda n: int((n / 30 + offset) * 30 + 1e-6) / 30  # noqa: E731 - the take's own frame at that moment
        assert frame(shown) >= switch - 1e-6 > frame(shown - 1) + 1e-6
        assert all(str(round(switch - 0.001, 3)) in page for page in pages)


def _dir(reel):
    from orchestrator.studio import store

    return store.project_dir(reel.id)


def test_new_clothes_and_moods_are_filmed_again(set_):
    from orchestrator.studio.editor_pipeline import needs_film

    reel = _spoken(set_, "clean-cut", script="I said it once. I will say it again.", cast=[_member("nora")])
    assert not needs_film(reel)
    res = set_.put(f"/v1/studio/reels/{reel.id}/cast", json={"cast": [_member("nora", color="#112233").model_dump()]})
    assert res.json()["status"] == "ingesting" and set_.calls["film"] == [reel.id] and not set_.calls["voices"]
    reel.edit.lines[0].mood = "wow"
    assert needs_film(reel)


def test_cuts_never_need_new_footage(set_):
    from orchestrator.studio.editor_pipeline import needs_film

    reel = _film(set_, "clean-cut")
    reel.edit.words[1].cut = True
    reel.edit.lines[0].layout = "popin"
    assert not needs_film(reel)


def test_an_editing_style_needs_someone_to_film(set_):
    def ask(**data):
        return set_.post("/v1/studio/projects", data={"mode": "faceless", "script": "Hello there, this is a test.", **data})

    assert ask(style="clean-cut").status_code == 422
    assert ask(style="clean-cut", place="paper-cut").status_code == 422
    reel = _made(set_, script="Just one line to say.")
    now = set_.get(f"/v1/studio/reels/{reel.id}").json()
    got = set_.put(f"/v1/studio/reels/{reel.id}/edit", json={"edit": now["edit"], "style": "clean-cut"}).json()
    assert got["place"] == "kitchen-table"


def test_a_failed_filming_says_so(set_, monkeypatch):
    from orchestrator.studio import render
    from orchestrator.studio.editor_pipeline import film

    reel = _film(set_, "clean-cut")
    reel.place = "park-bench"
    from orchestrator.studio import store

    store.reel_store.save(reel)
    monkeypatch.setattr(render, "render", lambda *a, **k: (_ for _ in ()).throw(render.RenderError("no browser")))
    got = asyncio.run(film(reel.id))
    assert got.status.value == "editing" and "no browser" in got.error


@pytest.mark.parametrize("place,who", [("kitchen-table", "nora"), ("desk-pet", "dabbu"), ("night-desk", "momo")])
def test_the_matte_is_the_same_take(place, who):
    from orchestrator.studio import worlds2d, worlds3d
    from orchestrator.studio.acting import Beat

    module = worlds2d if place in worlds2d.WORLDS else worlds3d
    beats = [Beat(0.1, 1.4, [("Hello", 0.1, 0.6), ("there.", 0.7, 1.4)], headline="Hello there.")]
    take, matte = (module.film(place, beats, 2.0, [_member(who)], matte=m).script for m in (False, True))
    assert take != matte
    assert matte.replace('"matte": true', '"matte": false').replace('"matte":true', '"matte":false').replace('"film":"matte"', '"film":"take"').replace('"film": "matte"', '"film": "take"') == take
