"""Scripts that fit the brief, and plain-words requests that change what is said (and own up when nothing changed)."""
from __future__ import annotations

import asyncio

import pytest

from orchestrator.studio import edit as E
from orchestrator.studio import storyboard as sb
from orchestrator.studio.schemas import Edit, Line, Scene, Word
from tests.test_studio import _studio_env  # noqa: F401  (isolated env and cleanup)
from tests.test_studio_cast import TALK, _made, client  # noqa: F401


def _model(monkeypatch, *replies):
    """A connected model that gives these answers in turn; returns what it was asked."""
    from orchestrator.llm import client as c

    asked, left = [], list(replies)

    async def chat_json(self, **kw):
        asked.append(kw)
        return left.pop(0), {}

    monkeypatch.setattr(c.LLMClient, "chat_json", chat_json)
    monkeypatch.setattr(c.LLMClient, "stub", property(lambda self: False))
    return asked


def _script(n):
    return {"title": "T", "cta_keyword": None, "scenes": [
        {"kind": "point", "headline": "Mondays", "voiceover": "one two three four five six seven eight nine ten", "body": None}] * n}


def _edit():
    words, lines = [], []
    for k, text in enumerate(["Mondays feel long.", "My coffee is cold.", "Tell me yours."]):
        first = len(words)
        words += [Word(text=t, start=k * 2 + i * 0.3, end=k * 2 + i * 0.3 + 0.3) for i, t in enumerate(text.split())]
        lines.append(Line(id=f"l{k}", first=first, last=len(words) - 1, layout="explainer",
                          card=Scene(headline=text, voiceover=text, speaker=k % 2, name=["Dabbu", "Bolt"][k % 2])))
    return Edit(words=words, lines=lines)


def _said(edit):
    return [E.line_text(edit.words, ln) for ln in edit.lines]


@pytest.mark.parametrize("brief,seconds", [
    ("About 25 seconds.", 25), ("a 1 minute story", 60), ("20-30s on tea", 25), ("30-second video", 30),
    ("5 habits", None), ("the 90s were great", None), ("2 seconds", None)])
def test_length_is_read_from_the_brief(brief, seconds):
    assert sb.asked_seconds(brief) == seconds


def test_a_short_script_gets_one_more_go(monkeypatch):
    asked = _model(monkeypatch, _script(3), _script(7))
    board = asyncio.run(sb.write_storyboard("Mondays. About 25 seconds.", "desk-pet", names=["Dabbu"]))
    assert sb.spoken_words(board) == 70 and len(asked) == 2
    assert "72 spoken words" in asked[0]["user"] and "twist" in asked[0]["user"]
    assert "30 spoken words" in asked[1]["user"] and "about 72" in asked[1]["user"]


def test_the_closer_script_is_kept_and_a_good_one_is_not_asked_twice(monkeypatch):
    _model(monkeypatch, _script(5), _script(1))
    assert sb.spoken_words(asyncio.run(sb.write_storyboard("About 25 seconds.", "desk-pet"))) == 50
    asked = _model(monkeypatch, _script(7))
    asyncio.run(sb.write_storyboard("About 25 seconds.", "desk-pet"))
    assert len(asked) == 1


def test_new_words_replace_a_line_and_the_rest_moves_with_them(monkeypatch):
    ed = _edit()
    ed.lines[2].zoom_word = ed.lines[2].first
    asked = _model(monkeypatch, {"summary": "Rewrote everything", "lines": [
        {"id": "l1", "say": "My coffee filed a complaint and then left.", "card": {"headline": "Coffee quit"}}]})
    changed, summary = asyncio.run(E.apply_note(ed, "funnier line 2", [], rewrite=True, characters=True))
    assert _said(ed) == ["Mondays feel long.", "My coffee filed a complaint and then left.", "Tell me yours."]
    assert changed == ["line 2"] and "filed a complaint" in summary and "everything" not in summary
    assert ed.lines[1].card.headline == "Coffee quit" and (ed.lines[1].card.speaker, ed.lines[1].card.name) == (1, "Bolt")
    assert ed.lines[2].zoom_word == ed.lines[2].first
    assert all(a.end <= b.start + 1e-6 for a, b in zip(ed.words, ed.words[1:]))
    assert "twist" in asked[0]["system"]


def test_lines_can_be_added_and_removed(monkeypatch):
    ed = _edit()
    _model(monkeypatch, {"summary": "x", "new_lines": [{"after": "l2", "say": "It was Tuesday.", "headline": "Tuesday", "speaker": 7}],
                         "remove_lines": ["l1"]})
    changed, _ = asyncio.run(E.apply_note(ed, "add a twist", [], rewrite=True))
    assert _said(ed) == ["Mondays feel long.", "Tell me yours.", "It was Tuesday."]
    assert "line 2 removed" in changed and ed.lines[-1].card.name == "Dabbu"


def test_claiming_a_change_that_did_not_happen_is_an_error(monkeypatch):
    ed = _edit()
    same = {"summary": "Changed the final line to a funny twist", "lines": [{"id": "l2", "card": {"headline": "Tell me yours."}}]}
    _model(monkeypatch, same)
    with pytest.raises(ValueError, match="Nothing changed"):
        asyncio.run(E.apply_note(ed, "funnier ending", [], rewrite=True))


def test_recorded_words_are_never_rewritten(monkeypatch):
    ed = _edit()
    asked = _model(monkeypatch, {"summary": "Rewrote it", "lines": [{"id": "l2", "say": "Something else."}]})
    with pytest.raises(ValueError, match="cut but not rewritten"):
        asyncio.run(E.apply_note(ed, "funnier ending", []))
    assert _said(ed)[2] == "Tell me yours." and "real recording" in asked[0]["system"]


def test_asking_for_new_words_records_them(client, monkeypatch):  # noqa: F811
    from orchestrator.studio import store
    from orchestrator.studio.editor_pipeline import needs_voices, revoice

    from orchestrator.config import settings

    monkeypatch.setattr(settings, "studio_voice", "auto")  # a real recording, where the Mac can make one
    reel = _made(client)
    reel = store.reel_store.get(reel["id"] if isinstance(reel, dict) else reel.id)
    if reel.voice != "say":
        pytest.skip("needs the Mac voice")
    last = reel.edit.lines[-1]
    _model(monkeypatch, {"summary": "x", "lines": [{"id": last.id, "say": "Then borrow my piggy bank, it never liked me anyway."}]})
    client.calls["voices"].clear()
    res = client.post(f"/v1/studio/reels/{reel.id}/edit/ask", json={"note": "funnier ending"})
    assert res.status_code == 200 and "piggy bank" in res.json()["summary"]
    assert res.json()["reel"]["status"] == "ingesting" and client.calls["voices"] == [reel.id]
    assert needs_voices(store.reel_store.get(reel.id))
    done = asyncio.run(revoice(reel.id))
    assert not done.error and not needs_voices(done)
    assert _said(done.edit)[-1].endswith("liked me anyway.")
    assert all(a.end <= b.start + 0.05 for a, b in zip(done.edit.words, done.edit.words[1:]))
    source = next(a for a in done.assets if a.role == "source")
    assert done.edit.words[-1].end <= source.duration + 0.1


def test_the_free_models_can_stand_in_for_each_other():
    from orchestrator.llm.free_pool import FREE_CHAT_MODELS

    assert 2 <= len(FREE_CHAT_MODELS) <= 3 and all(m.endswith(":free") for m in FREE_CHAT_MODELS)  # OpenRouter takes three at most
