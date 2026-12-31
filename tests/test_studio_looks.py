"""The new catalogue: looks for a creator's own video, animated worlds from a script, and how the editor uses both."""
from __future__ import annotations

import re

import pytest

from tests.test_studio import _studio_env  # noqa: F401  (isolated env and cleanup)
from tests.test_studio_catalogue import _timed

SCRIPT = ("Hello everyone, this is about money. I saved 300 dollars in one month. "
          "You need three things: a list, a timer and a friend. Then call your bank and ask for a better price.")


def _reel(style: str, *, cut: bool = True, broll: bool = False):
    from orchestrator.studio.edit import plan_lines
    from orchestrator.studio.recipes import get_recipe
    from orchestrator.studio.schemas import Asset, Edit, Reel

    words = _timed(SCRIPT)
    recipe = get_recipe(style)
    clips = [Asset(id="as_b", kind="image", role="broll", path="media/b.jpg")] if broll else []
    source = Asset(id="s", kind="video", role="source", path="media/s.mp4", duration=words[-1].end + 0.5, width=1920, height=1080,
                   has_audio=True, face=[0.45, 0.45, 0.37], cutout="media/s_cut.webm" if cut else "")
    reel = Reel(prompt="t", style=style, mode="talking_head", assets=[source, *clips])
    reel.edit = Edit(source="s", words=words, lines=plan_lines(words, "talking_head", clips, recipe), caption="style",
                     caption_words=recipe.captions.words)
    return reel


def _look_ids():
    from orchestrator.studio.looks import LOOKS

    return list(LOOKS)


@pytest.mark.parametrize("style", _look_ids())
@pytest.mark.parametrize("cut", [True, False])
def test_every_look_draws_with_and_without_a_cut_out(style, cut):
    from orchestrator.studio.footage import build_footage_html

    page, tl = build_footage_html(_reel(style, cut=cut, broll=True), source_duration=40)
    assert 'window.__timelines["main"] = tl' in page and "Math.random" not in page and "undefined" not in page
    assert page.count('src="media/s.mp4"') == len(tl.segments)
    assert ("s_cut.webm" in page) <= cut
    ids = re.findall(r'\bid="([^"]+)"', page)
    assert len(ids) == len(set(ids)), "an id is used twice"
    for sel in set(re.findall(r'tl\.\w+\("#([\w-]+)', page)):
        assert sel in ids, f"moves #{sel}, which is not on the page"


@pytest.mark.parametrize("style", _look_ids())
def test_captions_stay_below_the_face(style):
    """The words sit under the chin (or in their own band), never across the eyes or the mouth."""
    from orchestrator.studio.looks import LOOKS
    from orchestrator.studio.looks.stage import L, Stage, key_word, Said

    look = LOOKS[style]
    reel = _reel(style)
    words = [Said(i, w.text, w.start, w.end) for i, w in enumerate(reel.edit.words[:6])]
    for has_cut in (True, False):
        for layout in ("face", "popin"):
            for n in range(4):
                st = Stage(edit=reel.edit, ratio=16 / 9, face=[0.45, 0.45, 0.37], has_cut=has_cut, total=10, accent="#ff0000")
                ln = L(n=n, start=0, end=3, words=words, line=reel.edit.lines[0], key=key_word(words), phrase="hello", layout=layout,
                       image=None, items=[], stat="")
                st.lines = [ln]
                shot = look.shot(st, ln)
                spot = (shot.cut if has_cut else None) or shot.cam
                assert spot is not None
                if shot.cap_y is not None:
                    assert shot.cap_y >= spot.chin - 5 or shot.cap_y + 90 <= spot.cy - spot.fh * 0.5, (style, layout, n)
                assert spot.crown < 1500 and spot.cx - spot.fh * 0.4 > -5 and spot.cx + spot.fh * 0.4 < 1085


def test_a_look_card_is_the_lines_own_words():
    for style in _look_ids():
        reel = _reel(style)
        for line in reel.edit.lines:
            assert line.layout in ("face", "popin", "split", "pip", "broll", "explainer")
            if line.card is not None:
                said = " ".join(w.text for w in reel.edit.words[line.first:line.last + 1])
                assert line.card.headline in re.sub(r"[.,:]", "", said) and len(line.card.headline.split()) <= 3


def test_the_catalogue_offers_only_the_new_styles():
    from orchestrator.studio.styles import SHELF, list_styles

    listed = list_styles()
    offered = [s for s in listed if not s.get("retired")]
    assert [s["id"] for s in offered[:len(SHELF)]] == list(SHELF)
    assert {s["recipe"]["section"] for s in offered} == {"edit", "motion", "host", "cast3d", "world"}
    assert all("talking_head" not in s["recipe"]["modes"] for s in offered if s["recipe"]["kind"] == "world")
    assert all(s["recipe"]["modes"] == ["talking_head"] for s in offered if s["recipe"]["kind"] == "look")
    assert len({s["name"] for s in offered}) == len(offered)


