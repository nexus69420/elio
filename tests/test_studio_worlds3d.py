"""The 3D worlds: directing a script is plain data, so it is checked here without drawing anything."""
import json
import re

import pytest

from orchestrator.studio import worlds3d
from orchestrator.studio.acting import Beat, parse_script


def beats_of(script: str) -> tuple[list[Beat], float]:
    t, out = 0.0, []
    for n, (speaker, name, text) in enumerate(parse_script(script)):
        start, words = t, []
        for word in text.split():
            words.append((word, t, t + 0.3))
            t += 0.34
        out.append(Beat(start, t, words, speaker, name, "hook" if n == 0 else "point"))
    return out, t


@pytest.mark.parametrize("world", worlds3d.WORLDS)
def test_every_world_directs_its_own_sample(world):
    about = worlds3d.WORLDS[world]
    assert 45 <= len(about["sample_prompt"].split()) <= 95
    beats, total = beats_of(about["sample_prompt"])
    plan = worlds3d.direct(world, beats, total)
    shots = plan["shots"]
    assert shots[0]["s"] == 0 and shots[-1]["e"] == pytest.approx(total, abs=0.01)
    assert all(a["e"] == b["s"] and a["e"] > a["s"] for a, b in zip(shots, shots[1:]))
    assert max(s["e"] - s["s"] for s in shots) < 4.5
    for act in plan["acts"]:
        for keys in (act["mouth"], act["mood"], act["gaze"], act["gest"]):
            assert keys[0][0] == 0 and [k[0] for k in keys] == sorted(k[0] for k in keys)


@pytest.mark.parametrize("world", worlds3d.WORLDS)
def test_names_used_by_python_exist_in_the_drawing_code(world):
    kit = worlds3d._kit()
    beats, total = beats_of(worlds3d.WORLDS[world]["sample_prompt"])
    plan = worlds3d.direct(world, beats, total)
    for act in plan["acts"]:
        for _, move in act["gest"]:
            assert re.search(rf"\b{move}: \[", kit), move
        for _, mood in act["mood"]:
            assert re.search(rf"\b{mood}: \[", kit), mood
    for prop in plan["props"]:
        assert f"{prop['prop']}: (g" in kit


def test_same_script_same_page():
    beats, total = beats_of(worlds3d.WORLDS["ink-room"]["sample_prompt"])
    assert worlds3d.build("ink-room", beats, total) == worlds3d.build("ink-room", beats, total)


def test_script_text_cannot_break_out_of_the_page():
    nasty = '</script><img src=x onerror="alert(1)"> `${1}` 5%'
    beats = [Beat(0, 2, [(w, i * 0.3, i * 0.3 + 0.2) for i, w in enumerate(nasty.split())], 0, "<b>", "hook", headline=nasty)]
    for world in worlds3d.WORLDS:
        page = worlds3d.build(world, beats, 2, accent="red;}</style>")
        assert "</script" not in page.script and "<img" not in page.body and "</style" not in page.css


def test_mouth_follows_the_sounds():
    keys = worlds3d.mouth([("mama", 1.0, 1.6)])
    assert [k[1] for k in keys] == ["rest", "m", "a", "m", "a", "rest"]
    assert len({k[1] for k in worlds3d.mouth([("कामयाब", 0, 0.6)])}) > 2


def test_dilemma_picks_the_place_the_family_and_the_choice():
    assert [worlds3d.pick_set(t) for t in ("petrol khatam", "lower berth", "khana kaun")] == ["car", "train", "kitchen"]
    assert worlds3d.cast_for(["Papa", "Beta"], 2) == ["papa", "bhai"] and worlds3d.cast_for(["", ""], 2) == ["didi", "papa"]
    beats, _ = beats_of("Papa: Kya karein?\nBhai: Should we stop here, or keep going?")
    assert worlds3d._options(beats) == ("Stop here", "Keep going")
    assert worlds3d._options(beats_of("Hello there. Bye now.")[0]) is None


@pytest.mark.parametrize("world", worlds3d.WORLDS)
def test_odd_inputs_still_build(world):
    many, total = beats_of("\n".join(f"P{'abcde'[i]}: Hello number {i}." for i in range(5)))
    for beats, length in ((many, total), ([], 3.0), ([Beat(0, 0.2, [("Hi", 0, 0.2)])], 0.2)):
        page = worlds3d.build(world, beats, length)
        assert json.loads(re.search(r"\nplay\((\{.*\}), tl\);", page.script)[1])["shots"]
    assert 'class="w3cap"' not in worlds3d.build(world, many, total, captions=False).body


@pytest.mark.parametrize("world, shot", [("night-desk", "screen"), ("ink-room", "board"), ("block-town", "sign"), ("dilemma", "screen")])
@pytest.mark.parametrize("where", [0, 1, 2])
def test_a_creators_picture_is_always_shown(world, shot, where):
    beats, total = beats_of("This is my shop in the old market. We sell tea to everyone. Come and visit us on Sunday.")
    beats[where].image = "media/shop.jpg"
    shots = worlds3d._shots(world, beats, total, [])
    assert any(s["cam"] == shot and beats[where].start - 0.01 <= s["s"] < beats[where].end for s in shots)
