"""The cast: who plays whom, saved characters, voices, and changing them on a video that exists."""
from __future__ import annotations

import json

import pytest

from tests.test_studio import _studio_env  # noqa: F401  (isolated env and cleanup)

TALK = "Nora: Did you save anything?\nGrandpa: Not a thing.\nNora: Then start with 20 dollars today."


@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient

    from orchestrator import worker
    from orchestrator.main import app

    calls = {"ingest": [], "voices": []}
    monkeypatch.setattr(worker.ingest_edit_job, "delay", lambda rid: calls["ingest"].append(rid))
    monkeypatch.setattr(worker.revoice_job, "delay", lambda rid: calls["voices"].append(rid))
    c = TestClient(app)
    c.calls = calls
    return c


def _member(who, **kw):
    from orchestrator.studio.cast import Member

    return Member(character=who, **kw)


def _made(client, style="kitchen-table", script=TALK, cast=(), mode="faceless"):
    """A video from a script, taken through the real first cut."""
    import asyncio

    from orchestrator.studio.editor_pipeline import ingest

    res = client.post("/v1/studio/projects", data={"mode": mode, "style": style, "script": script,
                                                    "cast": json.dumps([m.model_dump() for m in cast])})
    assert res.status_code == 200, res.text
    reel = asyncio.run(ingest(res.json()["id"]))
    assert reel.status.value == "editing", reel.error
    return reel


def test_script_names_pick_their_character():
    from orchestrator.studio.cast import fill

    dev, mei = _member("dev"), _member("mei", name="Priya")
    assert [m.character for m in fill([dev, mei], ["Priya", "Dev"])] == ["mei", "dev"]
    got = fill([dev], ["Ravi", "Zoya"])  # Dev is called Ravi here; Zoya was not picked but is known
    assert [(m.character, m.name) for m in got] == [("dev", "Ravi"), ("zoya", "Zoya")]
    assert len({m.character for m in fill([], ["A", "B", "C", "D"])}) == 3
    assert fill([dev], [""])[0].name == "Dev"


def test_a_character_is_cleaned_up():
    from pydantic import ValidationError

    m = _member("asha", name=" Nani:  ji ", outfit="cape", color="red;}")
    assert (m.name, m.outfit, m.color) == ("Nani ji", "", "")
    assert m.full().outfit == "cardigan"
    with pytest.raises(ValidationError):
        _member("nobody")


def test_every_character_and_outfit_can_be_drawn():
    """The Python lists and the drawings name the same people, clothes and places."""
    import re

    from orchestrator.studio import cast, worlds2d

    js = (worlds2d.JS_DIR / "cast.js").read_text()
    heads, clothes = js.split("const OUTFITS = {")
    assert set(re.findall(r"^  (\w+): \{ ?", heads, re.M)) >= {c["character"] for c in cast.built_in() if c["art"] == "2d"}
    assert set(re.findall(r"^  (\w+): \(c, skin\)", clothes, re.M)) == set(cast.OUTFITS)
    places = (worlds2d.JS_DIR / "places.js").read_text()
    for world in worlds2d.WORLDS.values():
        if "place" in world:
            assert f"\n  {world['place']}: {{" in places
            assert all(_member(c) for c in world["cast"])


def test_two_people_never_share_a_clip_id_or_a_name():
    from orchestrator.studio import worlds2d
    from orchestrator.studio.acting import Beat

    beats = [Beat(0, 2, [("Hello", 0, 1)], speaker=0, name="Nora"), Beat(2, 4, [("Hi", 2, 3)], speaker=1, name="</script>")]
    page = worlds2d.build("park-bench", beats, 4)
    data = json.loads(page.script.split("const D = ", 1)[1].split(";\n", 1)[0])
    assert len({m["name"] for m in data["cast"]}) == 2 and "</script>" not in page.script
    assert worlds2d.seats("park-bench", beats[:1], [_member("dev"), _member("leo")])[1].character == "leo"  # listens


def test_picked_characters_play_the_script(client):
    reel = _made(client, cast=[_member("victor", name="Grandpa", outfit="hoodie"), _member("nora")])
    assert [(m.character, m.name) for m in reel.cast] == [("nora", "Nora"), ("victor", "Grandpa")]
    assert reel.cast[1].outfit == "hoodie"
    res = client.post("/v1/studio/projects", data={"mode": "faceless", "style": "library", "script": TALK, "cast": '[{"character": "x"}]'})
    assert res.status_code == 422


def test_other_styles_have_no_cast(client):
    reel = _made(client, style="stick-fable", cast=[_member("dev")])
    assert client.put(f"/v1/studio/reels/{reel.id}/cast", json={"cast": [{"character": "mei"}]}).status_code == 409


def test_changing_the_cast(client):
    reel = _made(client)
    body = {"cast": [{"character": "mei", "name": "Didi", "color": "#112233"}]}
    got = client.put(f"/v1/studio/reels/{reel.id}/cast", json=body).json()
    assert got["cast"][0] | {} == {**got["cast"][0], "character": "mei", "name": "Didi", "color": "#112233"}
    assert len(got["cast"]) == 2, "someone who speaks was left out"
    assert not client.calls["voices"], "a silent video has no voices to record"


