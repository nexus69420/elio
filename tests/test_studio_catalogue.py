"""The style catalogue: 30 styles, their drawn examples, and the card rules the examples made us fix."""
from __future__ import annotations

import xml.dom.minidom
from collections import Counter

import pytest

from tests.test_studio import _studio_env  # noqa: F401  (isolated env and cleanup)
from tests.test_studio_editor import _words


def _timed(script: str) -> list:
    """The script at a steady reading pace, with a short pause after each sentence."""
    t, out = 0.1, []
    for w in script.split():
        out.append(f"{w}|{t:.2f}|{t + 0.3:.2f}")
        t += 0.6 if w[-1] in ".?!" else 0.33
    from orchestrator.studio.schemas import Word

    return [Word(text=a, start=float(b), end=float(c)) for a, b, c in (x.rsplit("|", 2) for x in out)]


def _recipes():
    """The classic styles; the looks and worlds that replaced them are tested in test_studio_looks.py."""
    from orchestrator.studio.recipes import load_all

    return {i: r for i, r in load_all().items() if not r.look and not r.world}


def test_thirty_styles_six_in_each_section():
    recipes = _recipes()
    assert Counter(r.section for r in recipes.values()) == {
        "talking_head": 6, "faceless": 6, "story": 6, "tutorial": 6, "promo": 6}
    assert len({r.name for r in recipes.values()}) == len({r.rule for r in recipes.values()}) == 30
    assert all(r.example and r.never and r.checks and r.fits for r in recipes.values())


def test_no_two_styles_edit_the_same_way():
    seen: dict = {}
    for r in _recipes().values():
        grammar = (r.shots.model_dump_json(), r.pace.model_dump_json(), tuple((m.when, m.do) for m in r.moves))
        assert grammar not in seen, f"{r.id} edits exactly like {seen[grammar]}"
        seen[grammar] = r.id


def test_every_style_has_a_current_example_inside_its_pace():
    from orchestrator.studio import examples

    made = examples.manifest()
    for sid, recipe in _recipes().items():
        assert made[sid]["made_from"] == examples.fingerprint(recipe), \
            f"{sid} changed: run python -m orchestrator.studio.examples"
        lo, hi = recipe.pace.shot
        assert lo * 0.85 <= made[sid]["typical_shot"] <= hi * 1.15, sid
        for ext in ("mp4", "jpg"):
            path = examples.EXAMPLES_DIR / f"{sid}.{ext}"
            assert 3_000 < path.stat().st_size < 2_500_000, path.name


def test_drawn_scenes_are_valid_and_always_the_same():
    from orchestrator.studio import samples

    for name, draw in samples.SCENES.items():
        svg = draw()
        xml.dom.minidom.parseString(svg)
        assert svg == draw(), name
    page = samples.presenter_html(1, [(0.1, 0.4), (0.45, 0.9)], 2.0, "gsap.js")
    assert "Math.random" not in page and page.count('tl.set("#smile", {opacity: 0}') == 1  # one stretch of speech


def test_unknown_scene_in_a_recipe_is_refused():
    from orchestrator.studio.recipes import RecipeError, parse

    text = ("id: x-style\nname: X\nsection: story\nmodes: [voiceover]\nfootage: a voice\nrule: One.\nskin: kinetic\n"
            "moves: [{when: line_start, do: camera.push}]\n"
            "example: {script: 'Forty characters or more of our own words here.', scenes: [taj-mahal]}\n")
    with pytest.raises(RecipeError, match="unknown scene"):
        parse(text)


def test_example_words_keep_our_spelling_with_heard_times():
    from orchestrator.studio.examples import align

    heard = _words("take:1.0-1.2 to:1.2-1.3 steps:1.4-1.8")
    got = align(["Take", "2", "steps."], heard, 1.0, 1.9)
    assert [w.text for w in got] == ["Take", "2", "steps."]
    assert (got[0].start, got[2].start) == (1.0, 1.4) and 1.2 <= got[1].start < got[1].end <= 1.4
    blind = align(["Raat", "ke", "do"], [], 2.0, 3.0)
    assert blind[0].start == 2.0 and blind[-1].end == pytest.approx(3.0)


@pytest.mark.parametrize("line, headline, stat", [
    ("Write every hook before you write a script.", "Write every hook before you write a script", ""),
    ("Where does it go? Sleep takes 8 hours.", "Where does it go?", ""),  # the 8 belongs to the other sentence
    ("Sleep takes 8 hours of it.", "Sleep takes 8 hours of it", "8"),
    ("Day 3, nobody wanted to pack.", "Day 3, nobody wanted to pack", ""),
    ("One of these little dishes had quietly grown a patch of the green mould.",
     "One of these little dishes had quietly grown", ""),
])
def test_a_card_shows_one_whole_thought(line, headline, stat):
    from orchestrator.studio.edit import make_card

    card = make_card(line, 2)
    assert (card.headline, card.stat) == (headline, stat)


def test_a_first_step_is_not_a_list():
    from orchestrator.studio.edit import spoken_list

    assert spoken_list("First, crush the ginger and the cardamom.") == ("", [])
    assert spoken_list("Then add the rest: tea, milk and sugar.")[1] == ["tea", "milk", "sugar"]


