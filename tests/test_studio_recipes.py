"""Style recipes: loading and validation, the Director following them, sound, pace review and the scanner."""
from __future__ import annotations

import numpy as np
import pytest

from tests.test_studio import _studio_env  # noqa: F401  (isolated env and cleanup)
from tests.test_studio_editor import _reel, _words

GOOD = """
id: test-style
name: Test style
section: talking_head
modes: [talking_head]
footage: a clip
rule: One rule.
moves:
  - {when: line_start, do: camera.push, secs: 1.0, ease: sine.inOut}
skin: kinetic
"""


def test_every_style_has_a_valid_recipe():
    from orchestrator.studio.recipes import load_all
    from orchestrator.studio.styles import STYLES

    recipes = {i: r for i, r in load_all().items() if not r.look and not r.world}
    assert set(recipes) == set(STYLES)
    for rid, recipe in recipes.items():
        assert recipe.skin == rid and recipe.moves and recipe.rule.endswith(".")


@pytest.mark.parametrize("change, problem", [
    ("moves:\n  - {on: line_start, do: camera.push}", "use `when:`"),     # YAML reads `on` as true
    ("moves:\n  - {when: sometimes, do: camera.push}", "unknown trigger"),
    ("moves:\n  - {when: line_start, do: explode}", "unknown action"),
    ("moves:\n  - {when: line_start, do: camera.push, ease: wobbly}", "unknown easing"),
    ("shots: {cycle: [face, face, face]}", "three times"),
    ("shots: {no_face_cycle: [face]}", "needs a speaker"),
    ("shots: {cycle: [dance]}", "unknown layout"),
    ("pace: {shot: [4, 2]}", "shot must be"),
    ("captions: {preset: comic}", "caption preset"),
    ("grade: sepia", "grade must be"),
    ("skin: nope", "skin"),
    ("colour: red", "Extra inputs"),
])
def test_bad_recipes_are_refused_with_a_clear_reason(change, problem):
    from orchestrator.studio.recipes import RecipeError, parse

    key = change.split(":", 1)[0]
    text = "\n".join(line for line in GOOD.splitlines() if not line.startswith(key + ":") and
                     not (key == "moves" and line.startswith("  - "))) + "\n" + change + "\n"
    with pytest.raises(RecipeError, match=problem):
        parse(text, "bad.yaml")


def test_good_recipe_parses_and_briefs_the_director():
    from orchestrator.studio.recipes import parse

    recipe = parse(GOOD)
    brief = recipe.brief()
    assert "One rule." in brief and "camera.push" in brief and "open on popin" in brief


def _long_words(n=60):
    return _words(" ".join(f"w{i}{'.' if i % 5 == 4 else ''}:{i * 0.45:.2f}-{i * 0.45 + 0.35:.2f}" for i in range(n)))


def test_kinetic_keeps_the_original_layout_order():
    from orchestrator.studio import edit as E
    from orchestrator.studio.recipes import get_recipe
    from orchestrator.studio.schemas import Asset

    broll = [Asset(id="as_b", kind="image", role="broll", path="media/b.jpg")]
    words = _long_words()
    legacy = ["popin"] + [["face", "split", "face", "explainer", "popin", "pip"][(k - 1) % 6] for k in range(1, 12)]
    legacy = ["broll" if k % 4 == 3 else x for k, x in enumerate(legacy)]
    planned = [ln.layout for ln in E.plan_lines(words, "talking_head", broll, get_recipe("kinetic"))]
    assert planned == legacy[:len(planned)]
    assert planned == [ln.layout for ln in E.plan_lines(words, "talking_head", broll)]


def test_director_follows_each_recipe():
    from orchestrator.studio import edit as E
    from orchestrator.studio.recipes import get_recipe

    words = _long_words()
    desi = E.plan_lines(words, "talking_head", [], get_recipe("desi"))
    assert desi[0].layout == "face" and desi[0].camera == "push" and desi[0].card is None
    assert {ln.layout for ln in desi} <= {"face", "popin"}            # no B-roll given: cutaways stay on the face
    assert {ln.camera for ln in desi if ln.layout in ("face", "popin")} <= {"push", "pull", "hold"}
    docs = E.plan_lines(words, "voiceover", [], get_recipe("documentary"))
    assert {ln.layout for ln in docs[:-1]} == {"explainer"}            # broll without assets falls back
    assert docs[-1].layout == "quote"                                  # its closing line becomes a quote card
    blue = E.plan_lines(words, "talking_head", [], get_recipe("blueprint"))
    assert blue[0].layout == "split" and "punch" not in {ln.camera for ln in blue}