def test_a_new_voice_records_the_lines_again(client, monkeypatch):
    import asyncio

    from orchestrator.studio import store, voice
    from orchestrator.studio.editor_pipeline import revoice, spoken_by

    monkeypatch.setattr(voice, "available_voices", lambda: {"Samantha", "Rishi", "Daniel", "Moira", "Karen", "Tessa"})
    reel = _made(client)
    reel.voice, reel.edit.source = "say", ""
    reel.recorded = spoken_by(reel)
    reel.edit.words[2].cut = True
    store.reel_store.save(reel)
    cast = [m.model_dump() for m in reel.cast]
    cast[0]["color"] = "#445566"
    assert client.put(f"/v1/studio/reels/{reel.id}/cast", json={"cast": cast}).json()["status"] == "editing"
    assert not client.calls["voices"], "a new colour needs no new recording"
    cast[0]["voice"] = "Tessa"
    assert client.put(f"/v1/studio/reels/{reel.id}/cast", json={"cast": cast}).json()["status"] == "ingesting"
    assert client.calls["voices"] == [reel.id]
    done = asyncio.run(revoice(reel.id))
    assert done.status.value == "editing" and not done.error
    assert [w.text for w in done.edit.words] == [w.text for w in reel.edit.words] and done.edit.words[2].cut
    assert done.recorded[0].startswith("Tessa@1.0*") and done.recorded == spoken_by(done)


def test_saved_characters_come_back(client):
    made = client.post("/v1/studio/characters", json={"character": "theo", "name": "Baba", "outfit": "kurta"}).json()
    listed = client.get("/v1/studio/characters").json()
    assert listed["characters"][0]["id"] == made["id"] and len(listed["characters"]) == 15
    client.put(f"/v1/studio/characters/{made['id']}", json={"character": "theo", "name": "Papa"})
    assert client.get("/v1/studio/characters").json()["characters"][0]["name"] == "Papa"
    client.delete(f"/v1/studio/characters/{made['id']}")
    assert len(client.get("/v1/studio/characters").json()["characters"]) == 14
    client.post(f"/v1/studio/characters/{made['id']}/restore")
    assert client.get("/v1/studio/characters").json()["characters"][0]["name"] == "Papa"
    assert client.put("/v1/studio/characters/nope", json={"character": "theo"}).status_code == 404
    assert "HEADS" in client.get("/v1/studio/characters/portrait").text


def test_a_place_is_offered_as_characters(client):
    styles = {s["id"]: s for s in client.get("/v1/studio/styles").json()}
    assert styles["studio-host"]["recipe"]["section"] == "host" and styles["studio-host"]["recipe"]["speakers"] == 3
    assert styles["creature-host"]["recipe"]["section"] == "world"
    assert styles["desk-pet"]["recipe"]["section"] == styles["night-desk"]["recipe"]["section"] == "cast3d"
    assert "SAID" in client.get("/v1/studio/characters/portrait?art=3d").text


def test_the_3d_cast_can_be_drawn():
    """The Python list and the drawings name the same characters, colours and extras."""
    import re

    from orchestrator.studio import cast, worlds3d

    kit = worlds3d._kit()
    for who in (c for c in cast.built_in() if c["art"] == "3d"):
        body = re.search(rf"^  {who['character']}: \{{(.*)\}},$", kit, re.M) or re.search(r"^  bhai: \{(.*)\},$", kit, re.M)
        assert f'"{who["color"]}"' in body[1], who["character"]
    assert all(f'outfit === "{o}"' in kit for o in cast.OUTFITS_3D if o != "plain")


def test_the_two_casts_never_share_a_video(client):
    reel = _made(client, style="night-desk", cast=[_member("victor"), _member("dabbu", color="#112233")])
    assert [(m.character, m.name, m.color) for m in reel.cast][0] == ("dabbu", "Nora", "#112233")
    assert {m.art for m in reel.cast} == {"3d"} and len(reel.cast) == 2
    got = client.put(f"/v1/studio/reels/{reel.id}/cast", json={"cast": [{"character": "nora"}]}).json()
    assert [m["character"] for m in got["cast"]] == ["nila", "momo"]


def test_the_desk_follows_the_cast():
    from orchestrator.studio import worlds3d
    from orchestrator.studio.acting import Beat

    one = [Beat(0, 2, [("Hello", 0, 1), ("there", 1, 2)])]
    alone = worlds3d.direct("desk-pet", one, 2, cast=[_member("kiki", outfit="party")])
    assert alone["cast"] == [{"character": "kiki", "outfit": "party", "color": "#b9a5ea"}] and len(alone["acts"]) == 1
    assert len(worlds3d.direct("night-desk", one, 2)["acts"]) == 2, "an older video keeps both friends"
    many = [Beat(n, n + 1, [("Hi", n, n + 1)], speaker=n) for n in range(4)]
    assert {s["who"] for s in worlds3d.direct("desk-pet", many, 4)["shots"]} == {0, 1}
    assert "Tiny" in worlds3d.build("desk-pet", many, 4, cast=[_member("dabbu", name="Tiny"), _member("bolt")]).body