@pytest.mark.parametrize("line, bars", [
    ("Sleep takes 8 hours and work takes 8 more.", [("Sleep", 8, "8"), ("Work", 8, "8")]),  # not 8 m(illion)
    ("Scrolling takes 3, and you are left with 5.", [("Scrolling", 3, "3"), ("Left", 5, "5")]),
    ("We went from 2,000 to 48K views.", [("Before", 2000, "2,000"), ("After", 48000, "48K")]),
])
def test_bars_are_labelled_with_the_lines_own_words(line, bars):
    from orchestrator.studio.blocks.frames import _spoken_rows

    assert _spoken_rows(line) == bars


def test_the_big_word_skips_filler_and_stays_off_the_face():
    from orchestrator.studio import examples
    from orchestrator.studio.blocks import REGISTRY

    recipe = _recipes()["say-it-big"]
    reel = examples.example_reel(recipe, _timed("Here is the plan for this week. Put the phone in another room tonight. "
                                               "Then something good happens at home."), 9.0)
    big = [reel.edit.words[h.word].text for ln in reel.edit.lines for h in ln.hits]
    assert big and not {"another", "something"} & {w.strip(".").lower() for w in big}
    assert "top: 230px" in REGISTRY["bigword"].css and "height: 330px" in REGISTRY["bigword"].css


def test_skin_backgrounds_reach_the_editor_and_split_captions_sit_on_the_seam():
    from orchestrator.studio import examples
    from orchestrator.studio.footage import build_footage_html
    from orchestrator.studio.styles import STYLES

    recipe = _recipes()["split-desk"]
    words = _timed(recipe.example.script)
    page, _ = build_footage_html(examples.example_reel(recipe, words, words[-1].end + 0.5), source_duration=words[-1].end + 0.5)
    assert STYLES["split-desk"]["panel"] in page
    assert page.count("cap-seam\"") >= 2  # its split lines
    assert page.count('class="clip cap ') > page.count("cap-seam\"")  # its face lines keep the usual place


def test_a_slow_push_is_not_a_frozen_picture():
    import numpy as np

    from orchestrator.studio.scan import FPS, fingerprint

    ramp = np.tile(np.linspace(0, 200, 72, dtype=np.float32), (128, 1))
    still = np.stack([ramp] * FPS * 4)
    push = np.stack([ramp + n * 0.4 for n in range(FPS * 4)])
    assert fingerprint(still).longest_still > 3.5
    assert fingerprint(push).longest_still < 1


def test_every_offered_style_has_a_current_example():
    from orchestrator.studio import examples
    from orchestrator.studio.recipes import get_recipe
    from orchestrator.studio.styles import list_styles

    made = examples.manifest()
    for style in list_styles():
        if style.get("retired") or style.get("mine"):
            continue
        sid = style["id"]
        assert made.get(sid, {}).get("made_from") == examples.fingerprint(get_recipe(sid)), \
            f"{sid} changed: run python -m orchestrator.studio.examples"
        for ext in ("mp4", "jpg"):
            assert 3_000 < (examples.EXAMPLES_DIR / f"{sid}.{ext}").stat().st_size < 4_000_000, sid


def test_a_story_with_a_cast_asks_the_writer_for_speakers():
    from orchestrator.studio.storyboard import _user_prompt

    assert '"speaker"' in _user_prompt("saving money", "night-desk", None, "")
    assert '"speaker"' not in _user_prompt("saving money", "clean-cut", None, "")


async def test_examples_are_listed_and_served():
    from httpx import ASGITransport, AsyncClient

    from orchestrator.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        listed = [s for s in (await client.get("/v1/studio/styles")).json() if s.get("retired")]
        assert len(listed) == 30 and all(s["example"]["seconds"] > 5 for s in listed)
        video = await client.get(listed[-1]["example"]["video"])
        assert video.status_code == 200 and video.headers["content-type"] == "video/mp4"
        part = await client.get(listed[-1]["example"]["video"], headers={"Range": "bytes=0-99"})
        assert part.status_code == 206 and len(part.content) == 100
        for bad in ("manifest.json", "nope.mp4", "..%2Fkinetic.yaml"):
            assert (await client.get(f"/studio-media/examples/{bad}")).status_code == 404


def test_renders_prefer_the_pinned_browser_over_installed_chrome(tmp_path, monkeypatch):
    from orchestrator import config
    from orchestrator.studio import render

    chrome = tmp_path / "Google Chrome"
    chrome.touch()
    monkeypatch.setattr(render, "CHROME_MAC", str(chrome))
    monkeypatch.setattr(render.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(config.settings, "hyperframes_browser_path", "")
    assert render.render_env()["HYPERFRAMES_BROWSER_PATH"] == str(chrome)
    for version in ("mac_arm-99.0.1.2", "mac_arm-158.0.8127.107"):
        shell = tmp_path / ".cache/hyperframes/chrome/chrome-headless-shell" / version / "x/chrome-headless-shell"
        shell.parent.mkdir(parents=True)
        shell.touch()
    assert "158.0.8127.107" in render.render_env()["HYPERFRAMES_BROWSER_PATH"]