def test_recipe_sets_the_look_and_crew_changes_win(monkeypatch):
    from orchestrator.studio import editor_pipeline as P
    from orchestrator.studio.crew import CrewUpdate, studio_crew
    from orchestrator.studio.recipes import get_recipe

    edit = _reel().edit
    P.apply_recipe_defaults(edit, get_recipe("documentary"), generated_voice=False)
    P._apply_crew_defaults(edit, generated_voice=False)
    assert (edit.caption, edit.caption_words, edit.grade, edit.max_pause) == ("minimal", 5, "film", 0.6)
    studio_crew.update("captioner", CrewUpdate(settings={"words_per_caption": 2}))
    studio_crew.update("cutter", CrewUpdate(settings={"max_pause": 0.25}))
    P.apply_recipe_defaults(edit, get_recipe("documentary"), generated_voice=False)
    P._apply_crew_defaults(edit, generated_voice=False)
    assert edit.caption_words == 2 and edit.max_pause == 0.25


def test_sound_follows_the_recipe():
    from orchestrator.studio.footage import build_footage_html

    reel = _reel()
    reel.edit.lines[0].layout = "popin"
    for k, line in enumerate(reel.edit.lines[1:], 1):
        line.layout = "explainer" if k % 2 else "face"
        if line.layout == "explainer" and line.card is None:
            from orchestrator.studio.edit import line_text, make_card
            line.card = make_card(line_text(reel.edit.words, line), k)
    reel.style = "kinetic"
    page, _ = build_footage_html(reel, source_duration=14.0)
    assert "sfx/whoosh.wav" in page
    reel.style = "documentary"
    page, _ = build_footage_html(reel, source_duration=14.0)
    assert "sfx/whoosh.wav" not in page and "sfx/pop.wav" not in page


def test_pace_notes():
    from orchestrator.studio.recipes import get_recipe, pace_notes
    from orchestrator.studio.scan import Scan

    blue = get_recipe("blueprint")                     # 1.2-3.0 s shots, nothing over 5 s
    assert pace_notes(blue, [2.0, 2.5, 1.8], has_speaker=True) == []
    slow = pace_notes(blue, [6.0, 6.5, 7.0], has_speaker=True)
    assert any("on average" in n for n in slow) and any("holds for 7.0s" in n for n in slow)
    frozen = Scan(seconds=20, longest_still=6.0)
    assert any("freezes" in n for n in pace_notes(blue, [2.0], frozen, has_speaker=False))
    assert not any("freezes" in n for n in pace_notes(blue, [2.0], frozen, has_speaker=True))


def test_planned_shots_merge_held_framings():
    from orchestrator.studio.edit import build_timeline
    from orchestrator.studio.editor_pipeline import planned_shots

    reel = _reel()
    for line in reel.edit.lines:
        line.layout, line.camera, line.card = "face", "hold", None
    tl = build_timeline(reel.edit, 14.0)
    assert len(planned_shots(reel.edit, tl)) == 1      # one unbroken held framing is one shot
    reel.edit.lines[1].camera = "push"
    assert len(planned_shots(reel.edit, tl)) == 3


def test_scanner_finds_cuts_and_stillness():
    from orchestrator.studio.scan import FPS, H, W, fingerprint

    rng = np.random.default_rng(1)
    a, b = np.full((H, W), 30.0), np.full((H, W), 220.0)
    frames = [a + rng.normal(0, 0.3, (H, W)) for _ in range(2 * FPS)]
    frames += [b + rng.normal(0, 0.3, (H, W)) for _ in range(3 * FPS)]
    found = fingerprint(np.stack(frames))
    assert len(found.cuts) == 1 and abs(found.cuts[0] - 2.0) < 0.1
    assert found.still_share > 0.9 and found.longest_still >= 2.5
    assert found.shots == pytest.approx([2.0, 3.0], abs=0.1)


def test_scriptwriter_gets_the_editing_rule():
    from orchestrator.studio.storyboard import _user_prompt

    prompt = _user_prompt("A brief", "documentary", None, "")
    assert "Slow and certain" in prompt and "3-6 seconds" in prompt


async def test_styles_api_includes_recipes():
    import httpx

    from orchestrator.main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        styles = (await client.get("/v1/studio/styles")).json()
    desi = next(s for s in styles if s["id"] == "desi")
    assert desi["recipe"]["section"] == "story" and desi["recipe"]["pace"]["label"] == "Steady"