def test_a_script_is_spoken_word_for_word_by_its_speakers():
    from orchestrator.studio.worlds import script_board

    board = script_board("Asha: Did you save anything?\nRavi: Nothing. I bought 3 shirts.\nAsha: Again?")
    assert [s.voiceover for s in board.scenes] == ["Did you save anything?", "Nothing.", "I bought 3 shirts.", "Again?"]
    assert [s.speaker for s in board.scenes] == [0, 1, 1, 0] and board.scenes[1].name == "Ravi"


def test_each_speaker_gets_their_own_voice(monkeypatch):
    from orchestrator.studio import voice
    from orchestrator.studio.worlds import script_board

    monkeypatch.setattr(voice, "_VOICES", {"Samantha", "Daniel", "Lekha"})
    assert voice.cast(script_board("A: Hi there.\nB: Hello."), "Samantha") == {0: "Samantha", 1: "Daniel"}
    assert voice.cast(script_board("आज हम पैसे की बात करेंगे।"), "Samantha") == {0: "Lekha"}


def _world_ids():
    from orchestrator.studio.worlds import WORLDS

    return list(WORLDS)


@pytest.mark.parametrize("style", _world_ids())
async def test_a_script_becomes_an_editable_animated_video(style, monkeypatch):
    from httpx import ASGITransport, AsyncClient

    from orchestrator.main import app
    from orchestrator.studio import api as studio_api
    from orchestrator.studio import store
    from orchestrator.studio.editor_pipeline import ingest

    queued = []
    monkeypatch.setattr(studio_api, "_enqueue_ingest", lambda reel: queued.append(reel.id))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        none = await client.post("/v1/studio/projects", data={"mode": "faceless", "style": style, "prompt": "Saving money"})
        assert none.status_code == 422 and "script" in none.json()["detail"]  # no model connected: never a made-up script
        made = await client.post("/v1/studio/projects", data={"mode": "faceless", "style": style, "script": SCRIPT})
        assert made.status_code == 200 and queued == [made.json()["id"]]
        reel = await ingest(queued[0])
        assert reel.status == "editing", reel.error
        assert " ".join(w.text for w in reel.edit.words) == SCRIPT
        page = (store.project_dir(reel.id) / "index.html").read_text()
        assert 'window.__timelines["main"] = tl' in page and "Math.random" not in page
        cut = reel.edit.model_dump()
        cut["words"][0]["cut"] = True
        assert (await client.put(f"/v1/studio/reels/{reel.id}/edit", json={"edit": cut, "style": ""})).status_code == 200


async def test_styles_only_take_what_they_can_draw():
    from httpx import ASGITransport, AsyncClient

    from orchestrator.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        for mode, style in (("talking_head", "studio-host"), ("faceless", "clean-cut")):
            got = await client.post("/v1/studio/projects", data={"mode": mode, "style": style, "script": SCRIPT})
            assert got.status_code == 422, (mode, style)


async def test_switching_style_recuts_the_video():
    from httpx import ASGITransport, AsyncClient

    from orchestrator.main import app
    from orchestrator.studio import store
    from orchestrator.studio.schemas import ReelStatus

    reel = _reel("clean-cut")
    reel.status = ReelStatus.editing
    reel = store.reel_store.save(reel)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        body = {"edit": reel.edit.model_dump(), "style": "top-stage"}
        assert (await client.put(f"/v1/studio/reels/{reel.id}/edit", json=body)).status_code == 200
        got = (await client.post(f"/v1/studio/reels/{reel.id}/edit/redirect?style_too=true")).json()
        assert got["style"] == "top-stage" and got["edit"]["lines"][0]["layout"] == "split"
        assert [w["text"] for w in got["edit"]["words"]] == [w.text for w in reel.edit.words]


def test_icons_follow_what_is_said():
    from orchestrator.studio import icons

    assert icons.find("money") and icons.find("Phone,") and not icons.find("the")
    assert 'pathLength="1"' in icons.svg(icons.find("money"), 40)


def test_a_checklist_lists_the_points_not_their_numbers():
    from orchestrator.studio.edit import plan_lines
    from orchestrator.studio.recipes import get_recipe
    from orchestrator.studio.schemas import Word

    text = ("Three things to check before you rent a house. First, open every tap and test the water. "
            "Second, visit at night and listen. Third, ask the neighbours about the owner. Then sign the papers.")
    words = [Word(text=w, start=n * 0.35, end=n * 0.35 + 0.3) for n, w in enumerate(text.split())]
    lines = plan_lines(words, "talking_head", [], get_recipe("live-checklist"))
    assert [x.card.headline for x in lines if x.card] == ["open every tap", "visit at night", "ask the neighbours"]
    assert lines[0].layout == "face"


def test_a_headline_keeps_its_not():
    from orchestrator.studio.looks.stage import look_card
    from orchestrator.studio.schemas import Line, Word

    for text, want in {"Your phone is not the problem.": "not the problem", "I never skip breakfast.": "never", "Paisa bachana mushkil nahi hai.": "nahi",
                       "पैसा बचाना मुश्किल नहीं है।": "नहीं", "This is the problem.": "problem"}.items():
        words = [Word(text=t, start=n * 0.3, end=n * 0.3 + 0.2) for n, t in enumerate(text.split())]
        head = look_card(words, Line(first=0, last=len(words) - 1)).headline
        assert want in head, head
