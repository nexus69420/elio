"""Names corrected once are written right in later uploads."""
import uuid

import pytest

from orchestrator.studio import spellings as sp
from orchestrator.studio.schemas import Word


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setattr(sp, "REDIS_KEY", f"test:spellings:{uuid.uuid4().hex[:8]}")
    yield
    sp._r().delete(sp.REDIS_KEY)


def _heard(*texts):
    words = [Word(text=t, start=n, end=n + 1) for n, t in enumerate(texts)]
    sp.correct(words)
    return [w.text for w in words]


def test_whole_words_keep_their_punctuation():
    sp.remember("Gopeisa,", " GoPaisa ")
    sp.remember("गोपैसा", "GoPaisa")
    assert _heard("gopeisa.", "“Gopeisa”", "Gopeisapp", "गोपैसा।", "?") == ["GoPaisa.", "“GoPaisa”", "Gopeisapp", "GoPaisa।", "?"]


def test_a_second_correction_replaces_the_first_and_it_can_be_forgotten():
    sp.remember("Gopeisa", "Gopaisa")
    sp.remember("Gopaisa", "GoPaisa")
    assert _heard("Gopeisa", "gopaisa") == ["GoPaisa", "GoPaisa"]
    sp.forget("gopeisa")
    assert _heard("Gopeisa") == ["Gopeisa"]


def test_nothing_empty_and_a_lost_store_never_stops_an_upload(monkeypatch):
    with pytest.raises(ValueError):
        sp.remember("a", "  ")
    monkeypatch.setattr(sp, "remembered", lambda: (_ for _ in ()).throw(sp.redis.ConnectionError()))
    assert _heard("Hello") == ["Hello"]


async def test_a_new_upload_is_planned_with_the_right_name(monkeypatch):
    import subprocess

    from orchestrator.studio import editor_pipeline as ep, store, transcribe
    from orchestrator.studio.schemas import Asset, Reel

    sp.remember("Gopeisa", "GoPaisa")
    monkeypatch.setattr(transcribe, "write_down", lambda *a: (
        [Word(text=t, start=n * 0.4, end=n * 0.4 + 0.3) for n, t in enumerate("Download the Gopeisa app.".split())], "en", ""))
    planned = []
    direct = ep.edit_mod.direct

    async def watch(words, *a):
        planned.append(" ".join(w.text for w in words))
        return await direct(words, *a)

    monkeypatch.setattr(ep.edit_mod, "direct", watch)
    reel = store.reel_store.save(Reel(prompt="t", style="clean-cut", mode="voiceover"))
    try:
        folder = store.project_dir(reel.id) / "media"
        folder.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=300:d=2", str(folder / "v.m4a")], check=True)
        reel.assets = [Asset(id="v", kind="audio", role="source", path="media/v.m4a", duration=2, has_audio=True)]
        store.reel_store.save(reel)
        done = await ep.ingest(reel.id)
        assert done.status.value == "editing", done.error
        assert planned == ["Download the GoPaisa app."] and done.edit.words[2].text == "GoPaisa"
    finally:
        from orchestrator.db import SessionLocal
        from orchestrator.db_models import ReelRow

        with SessionLocal() as session:
            session.query(ReelRow).filter(ReelRow.id == reel.id).delete()
            session.commit()


def test_an_older_copy_never_overwrites_a_newer_edit(monkeypatch):
    from fastapi.testclient import TestClient

    from orchestrator.main import app
    from orchestrator.studio import store
    from orchestrator.studio.schemas import Edit, Line, Reel

    edit = Edit(words=[Word(text="Gopeisa", start=0, end=1)], lines=[Line(first=0, last=0)])
    reel = store.reel_store.save(Reel(prompt="t", style="clean-cut", mode="voiceover", status="editing", edit=edit))
    client, url = TestClient(app), f"/v1/studio/reels/{reel.id}/edit"
    try:
        opened = client.get(f"/v1/studio/reels/{reel.id}").json()
        fixed = {**opened["edit"], "words": [{**opened["edit"]["words"][0], "text": "GoPaisa"}]}
        first = client.put(url, json={"edit": fixed, "base": opened["updated_at"]})
        assert first.status_code == 200
        assert client.put(url, json={"edit": opened["edit"], "base": opened["updated_at"]}).status_code == 412
        assert store.reel_store.get(reel.id).edit.words[0].text == "GoPaisa"
        assert client.put(url, json={"edit": fixed, "base": first.json()["updated_at"]}).status_code == 200
    finally:
        from orchestrator.db import SessionLocal
        from orchestrator.db_models import ReelRow

        with SessionLocal() as session:
            session.query(ReelRow).filter(ReelRow.id == reel.id).delete()
            session.commit()
